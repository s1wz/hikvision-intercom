# Hikvision Intercom

Home Assistant integration for Hikvision IP door stations over local ISAPI. Tested on a DS-KV6124-WBE1 (firmware V3.9.0).

Set it up from Settings → Devices & services → Add integration → Hikvision Intercom. It asks for the station's IP, username and password, and stores them in the config entry. There's no YAML.

## Entities

| Entity | What it does |
| --- | --- |
| `camera.door_station` | RTSP main stream (channel 101) for live view; stills come from ISAPI. |
| `button.door_station_open_door_1` / `_2` | Pulses the door relay. One button per relay the station reports. |
| `button.door_station_end_call` | Rejects a ringing call, or hangs up a call in progress. |
| `binary_sensor.door_station_ringing` | On while someone is calling from the door. |
| `sensor.door_station_call_state` | `idle`, `ringing` or `on_call`. |
| `event.door_station_doorbell` | Fires `ring` once at the start of each call. Use it for notifications. |

Call state is polled from `/ISAPI/VideoIntercom/callStatus` every 2 seconds. The station's web server stalls for a few seconds now and then, so the last state is held through up to 3 failed polls before the entities go unavailable. The alert stream isn't used: on this model it didn't report calls, and it permanently took one of the station's few connections.

`hikvision_intercom.isapi_request` is an admin-only action that sends a raw ISAPI request and returns the reply. Use it to explore a new model.

## Lockout safety

Hikvision locks a client's IP after a few failed logins. On a 401 that isn't a lockout, the request is retried once; if it fails again, polling stops and Home Assistant asks for the login again. Requests to a station go one at a time, each with a fresh digest handshake: this firmware rejects a reused nonce, and a second handshake in flight invalidates the first.

## Install

- **HACS:** add this repository as a custom repository (category Integration), install Hikvision Intercom, then restart Home Assistant.
- **By hand:** copy `custom_components/hikvision_intercom` into your Home Assistant `/config/custom_components/` and restart.

Taqani homes get it from Fleet Admin instead: the panel ships a copy from `fleet-admin/components/hikvision_intercom` as an **Integration** update. Keep the two copies the same, and raise `version` in `manifest.json` for every change.

The doorbell controls in the Taqani dashboard (ring banner, open door, end call) are in taqani-dash-theme. Point them at a home's entities with a **Dashboard settings** patch, for example:

```json
{
  "doorbell": "camera.door_station",
  "door_ring": "binary_sensor.door_station_ringing",
  "door_lock": "button.door_station_open_door_1",
  "door_end": "button.door_station_end_call"
}
```
