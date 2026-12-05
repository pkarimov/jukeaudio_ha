"""Media player platform for Juke Audio."""
from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import JukeConfigEntry, JukeUpdateCoordinator
from .const import LOGGER
from .hub import JukeAudioDevice

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: JukeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Juke Audio media players from a config entry."""
    hub = config_entry.runtime_data.hub
    coordinator = config_entry.runtime_data.coordinator

    entities: list[MediaPlayerEntity] = []
    for juke in hub.jukes.values():
        for zone_id in juke.zones:
            entities.append(Zone(juke, coordinator, config_entry, zone_id))

        for input_id, input_data in juke.inputs.items():
            if input_data.get("input_class") == 0:
                entities.append(InputMediaPlayer(juke, coordinator, config_entry, input_id))

    if entities:
        async_add_entities(entities)


class JukeAudioMediaPlayerBase(CoordinatorEntity[JukeUpdateCoordinator], MediaPlayerEntity):
    """Base class for Juke Audio media players."""

    _attr_has_entity_name = True

    def __init__(
        self,
        juke: JukeAudioDevice,
        coordinator: JukeUpdateCoordinator,
        config_entry: JukeConfigEntry,
    ) -> None:
        """Initialize the media player."""
        super().__init__(coordinator)
        self._juke = juke
        self._config_entry = config_entry

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return self._juke.device_info


class Zone(JukeAudioMediaPlayerBase):
    """Zone media player."""

    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_content_type = MediaType.MUSIC
    _attr_supported_features = (
        MediaPlayerEntityFeature.SELECT_SOURCE | MediaPlayerEntityFeature.VOLUME_SET
    )

    def __init__(
        self,
        juke: JukeAudioDevice,
        coordinator: JukeUpdateCoordinator,
        config_entry: JukeConfigEntry,
        zone_id: str,
    ) -> None:
        """Initialize the zone media player."""
        super().__init__(juke, coordinator, config_entry)
        self._zone_id = zone_id
        self._attr_unique_id = f"zone_{zone_id}"

    @property
    def available(self) -> bool:
        """Return True if zone data is present."""
        return super().available and self._zone_id in self._juke.zones

    @property
    def name(self) -> str:
        """Return the name of the zone."""
        zone_name = self._juke.zones[self._zone_id].get("name", self._zone_id)
        return f"{zone_name} Zone"

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return additional attributes for the zone."""
        attributes: dict[str, object] = {}
        zone_data = self._juke.zones[self._zone_id]
        warnings = zone_data.get("warnings")
        if warnings:
            attributes["warnings"] = warnings
            attributes["warning_count"] = len(warnings)
        return attributes

    @property
    def state(self) -> MediaPlayerState:
        """State of the player."""
        zone_data = self._juke.zones[self._zone_id]
        if zone_data.get("active_input"):
            return MediaPlayerState.PLAYING
        if zone_data.get("enabled", True):
            return MediaPlayerState.ON
        return MediaPlayerState.OFF

    @property
    def media_title(self) -> str | None:
        """Title of current playing media."""
        zone_data = self._juke.zones[self._zone_id]
        active_input_id = zone_data.get("active_input")
        if active_input_id and active_input_id in self._juke.inputs:
            input_data = self._juke.inputs[active_input_id]
            if input_data.get("input_class") == 0:
                input_name = input_data.get("name")
                if input_name:
                    return f"Playing from {input_name}"
            input_type = input_data.get("input_type", "Unknown")
            return f"Playing from {input_type}"
        return None

    @property
    def icon(self) -> str:
        """Return dynamic icon based on state and warnings."""
        zone_data = self._juke.zones[self._zone_id]
        if zone_data.get("warnings"):
            return "mdi:speaker-message"
        if self.state == MediaPlayerState.PLAYING:
            return "mdi:speaker-play"
        if self.state == MediaPlayerState.ON:
            return "mdi:speaker"
        return "mdi:speaker-off"

    @property
    def volume_level(self) -> float | None:
        """Volume level of the media player (0..1)."""
        vol = self._juke.zones[self._zone_id].get("volume")
        if vol is None:
            return None
        return float(vol) / 100.0

    @property
    def source_list(self) -> list[str]:
        """List of available input sources."""
        sources = ["None"]
        for input_data in self._juke.hub.group_inputs.values():
            if input_data.get("enabled", True) and input_data.get("name"):
                sources.append(input_data["name"])
        return sources

    @property
    def source(self) -> str:
        """Currently selected input source."""
        zone_inputs = self._juke.zones[self._zone_id].get("input") or []
        for input_id in zone_inputs:
            if input_id in self._juke.hub.group_inputs:
                return self._juke.hub.group_inputs[input_id].get("name", "None")
        return "None"

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        LOGGER.debug("Setting volume to %s for zone %s", volume, self._zone_id)
        await self._juke.hub.set_zone_volume(self._zone_id, round(volume * 100))
        await self.coordinator.async_request_refresh()

    async def async_select_source(self, source: str) -> None:
        """Select input source."""
        input_id = None
        for cid, input_data in self._juke.hub.group_inputs.items():
            if input_data.get("name") == source:
                input_id = cid
                break

        LOGGER.debug("Setting input to %s for zone %s", input_id, self._zone_id)
        await self._juke.hub.set_zone_input(self._zone_id, input_id)
        await self.coordinator.async_request_refresh()


