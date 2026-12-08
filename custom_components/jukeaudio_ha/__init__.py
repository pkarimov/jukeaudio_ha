"""The Juke Audio integration."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_SCAN_INTERVAL, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import LOGGER
from .exceptions import AuthenticationException, UnexpectedException
from .hub import JukeAudioHub

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.MEDIA_PLAYER]


@dataclass
class JukeRuntimeData:
    """Runtime data stored on the config entry."""

    hub: JukeAudioHub
    coordinator: JukeUpdateCoordinator


type JukeConfigEntry = ConfigEntry[JukeRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: JukeConfigEntry) -> bool:
    """Set up Juke Audio from a config entry."""
    hub = JukeAudioHub(
        hass,
        entry.data[CONF_HOST],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )

    if not await hub.verify_connection():
        raise ConfigEntryNotReady(f"Could not connect to Juke Audio at {entry.data[CONF_HOST]}")

    try:
        await hub.initialize()
    except AuthenticationException as err:
        raise ConfigEntryAuthFailed from err
    except UnexpectedException as err:
        raise ConfigEntryNotReady(f"Error initializing Juke Audio: {err}") from err

    scan_interval = entry.data.get(CONF_SCAN_INTERVAL, 30)
    coordinator = JukeUpdateCoordinator(hass, entry, hub, scan_interval)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = JukeRuntimeData(hub=hub, coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: JukeConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


class JukeUpdateCoordinator(DataUpdateCoordinator[None]):
    """Juke data update coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: JukeConfigEntry,
        hub: JukeAudioHub,
        update_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name="Juke Audio Coordinator",
            update_interval=timedelta(seconds=update_interval),
        )
        LOGGER.debug("Juke data update interval: %s seconds", update_interval)
        self._hub = hub

    async def _async_update_data(self) -> None:
        """Fetch data from API endpoint."""
        try:
            async with asyncio.timeout(60):
                await self._hub.fetch_data()
        except AuthenticationException as err:
            raise ConfigEntryAuthFailed from err
        except UnexpectedException as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err
