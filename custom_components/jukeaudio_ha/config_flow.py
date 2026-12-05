"""Config flow for Juke Audio integration."""
from __future__ import annotations

from collections.abc import Mapping
import ipaddress
import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_SCAN_INTERVAL, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, LOGGER
from .exceptions import AuthenticationException, UnexpectedException
from .hub import JukeAudioHub

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default="juke.local"): str,
        vol.Required(CONF_USERNAME, default="Admin"): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(CONF_SCAN_INTERVAL, default=30): int,
    }
)


def host_valid(host: str) -> bool:
    """Return True if hostname or IP address is valid."""
    try:
        return ipaddress.ip_address(host).version in (4, 6)
    except ValueError:
        disallowed = re.compile(r"[^a-zA-Z\d\-]")
        return all(x and not disallowed.search(x) for x in host.split("."))


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> list[str]:
    """Validate the user input allows us to connect."""
    if not host_valid(data[CONF_HOST]):
        raise CannotConnect

    if CONF_SCAN_INTERVAL in data:
        try:
            update_interval = int(data[CONF_SCAN_INTERVAL])
        except (TypeError, ValueError) as err:
            raise InvalidUpdateInterval from err
        if update_interval < 5:
            raise InvalidUpdateInterval

    hub = JukeAudioHub(hass, data[CONF_HOST], data[CONF_USERNAME], data[CONF_PASSWORD])

    if not await hub.verify_connection():
        raise CannotConnect

    LOGGER.debug("Successfully reached the Juke amplifier on the network")
    return await hub.get_devices()


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Juke Audio."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnect:
                LOGGER.exception("Failed to reach Juke amplifier on the network")
                errors["base"] = "cannot_connect"
            except InvalidUpdateInterval:
                errors["base"] = "invalid_update_interval"
            except AuthenticationException:
                LOGGER.exception("Failed to authenticate")
                errors["base"] = "invalid_auth"
            except UnexpectedException:
                LOGGER.exception("Unexpected API exception")
                errors["base"] = "unknown"
            except Exception:  # noqa: BLE001
                LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                if info:
                    await self.async_set_unique_id(info[0])
                    self._abort_if_unique_id_configured()
                    title = info[0]
                else:
                    title = user_input[CONF_HOST]
                LOGGER.debug("Juke devices: %s. Registering with %s", info, title)
                return self.async_create_entry(title=title, data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication request."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Prompt user for new credentials during reauth."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            merged_data = {**reauth_entry.data, **user_input}
            try:
                await validate_input(self.hass, merged_data)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except AuthenticationException:
                errors["base"] = "invalid_auth"
            except Exception:  # noqa: BLE001
                LOGGER.exception("Unexpected exception during reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates=user_input,
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME, default=reauth_entry.data.get(CONF_USERNAME, "Admin")
                ): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidUpdateInterval(HomeAssistantError):
    """Error to indicate incorrect update interval setting."""
