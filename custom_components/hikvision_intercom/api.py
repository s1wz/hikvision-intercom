"""Small ISAPI client for Hikvision door stations (digest auth over HTTP)."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any
from xml.etree import ElementTree as ET

import httpx


class IsapiError(Exception):
    """The device could not be reached or answered with an error."""


class IsapiAuthError(IsapiError):
    """The device rejected the username or password."""


class IsapiNotSupported(IsapiError):
    """The device does not offer this ISAPI resource."""


def _tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def xml_leaves(text: str) -> dict[str, str]:
    """Flatten an ISAPI XML document into {leaf tag: text}, first match wins."""
    out: dict[str, str] = {}
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return out
    for el in root.iter():
        if len(el) == 0 and el.text is not None:
            out.setdefault(_tag(el.tag), el.text.strip())
    return out


def _brief(text: str) -> str:
    """Short form of a 401 body; it carries lockStatus/unlockTime when the station locks out."""
    leaves = xml_leaves(text) if text.lstrip().startswith("<") else {}
    keep = {k: leaves[k] for k in ("lockStatus", "unlockTime", "retryLoginTime", "statusString", "subStatusCode") if k in leaves}
    return str(keep) if keep else text[:200]


def _not_supported(text: str) -> bool:
    return bool(re.search(r"notSupport|Invalid Operation|invalidOperation", text, re.I))


class IsapiClient:
    """Talks to one door station."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        host: str,
        port: int,
        username: str,
        password: str,
    ) -> None:
        self._client = client
        self.host = host
        self.base = f"http://{host}:{port}"
        self._username = username
        self._password = password
        # The station keeps one digest nonce per client: a second handshake in flight
        # invalidates the first and returns 401. So requests go one at a time.
        self._lock = asyncio.Lock()

    def _auth(self) -> httpx.DigestAuth:
        # A fresh handshake per request: this firmware rejects a reused nonce, and a
        # reused-nonce 401 would count toward the station's login lockout.
        return httpx.DigestAuth(self._username, self._password)

    async def request(
        self,
        method: str,
        path: str,
        *,
        content: str | bytes | None = None,
        content_type: str | None = None,
        timeout: float = 8.0,
    ) -> httpx.Response:
        """Send a raw request. Raises only for transport and auth failures."""
        headers = {"Content-Type": content_type} if content_type else None
        async with self._lock:
            for attempt in (1, 2):
                try:
                    resp = await self._client.request(
                        method,
                        self.base + path,
                        content=content,
                        headers=headers,
                        auth=self._auth(),
                        timeout=timeout,
                    )
                except httpx.RemoteProtocolError as err:
                    # The station drops idle kept-alive connections; one retry opens a new one.
                    if attempt == 2:
                        raise IsapiError(f"{method} {path}: {err!r}") from err
                    continue
                except httpx.HTTPError as err:
                    raise IsapiError(f"{method} {path}: {err!r}") from err
                # Retry once when the 401 is not a lockout: an RTSP or other client
                # handshake can still invalidate the nonce between our two round trips.
                if resp.status_code != 401 or "lockStatus" in resp.text or attempt == 2:
                    break
                await asyncio.sleep(0.5)
        if resp.status_code == 401:
            raise IsapiAuthError(f"The door station rejected the login: {_brief(resp.text)}")
        return resp

    async def _checked(self, method: str, path: str, **kw: Any) -> httpx.Response:
        resp = await self.request(method, path, **kw)
        if resp.status_code == 404 or (resp.status_code >= 400 and _not_supported(resp.text)):
            raise IsapiNotSupported(f"{path} is not supported")
        if resp.status_code >= 400:
            raise IsapiError(f"{method} {path}: HTTP {resp.status_code} {resp.text[:200]}")
        return resp

    async def _ok(self, method: str, path: str, **kw: Any) -> None:
        """Send a command and check the ResponseStatus body, XML or JSON."""
        text = (await self._checked(method, path, **kw)).text
        if text.lstrip().startswith("{"):
            try:
                body = json.loads(text)
            except ValueError:
                return
            code = body.get("statusCode")
            if code not in (None, 1, "1"):
                if _not_supported(str(body.get("subStatusCode", ""))):
                    raise IsapiNotSupported(f"{path}: {body}")
                raise IsapiError(f"{path}: {body}")
            return
        leaves = xml_leaves(text)
        code = leaves.get("statusCode")
        if code not in (None, "1"):
            if _not_supported(leaves.get("subStatusCode", "")):
                raise IsapiNotSupported(f"{path}: {leaves}")
            raise IsapiError(f"{path}: {leaves}")

    async def device_info(self) -> dict[str, str]:
        """Model, serial number, MAC and firmware."""
        resp = await self._checked("GET", "/ISAPI/System/deviceInfo")
        return xml_leaves(resp.text)

    async def door_count(self) -> int:
        """How many door relays the station can open; 1 when it does not say."""
        try:
            resp = await self._checked("GET", "/ISAPI/AccessControl/RemoteControl/door/capabilities")
        except IsapiError:
            return 1
        match = re.search(r"<doorNo[^>]*\bmax=\"(\d+)\"", resp.text)
        return max(1, min(int(match.group(1)), 4)) if match else 1

    async def open_door(self, door: int = 1) -> None:
        """Pulse the door relay."""
        await self._ok(
            "PUT",
            f"/ISAPI/AccessControl/RemoteControl/door/{door}",
            content="<RemoteControlDoor><cmd>open</cmd></RemoteControlDoor>",
            content_type="application/xml",
        )

    async def call_status(self) -> str:
        """Raw callStatus value: idle, ring or onCall."""
        resp = await self._checked("GET", "/ISAPI/VideoIntercom/callStatus?format=json", timeout=4.0)
        try:
            return str(resp.json()["CallStatus"]["status"])
        except (ValueError, KeyError, TypeError) as err:
            raise IsapiNotSupported(f"Unexpected callStatus body: {resp.text[:200]}") from err

    async def call_signal(self, command: str) -> None:
        """Send a call command such as reject or hangUp."""
        await self._ok(
            "PUT",
            "/ISAPI/VideoIntercom/callSignal?format=json",
            content=json.dumps({"CallSignal": {"cmdType": command}}),
            content_type="application/json",
        )

    async def snapshot(self, channel: int = 101) -> bytes:
        resp = await self._checked("GET", f"/ISAPI/Streaming/channels/{channel}/picture", timeout=10.0)
        return resp.content
