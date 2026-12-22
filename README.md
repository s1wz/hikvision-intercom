# Hikvision Intercom

See who's at the door, get a notification when they ring, and open the door from Home Assistant. It talks to the Hikvision door station over your own network (ISAPI): no cloud account, MQTT broker or add-on.

It has been tested on one model, the **DS-KV6124-WBE1** (firmware V3.9.0). Others may work. If you try one, please [report how it went](https://github.com/s1wz/hikvision-intercom/issues/new?template=model-report.yml).

It doesn't do two-way audio, and it can't answer calls.

## Install

You need Home Assistant 2025.2 or newer, and a door station that answers over HTTP on port 80.

1. Add the repository and download **Hikvision Intercom**. On Home Assistant 2026.11 or newer, use this button:

   [![Open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=s1wz&repository=hikvision-intercom&category=integration)

   On older versions, open HACS → three-dot menu → **Custom repositories**, paste `https://github.com/s1wz/hikvision-intercom` and pick the type **Integration**.

   To install it by hand instead, copy `custom_components/hikvision_intercom` into `/config/custom_components/`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Hikvision Intercom**.
4. Enter the station's IP address and the username and password you use on its own web page. Check the password first: Hikvision locks you out after a few wrong tries.

Another integration, [schmidt-gabriel/hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration), uses the same folder name, so you can't install both.

## Entities

These are the names you get if you keep the default name, Door station.

| Entity | What it does |
| --- | --- |
| `camera.door_station` | RTSP main stream (channel 101) for live view; stills come from ISAPI. |
| `button.door_station_open_door` | Pulses the door relay. If the station reports several relays you get one button each: `button.door_station_open_door_1`, `_2` and so on. |
| `button.door_station_end_call` | Rejects a ringing call, or hangs up a call in progress. |
| `binary_sensor.door_station_ringing` | On while someone is calling from the door. |
| `sensor.door_station_call_state` | `idle`, `ringing` or `on_call`. |
| `event.door_station_doorbell` | Fires `ring` once at the start of each call. |

If the station doesn't support `callStatus`, you only get the camera and the open door button.

Call state is polled from `/ISAPI/VideoIntercom/callStatus` every 2 seconds. The station's web server stalls for a few seconds now and then, so the last state is held through up to 3 failed polls before the entities go unavailable. The alert stream isn't used: on this model it didn't report calls, and it permanently took one of the station's few connections.

`hikvision_intercom.isapi_request` is an admin-only action that sends a raw ISAPI request and returns the reply. Use it to explore a new model.

## Notification when someone rings

Change `notify.mobile_app_your_phone` to your own phone:

```yaml
alias: Doorbell notification
triggers:
  - trigger: state
    entity_id: binary_sensor.door_station_ringing
    from: "off"
    to: "on"
actions:
  - action: notify.mobile_app_your_phone
    data:
      message: Someone is at the door
      data:
        image: /api/camera_proxy/camera.door_station
```

## Lockout safety

Hikvision locks a client's IP after a few failed logins. On a 401 that isn't a lockout, the request is retried once; if it fails again, polling stops and Home Assistant asks for the login again. Requests to a station go one at a time, each with a fresh digest handshake: this firmware rejects a reused nonce, and a second handshake in flight invalidates the first.
