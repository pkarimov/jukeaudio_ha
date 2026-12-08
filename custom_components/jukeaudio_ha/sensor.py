"""Sensor platform for Juke Audio."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.components.sensor.const import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import JukeConfigEntry, JukeUpdateCoordinator
from .hub import JukeAudioDevice

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: JukeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Juke Audio sensors from a config entry."""
    hub = config_entry.runtime_data.hub
    coordinator = config_entry.runtime_data.coordinator

    entities: list[SensorEntity] = []
    for juke in hub.jukes.values():
        entities.extend(
            [
                SignalStrength(juke, coordinator, config_entry),
                ConnectionType(juke, coordinator, config_entry),
                SSID(juke, coordinator, config_entry),
                Uptime(juke, coordinator, config_entry),
                CpuUsage(juke, coordinator, config_entry),
                DiskUsage(juke, coordinator, config_entry),
                RamUsage(juke, coordinator, config_entry),
            ]
        )

    if entities:
        async_add_entities(entities)


class JukeAudioSensorBase(CoordinatorEntity[JukeUpdateCoordinator], SensorEntity):
    """Base class for Juke Audio sensors."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        juke: JukeAudioDevice,
        coordinator: JukeUpdateCoordinator,
        config_entry: JukeConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._juke = juke
        self._config_entry = config_entry

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return self._juke.device_info


class SignalStrength(JukeAudioSensorBase):
    """Signal Strength sensor."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_icon = "mdi:signal"
    _attr_name = "Signal Strength"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_signal_strength"

    @property
    def native_value(self) -> int | None:
        if self._juke.connection_info is None:
            return None
        return self._juke.connection_info.get("signal_strength")


class ConnectionType(JukeAudioSensorBase):
    """Connection Type sensor."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["none", "wifi", "ethernet"]
    _attr_name = "Connection Type"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_connection_type"

    @property
    def native_value(self) -> str | None:
        if self._juke.connection_info is None:
            return None
        return self._juke.connection_info.get("type")


class SSID(JukeAudioSensorBase):
    """SSID sensor."""

    _attr_name = "SSID"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_ssid"

    @property
    def native_value(self) -> str | None:
        if self._juke.connection_info is None:
            return None
        return self._juke.connection_info.get("ssid")


class Uptime(JukeAudioSensorBase):
    """Uptime sensor."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_name = "Uptime"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_uptime"

    @property
    def native_value(self) -> int | None:
        if self._juke.connection_info is None:
            return None
        return self._juke.connection_info.get("uptime")


class CpuUsage(JukeAudioSensorBase):
    """CPU Usage sensor."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_name = "CPU Usage"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_cpu_usage"

    @property
    def native_value(self) -> int | None:
        if self._juke.device_metrics is None:
            return None
        return self._juke.device_metrics.get("cpu_usage")


class DiskUsage(JukeAudioSensorBase):
    """Disk Usage sensor."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_name = "Disk Usage"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_disk_usage"

    @property
    def native_value(self) -> int | None:
        if self._juke.device_metrics is None:
            return None
        return self._juke.device_metrics.get("disk_usage")


class RamUsage(JukeAudioSensorBase):
    """RAM Usage sensor."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_name = "RAM Usage"

    def __init__(self, juke: JukeAudioDevice, coordinator: JukeUpdateCoordinator, config_entry: JukeConfigEntry) -> None:
        super().__init__(juke, coordinator, config_entry)
        self._attr_unique_id = f"{juke.uid_base}_ram_usage"

    @property
    def native_value(self) -> int | None:
        if self._juke.device_metrics is None:
            return None
        return self._juke.device_metrics.get("ram_usage")
