# Taqani homes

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
