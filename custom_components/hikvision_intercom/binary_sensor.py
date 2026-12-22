"""On while someone is calling from the door station."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import CallCoordinator, IntercomConfigEntry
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
        async_add_entities([RingingSensor(entry)])


class RingingSensor(CoordinatorEntity[CallCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "ringing"

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._attr_unique_id = unique_id(entry, "ringing")
        self._attr_device_info = device_info(entry)

    @property
    def is_on(self) -> bool:
        return self.coordinator.data == "ringing"
