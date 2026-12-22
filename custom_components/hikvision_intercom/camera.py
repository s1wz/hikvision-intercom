"""Live view from the door station's own camera."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from . import IntercomConfigEntry
from .api import IsapiError
from .const import CONF_RTSP_PORT, DEFAULT_RTSP_PORT, LOGGER
from .entity import device_info, unique_id

if TYPE_CHECKING:
    # Added in Home Assistant 2025.3, and only needed for the annotations
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([DoorStationCamera(entry)])


class DoorStationCamera(Camera):
    """Main stream over RTSP for live video, ISAPI picture for stills."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_brand = "Hikvision"
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__()
        self._entry = entry
        self._attr_unique_id = unique_id(entry, "camera")
        self._attr_device_info = device_info(entry)
        self._attr_model = entry.runtime_data.info.get("model")

    async def stream_source(self) -> str:
        data = self._entry.data
        user = quote(data[CONF_USERNAME], safe="")
        password = quote(data[CONF_PASSWORD], safe="")
        port = data.get(CONF_RTSP_PORT, DEFAULT_RTSP_PORT)
        return f"rtsp://{user}:{password}@{data[CONF_HOST]}:{port}/Streaming/Channels/101"

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        try:
            return await self._entry.runtime_data.api.snapshot()
        except IsapiError as err:
            LOGGER.debug("Snapshot from %s failed: %s", self._entry.title, err)
            return None
