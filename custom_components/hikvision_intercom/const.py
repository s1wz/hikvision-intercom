"""Constants for the Hikvision Intercom integration."""

from __future__ import annotations

import logging
from datetime import timedelta

DOMAIN = "hikvision_intercom"
LOGGER = logging.getLogger(__package__)

DEFAULT_NAME = "Door station"
DEFAULT_PORT = 80
DEFAULT_RTSP_PORT = 554
CONF_RTSP_PORT = "rtsp_port"

POLL_INTERVAL = timedelta(seconds=2)

# callStatus values from the device, mapped to lowercase states HA can translate.
CALL_STATES = {"idle": "idle", "ring": "ringing", "oncall": "on_call"}
CALL_STATE_OPTIONS = ["idle", "ringing", "on_call"]
