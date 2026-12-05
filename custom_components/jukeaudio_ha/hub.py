"""Hub for Juke Audio."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity import DeviceInfo

from .api import JukeAudioClientV3
from .const import DOMAIN, LOGGER
from .exceptions import UnexpectedException


def _extract_device_id(entity_id: str) -> str:
    """Extract device_id prefix from zone_id or input_id."""
    parts = entity_id.split("-")
    if len(parts) >= 2:
        return f"{parts[0]}-{parts[1]}"
    return entity_id


class JukeAudioHub:
    """Hub class for Juke Audio."""

    def __init__(
        self,
        hass: HomeAssistant,
        ip_address: str,
        username: str,
        password: str,
    ) -> None:
        self._hass = hass
        self._ip_address = ip_address
        self._username = username
        self._password = password
        self.jukes: dict[str, JukeAudioDevice] = {}
        self.group_inputs: dict[str, dict[str, Any]] = {}
        self.client: JukeAudioClientV3 | None = None
        self._server_device_id: str | None = None

    async def verify_connection(self) -> bool:
        """Test if we can connect to the host."""
        session = async_get_clientsession(self._hass)
        client = JukeAudioClientV3(session)
        if await client.can_connect_to_juke(self._ip_address):
            self.client = client
            return True
        return False

    async def get_devices(self) -> list[str]:
        """Test if we can authenticate to the host."""
        assert self.client is not None
        return await self.client.get_devices(self._ip_address, self._username, self._password)

    async def initialize(self) -> None:
        """Initialize hub."""
        assert self.client is not None
        self._server_device_id = await self.client.get_server_device_id(
            self._ip_address, self._username, self._password
        )

    async def set_zone_input(self, zone_id: str, input_id: str | None) -> str:
        """Set zone input."""
        assert self.client is not None
        return await self.client.set_zone_input(
            self._ip_address, self._username, self._password, zone_id, input_id
        )

    async def set_zone_volume(self, zone_id: str, volume: int) -> str:
        """Set zone volume."""
        assert self.client is not None
        return await self.client.set_zone_volume(
            self._ip_address, self._username, self._password, zone_id, volume
        )

    async def set_input_type(self, input_id: str, input_type: str) -> str:
        """Set input type."""
        assert self.client is not None
        return await self.client.set_input_type(
            self._ip_address, self._username, self._password, input_id, input_type
        )

    async def set_input_volume(self, input_id: str, volume: int) -> str:
        """Set the volume for a specific input (0-100)."""
        assert self.client is not None
        return await self.client.set_input_volume(
            self._ip_address, self._username, self._password, input_id, volume
        )

    async def set_input_enabled(self, input_id: str, enabled: bool) -> str:
        """Enable or disable a specific input."""
        assert self.client is not None
        return await self.client.enable_input(
            self._ip_address, self._username, self._password, input_id, enabled
        )

    async def fetch_data(self) -> None:
        """Fetch latest state from Juke API."""
        if self.client is None:
            if not await self.verify_connection():
                raise UnexpectedException("Could not connect to Juke Audio")

        assert self.client is not None
        devices = await self.client.get_devices_info(self._ip_address, self._username, self._password)
        zones = await self.client.get_zones_info(self._ip_address, self._username, self._password)
        inputs = await self.client.get_inputs_info(self._ip_address, self._username, self._password)

        LOGGER.debug("Juke devices info: %s", devices)
        LOGGER.debug("Juke zone info: %s", zones)
        LOGGER.debug("Juke input info: %s", inputs)

        for device in devices:
            device_id = device.get("device_id")
            if not device_id:
                continue
            if device_id not in self.jukes:
                self.jukes[device_id] = JukeAudioDevice(self)
                LOGGER.debug("Initialized JukeAudioDevice for %s", device_id)
            self.jukes[device_id].update(device)

        for z in zones:
            zone_id = z.get("zone_id")
            if not zone_id:
                continue
            zone_device_id = _extract_device_id(zone_id)
            if zone_device_id in self.jukes:
                self.jukes[zone_device_id].zones[zone_id] = z

        new_group_inputs: dict[str, dict[str, Any]] = {}
        for i in inputs:
            input_id = i.get("input_id")
            if not input_id:
                continue
            input_device_id = _extract_device_id(input_id)
            if input_device_id in self.jukes:
                self.jukes[input_device_id].inputs[input_id] = i

            if i.get("input_class") == 0:
                new_group_inputs[input_id] = i

        self.group_inputs = new_group_inputs


class JukeAudioDevice:
    """HA device for Juke Audio."""

    def __init__(self, hub: JukeAudioHub) -> None:
        self.hub = hub
        self._device_id: str = ""
        self.config: dict[str, Any] = {}
        self.connection_info: dict[str, Any] | None = None
        self.device_metrics: dict[str, Any] | None = None
        self.device_attributes: dict[str, Any] = {}
        self.uid_base: str = ""
        self.zones: dict[str, dict[str, Any]] = {}
        self.inputs: dict[str, dict[str, Any]] = {}

    def update(self, device_info: dict[str, Any]) -> None:
        """Update device information."""
        self._device_id = device_info.get("device_id", self._device_id)
        self.config = device_info.get("config") or {}
        self.connection_info = device_info.get("connection")
        self.device_metrics = device_info.get("metrics")
        self.device_attributes = device_info.get("attributes") or {}
        self.uid_base = self.device_attributes.get("serial_number", self._device_id)
        self.zones = {}
        self.inputs = {}

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        name = self.config.get("name") or self._device_id
        serial = self.device_attributes.get("serial_number", self._device_id)

        return DeviceInfo(
            identifiers={(DOMAIN, f"{serial}")},
            name=name,
            manufacturer="Juke Audio",
            sw_version=self.device_attributes.get("firmware_version"),
        )
