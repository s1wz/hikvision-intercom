"""Doorbell event entity: fires "ring" each time a call starts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant, callback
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
        async_add_entities([DoorbellEvent(entry)])


class DoorbellEvent(CoordinatorEntity[CallCoordinator], EventEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "doorbell"
    _attr_device_class = EventDeviceClass.DOORBELL
    _attr_event_types = ["ring"]

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._attr_unique_id = unique_id(entry, "doorbell")
        self._attr_device_info = device_info(entry)
        # A call already ringing when HA starts is not a new ring.
        self._last = self.coordinator.data

    @callback
    def _handle_coordinator_update(self) -> None:
        status = self.coordinator.data
        if status == "ringing" and self._last != "ringing" and self.coordinator.last_update_success:
            self._trigger_event("ring")
        if self.coordinator.last_update_success:
            self._last = status
        super()._handle_coordinator_update()
