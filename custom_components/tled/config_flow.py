"""Config flow for TLED: nothing to configure, just confirm."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import DOMAIN


class TledConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the TLED setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Added by hand, or confirmed after a panel was discovered."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="TLED", data={})
        return self.async_show_form(step_id="user")

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """A TLED panel was seen on the network: offer to set TLED up."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        self._set_confirm_only()
        return await self.async_step_user()
