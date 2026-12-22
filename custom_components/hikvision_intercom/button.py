"""Open the door relay and end a call."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import IntercomConfigEntry
from .api import IsapiError
from .entity import device_info, unique_id

if TYPE_CHECKING:
    # Added in Home Assistant 2025.3, and only needed for the annotations
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    entities: list[ButtonEntity] = [OpenDoorButton(entry, n, data.doors > 1) for n in range(1, data.doors + 1)]
    if data.coordinator is not None:
        entities.append(EndCallButton(entry))
    async_add_entities(entities)


class OpenDoorButton(ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: IntercomConfigEntry, door: int, numbered: bool) -> None:
        self._entry = entry
        self._door = door
        self._attr_unique_id = unique_id(entry, f"open_door_{door}")
        self._attr_device_info = device_info(entry)
        self._attr_translation_key = "open_door_n" if numbered else "open_door"
        self._attr_translation_placeholders = {"door": str(door)}

    async def async_press(self) -> None:
        try:
            await self._entry.runtime_data.api.open_door(self._door)
        except IsapiError as err:
            raise HomeAssistantError(f"The door station did not open the door: {err}") from err


class EndCallButton(ButtonEntity):
    """Rejects a ringing call, or hangs up one in progress."""

    _attr_has_entity_name = True
    _attr_translation_key = "end_call"

    def __init__(self, entry: IntercomConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = unique_id(entry, "end_call")
        self._attr_device_info = device_info(entry)

    async def async_press(self) -> None:
        data = self._entry.runtime_data
        command = "reject" if data.coordinator and data.coordinator.data == "ringing" else "hangUp"
        try:
            await data.api.call_signal(command)
        except IsapiError as err:
            raise HomeAssistantError(f"The door station did not end the call: {err}") from err
        if data.coordinator is not None:
            await data.coordinator.async_request_refresh()
