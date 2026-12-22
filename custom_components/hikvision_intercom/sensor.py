"""Call state of the door station: idle, ringing or on call."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import CallCoordinator, IntercomConfigEntry
from .const import CALL_STATE_OPTIONS
from .entity import device_info, unique_id

if TYPE_CHECKING:
    # Added in Home Assistant 2025.3, and only needed for the annotations
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    if entry.runtime_data.coordinator is not None:
        async_add_entities([CallStateSensor(entry)])


class CallStateSensor(CoordinatorEntity[CallCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "call_state"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = CALL_STATE_OPTIONS

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._attr_unique_id = unique_id(entry, "call_state")
        self._attr_device_info = device_info(entry)

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data
        return value if value in CALL_STATE_OPTIONS else None