class InputMediaPlayer(JukeAudioMediaPlayerBase):
    """Input media player."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER

    def __init__(
        self,
        juke: JukeAudioDevice,
        coordinator: JukeUpdateCoordinator,
        config_entry: JukeConfigEntry,
        input_id: str,
    ) -> None:
        """Initialize the input media player."""
        super().__init__(juke, coordinator, config_entry)
        self._input_id = input_id
        self._attr_unique_id = f"input_{input_id}"

    @property
    def available(self) -> bool:
        """Return True if input data is present."""
        return super().available and self._input_id in self._juke.inputs

    @property
    def name(self) -> str:
        """Return the name of the input."""
        input_name = self._juke.inputs[self._input_id].get("name", self._input_id)
        return f"{input_name} Input"

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Flag media player features that are supported."""
        features = (
            MediaPlayerEntityFeature.SELECT_SOURCE
            | MediaPlayerEntityFeature.TURN_ON
            | MediaPlayerEntityFeature.TURN_OFF
        )
        input_data = self._juke.inputs[self._input_id]
        if input_data.get("volume") is not None:
            features |= MediaPlayerEntityFeature.VOLUME_SET
        return features

    @property
    def state(self) -> MediaPlayerState:
        """State of the player."""
        input_data = self._juke.inputs[self._input_id]
        return MediaPlayerState.ON if input_data.get("enabled", True) else MediaPlayerState.OFF

    @property
    def volume_level(self) -> float | None:
        """Volume level of the media player (0..1)."""
        vol = self._juke.inputs[self._input_id].get("volume")
        if vol is not None:
            return float(vol) / 100.0
        return None

    @property
    def source(self) -> str | None:
        """Currently selected input type."""
        return self._juke.inputs[self._input_id].get("input_type")

    @property
    def source_list(self) -> list[str]:
        """List of available input types."""
        available_types = list(self._juke.inputs[self._input_id].get("available_types") or [])
        current_source = self.source
        if current_source and current_source not in available_types:
            available_types.append(current_source)
        return available_types

    @property
    def icon(self) -> str:
        """Return dynamic icon based on input type."""
        icon_map = {
            "Airplay2": "mdi:cast-audio-variant",
            "DLNA": "mdi:cast-audio",
            "Spotify": "mdi:spotify",
            "USB-1": "mdi:usb",
            "USB-2": "mdi:usb",
            "Bluetooth": "mdi:bluetooth-audio",
            "RCA": "mdi:audio-input-rca",
            "Optical": "mdi:laser-pointer",
        }
        return icon_map.get(self.source or "", "mdi:music-box")

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        LOGGER.debug("Setting volume to %s for input %s", volume, self._input_id)
        await self._juke.hub.set_input_volume(self._input_id, round(volume * 100))
        await self.coordinator.async_request_refresh()

    async def async_select_source(self, source: str) -> None:
        """Select input type."""
        LOGGER.debug("Setting input type to %s for input %s", source, self._input_id)
        await self._juke.hub.set_input_type(self._input_id, source)
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        """Turn the input on (enable it)."""
        LOGGER.debug("Enabling input %s", self._input_id)
        await self._juke.hub.set_input_enabled(self._input_id, True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self) -> None:
        """Turn the input off (disable it)."""
        LOGGER.debug("Disabling input %s", self._input_id)
        await self._juke.hub.set_input_enabled(self._input_id, False)
        await self.coordinator.async_request_refresh()
