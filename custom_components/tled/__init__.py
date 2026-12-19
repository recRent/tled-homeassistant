"""TLED: keeps TLED scene panels in sync with the TLED lighting boards in their room."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, callback

from .sync import TledSync

type TledConfigEntry = ConfigEntry[TledSync]


async def async_setup_entry(hass: HomeAssistant, entry: TledConfigEntry) -> bool:
    """Set up TLED from a config entry."""
    sync = TledSync(hass)
    entry.runtime_data = sync

    if hass.is_running:
        sync.async_start()
    else:

        @callback
        def _start(_event: Event) -> None:
            sync.async_start()

        entry.async_on_unload(
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _start)
        )

    entry.async_on_unload(sync.async_stop)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TledConfigEntry) -> bool:
    """Unload a config entry."""
    return True
