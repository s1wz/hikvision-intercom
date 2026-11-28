"""Hikvision door stations over local ISAPI: video, door relay and call state."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    Unauthorized,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.httpx_client import create_async_httpx_client
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import IsapiAuthError, IsapiClient, IsapiError, IsapiNotSupported
from .const import (
    CALL_STATES,
    DEFAULT_PORT,
    DOMAIN,
    LOGGER,
    POLL_INTERVAL,
)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.EVENT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_ISAPI = "isapi_request"
SERVICE_ISAPI_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Optional("method", default="GET"): vol.In(["GET", "PUT", "POST", "DELETE"]),
        vol.Required("path"): vol.All(cv.string, vol.Match(r"^/ISAPI/")),
        vol.Optional("body"): cv.string,
        vol.Optional("content_type"): cv.string,
    }
)


class CallCoordinator(DataUpdateCoordinator[str]):
    """Polls callStatus. Stops on the first rejected login so the station does not lock HA out."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: IsapiClient) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} call status",
            update_interval=POLL_INTERVAL,
            always_update=False,
        )
        self.api = api
        self._failures = 0

    async def _async_update_data(self) -> str:
        try:
            raw = await self.api.call_status()
        except IsapiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except IsapiError as err:
            # The station's web server stalls for a few seconds now and then. Hold the
            # last state through short gaps instead of flapping to unavailable.
            self._failures += 1
            if self.data is not None and self._failures < 4:
                LOGGER.debug("callStatus failed (%s in a row): %s", self._failures, err)
                return self.data
            raise UpdateFailed(str(err)) from err
        self._failures = 0
        return CALL_STATES.get(raw.lower(), raw.lower())


@dataclass
class IntercomData:
    api: IsapiClient
    http: httpx.AsyncClient
    info: dict[str, str]
    doors: int
    coordinator: CallCoordinator | None


type IntercomConfigEntry = ConfigEntry[IntercomData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def isapi_request(call: ServiceCall) -> ServiceResponse:
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=call.context)
        loaded = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.state is ConfigEntryState.LOADED
            and (not call.data.get("config_entry_id") or e.entry_id == call.data["config_entry_id"])
        ]
        if len(loaded) != 1:
            raise HomeAssistantError("Pick one loaded door station with config_entry_id")
        api = loaded[0].runtime_data.api
        try:
            resp = await api.request(
                call.data["method"],
                call.data["path"],
                content=call.data.get("body"),
                content_type=call.data.get("content_type"),
            )
        except IsapiError as err:
            raise HomeAssistantError(str(err)) from err
        ctype = resp.headers.get("content-type", "")
        body = f"<{len(resp.content)} bytes>" if ctype.startswith("image/") else resp.text[:20000]
        return {"status": resp.status_code, "content_type": ctype, "body": body}

    hass.services.async_register(
        DOMAIN,
        SERVICE_ISAPI,
        isapi_request,
        schema=SERVICE_ISAPI_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: IntercomConfigEntry) -> bool:
    http = create_async_httpx_client(hass, verify_ssl=False, auto_cleanup=False)
    api = IsapiClient(
        http,
        entry.data[CONF_HOST],
        entry.data.get(CONF_PORT, DEFAULT_PORT),
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    try:
        info = await api.device_info()
    except IsapiAuthError as err:
        await http.aclose()
        raise ConfigEntryAuthFailed(str(err)) from err
    except IsapiError as err:
        await http.aclose()
        raise ConfigEntryNotReady(str(err)) from err

    doors = await api.door_count()

    coordinator: CallCoordinator | None = CallCoordinator(hass, entry, api)
    try:
        await api.call_status()
    except IsapiNotSupported:
        LOGGER.info("%s has no callStatus; ring state will not be shown", entry.title)
        coordinator = None
    except IsapiAuthError as err:
        await http.aclose()
        raise ConfigEntryAuthFailed(str(err)) from err
    except IsapiError:
        pass  # transient; the coordinator retries
    if coordinator is not None:
        await coordinator.async_refresh()

    entry.runtime_data = IntercomData(api=api, http=http, info=info, doors=doors, coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(http.aclose)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IntercomConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

