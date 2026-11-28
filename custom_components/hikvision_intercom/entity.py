"""Shared device info for door station entities."""

from __future__ import annotations

from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac

from . import IntercomConfigEntry
from .const import DOMAIN


def device_info(entry: IntercomConfigEntry) -> DeviceInfo:
    info = entry.runtime_data.info
    mac = info.get("macAddress")
    return DeviceInfo(
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        connections={(CONNECTION_NETWORK_MAC, format_mac(mac))} if mac else set(),
        manufacturer="Hikvision",
        model=info.get("model"),
        name=entry.title,
        serial_number=info.get("serialNumber"),
        sw_version=info.get("firmwareVersion"),
        configuration_url=f"http://{entry.data[CONF_HOST]}",
    )


def unique_id(entry: IntercomConfigEntry, key: str) -> str:
    return f"{entry.unique_id or entry.entry_id}_{key}"
