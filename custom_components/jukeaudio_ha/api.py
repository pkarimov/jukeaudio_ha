"""Async API client for Juke Audio devices."""
from __future__ import annotations

import base64
import json
from typing import Any

import aiohttp

from .const import LOGGER
from .exceptions import AuthenticationException, UnexpectedException

API_VERSION = "v3"
DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=15)


def create_auth_header(user_name: str, password: str) -> str:
    """Return base64 encoded auth header value."""
    return base64.b64encode(f"{user_name}:{password}".encode()).decode("utf-8")


def _parse_versions(raw_text: str) -> list[str]:
    """Parse /api/ response whether returned as JSON array, dict, or single-quoted list."""
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        parsed = json.loads(raw_text.replace("'", '"'))

    if isinstance(parsed, dict):
        versions = parsed.get("versions", [])
        return [str(v) for v in versions]
    if isinstance(parsed, list):
        return [str(v) for v in parsed]
    return []


class JukeAudioClientV3:
    """Class for working with Juke Audio device via v3 API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialize client with a shared aiohttp session."""
        self._session = session

    async def can_connect_to_juke(self, ip_address: str) -> bool:
        """Verify connectivity to a compatible Juke device."""
        LOGGER.debug("Verifying connectivity to Juke with ip_address=%s", ip_address)
        try:
            async with self._session.get(
                f"http://{ip_address}/api/",
                timeout=DEFAULT_TIMEOUT,
            ) as response:
                if response.status != 200:
                    LOGGER.error("Unexpected status from /api/: %s", response.status)
                    return False
                versions = _parse_versions(await response.text())
                if any(v.startswith(f"{API_VERSION}.") for v in versions):
                    return True
                if any(v.startswith("v4.") for v in versions):
                    LOGGER.warning(
                        "Juke reported versions %s without v3 support; API v4 migration may be needed",
                        versions,
                    )
                return False
        except Exception as exc:  # noqa: BLE001
            LOGGER.error("Error connecting to Juke device: %s", exc)
            return False

    async def _request(
        self,
        method: str,
        ip_address: str,
        path: str,
        username: str,
        password: str,
        json_body: Any = None,
        expect_json: bool = True,
    ) -> Any:
        """Execute an authenticated request against the Juke v3 API."""
        url = f"http://{ip_address}/api/{API_VERSION}/{path.lstrip('/')}"
        headers = {"Authorization": f"Bearer {create_auth_header(username, password)}"}

        try:
            async with self._session.request(
                method,
                url,
                headers=headers,
                json=json_body,
                timeout=DEFAULT_TIMEOUT,
            ) as response:
                if response.status in (401, 403):
                    LOGGER.error("Authentication error (%s) on %s", response.status, path)
                    raise AuthenticationException
                if response.status != 200:
                    LOGGER.error("API error (%s) on %s", response.status, path)
                    raise UnexpectedException(response.status)

                if expect_json:
                    return await response.json()
                return await response.text()
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise UnexpectedException(str(exc)) from exc

    async def get_devices(self, ip_address: str, username: str, password: str) -> list[str]:
        """Get device list."""
        LOGGER.debug("Invoking get_devices with ip_address=%s", ip_address)
        contents = await self._request("GET", ip_address, "devices/", username, password)
        return contents["device_ids"]

    async def get_devices_info(self, ip_address: str, username: str, password: str) -> list[dict[str, Any]]:
        """Get info for all devices."""
        LOGGER.debug("Invoking get_devices_info with ip_address=%s", ip_address)
        return await self._request("GET", ip_address, "devices/info", username, password)

    async def get_server_device_id(self, ip_address: str, username: str, password: str) -> str | None:
        """Get server device ID."""
        LOGGER.debug("Invoking get_server_device_id with ip_address=%s", ip_address)
        contents = await self._request("GET", ip_address, "devices/server", username, password)
        device_ids = contents.get("device_ids") or []
        return device_ids[0] if device_ids else None

    async def get_device_connection_info(
        self, ip_address: str, username: str, password: str, device_id: str
    ) -> dict[str, Any]:
        """Get connection information."""
        return await self._request("GET", ip_address, f"devices/{device_id}/connection", username, password)

    async def get_zones(self, ip_address: str, username: str, password: str) -> dict[str, Any]:
        """Get zone ids."""
        return await self._request("GET", ip_address, "zones", username, password)

    async def get_zones_info(self, ip_address: str, username: str, password: str) -> list[dict[str, Any]]:
        """Get info for all zones."""
        return await self._request("GET", ip_address, "zones/info", username, password)

    async def get_zone_config(
        self, ip_address: str, username: str, password: str, zone_id: str
    ) -> dict[str, Any]:
        """Get zone config."""
        return await self._request("GET", ip_address, f"zones/{zone_id}", username, password)

    async def set_zone_volume(
        self, ip_address: str, username: str, password: str, zone_id: str, volume: int
    ) -> str:
        """Set zone volume."""
        LOGGER.debug("Setting zone %s volume=%s", zone_id, volume)
        return await self._request(
            "PUT",
            ip_address,
            f"zones/{zone_id}/volume",
            username,
            password,
            json_body={"volume": volume},
            expect_json=False,
        )

    async def set_zone_input(
        self, ip_address: str, username: str, password: str, zone_id: str, input_id: str | None
    ) -> str:
        """Set zone input."""
        LOGGER.debug("Setting zone %s input=%s", zone_id, input_id)
        payload = {"input_ids": [input_id]} if input_id else {"input_ids": []}
        return await self._request(
            "PUT",
            ip_address,
            f"zones/{zone_id}/input",
            username,
            password,
            json_body=payload,
            expect_json=False,
        )

    async def get_inputs(
        self, ip_address: str, username: str, password: str, class_filter: int | None = None
    ) -> dict[str, Any]:
        """Get input ids."""
        query = f"?class_filter={class_filter}" if class_filter is not None else ""
        return await self._request("GET", ip_address, f"inputs/{query}", username, password)

    async def get_inputs_info(
        self, ip_address: str, username: str, password: str, class_filter: int | None = None
    ) -> list[dict[str, Any]]:
        """Get info for all inputs."""
        query = f"?class_filter={class_filter}" if class_filter is not None else ""
        return await self._request("GET", ip_address, f"inputs/info{query}", username, password)

    async def get_input_config(
        self, ip_address: str, username: str, password: str, input_id: str
    ) -> dict[str, Any]:
        """Get input config."""
        return await self._request("GET", ip_address, f"inputs/{input_id}", username, password)

    async def get_available_inputs(
        self, ip_address: str, username: str, password: str, input_id: str
    ) -> list[str]:
        """Get available input types."""
        contents = await self._request(
            "GET", ip_address, f"inputs/{input_id}/available-types", username, password
        )
        return contents.get("available_types", [])

    async def set_input_type(
        self, ip_address: str, username: str, password: str, input_id: str, input_type: str
    ) -> str:
        """Set input type."""
        LOGGER.debug("Setting input %s type=%s", input_id, input_type)
        return await self._request(
            "PUT",
            ip_address,
            f"inputs/{input_id}/type",
            username,
            password,
            json_body={"type": input_type},
            expect_json=False,
        )

    async def set_input_volume(
        self, ip_address: str, username: str, password: str, input_id: str, volume: int
    ) -> str:
        """Set input volume."""
        LOGGER.debug("Setting input %s volume=%s", input_id, volume)
        return await self._request(
            "PUT",
            ip_address,
            f"inputs/{input_id}/volume",
            username,
            password,
            json_body={"volume": volume},
            expect_json=False,
        )

    async def enable_input(
        self, ip_address: str, username: str, password: str, input_id: str, enable: bool
    ) -> str:
        """Enable/disable an input."""
        LOGGER.debug("Setting input %s enable=%s", input_id, enable)
        return await self._request(
            "PUT",
            ip_address,
            f"inputs/{input_id}/enable",
            username,
            password,
            json_body={"enable": enable},
            expect_json=False,
        )
