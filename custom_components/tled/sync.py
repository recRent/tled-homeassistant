"""Push TLED board zones to TLED scene panels.

Every panel gets the zones of the TLED boards in its own HA area (or every board,
when the panel has no area), plus their live on/brightness/effect state, through
the panel's ESPHome action `esphome.<node>_tled_sync`.
"""

from __future__ import annotations

from datetime import timedelta
import logging
import re
from typing import Any

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .const import (
    BOARD_MANUFACTURER,
    EFFECT_MARKER,
    ESPHOME_NODE_KEY,
    HELLO_EVENT,
    MAX_ZONES,
    PANEL_MANUFACTURER,
    PANEL_MODEL,
    SYNC_ACTION,
)

_LOGGER = logging.getLogger(__name__)

_ZONE_NUMBER = re.compile(r"Zone (\d+)")
_SAFETY_INTERVAL = timedelta(minutes=5)


class TledSync:
    """Keeps every TLED panel's zone list and state current."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._watched: set[str] = set()
        self._unsubs: list = []
        # Bursts (All Off turning six lights off, a board being paired) become one sync.
        self._debouncer = Debouncer(
            hass, _LOGGER, cooldown=0.3, immediate=False, function=self.async_sync
        )

    # ------------------------------------------------------------------ lifecycle
    @callback
    def async_start(self) -> None:
        """Start listening and do a first sync."""
        bus = self.hass.bus
        self._unsubs = [
            bus.async_listen(HELLO_EVENT, self._on_hello),
            bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_change),
            bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_change),
            bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._on_change),
            bus.async_listen(EVENT_STATE_CHANGED, self._on_state_changed),
            async_track_time_interval(self.hass, self._on_interval, _SAFETY_INTERVAL),
        ]
        self._debouncer.async_schedule_call()

    @callback
    def async_stop(self) -> None:
        """Stop listening."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        self._debouncer.async_shutdown()

    # ------------------------------------------------------------------ triggers
    @callback
    def _on_change(self, _event: Event) -> None:
        self._debouncer.async_schedule_call()

    @callback
    def _on_hello(self, _event: Event) -> None:
        # A panel just connected. Its action may register a moment after the
        # hello arrives, so sync now and once more a few seconds later.
        self._debouncer.async_schedule_call()
        async_call_later(self.hass, 5, self._on_interval)

    @callback
    def _on_interval(self, _now: Any) -> None:
        self._debouncer.async_schedule_call()

    @callback
    def _on_state_changed(self, event: Event) -> None:
        if event.data.get("entity_id") in self._watched:
            self._debouncer.async_schedule_call()

    # ------------------------------------------------------------------ the sync
    async def async_sync(self) -> None:
        """Find panels and boards, then send each panel its zones."""
        hass = self.hass
        dev_reg = dr.async_get(hass)
        ent_reg = er.async_get(hass)
        area_reg = ar.async_get(hass)

        boards: list[dr.DeviceEntry] = []
        panels: list[tuple[dr.DeviceEntry, str]] = []
        for dev in dev_reg.devices.values():
            if dev.disabled:
                continue
            entries = [
                e
                for e in (
                    hass.config_entries.async_get_entry(eid) for eid in dev.config_entries
                )
                if e is not None
            ]
            domains = {e.domain for e in entries}
            if "matter" in domains and (dev.manufacturer or "") == BOARD_MANUFACTURER:
                boards.append(dev)
            elif (
                "esphome" in domains
                and (dev.manufacturer or "").lower() == PANEL_MANUFACTURER
                and dev.model == PANEL_MODEL
            ):
                node = next(
                    (
                        e.data.get(ESPHOME_NODE_KEY)
                        for e in entries
                        if e.domain == "esphome" and e.data.get(ESPHOME_NODE_KEY)
                    ),
                    None,
                )
                if node:
                    panels.append((dev, node))

        zones: list[tuple[str | None, dict[str, Any]]] = []
        watched: set[str] = set()
        for dev in sorted(boards, key=lambda d: (d.name_by_user or d.name or "").lower()):
            zones.extend(self._board_zones(dev, ent_reg, watched))
        self._watched = watched

        for panel, node in panels:
            service = f"{node.replace('-', '_')}_{SYNC_ACTION}"
            if not hass.services.has_service("esphome", service):
                _LOGGER.debug("Panel %s is not connected (no esphome.%s)", node, service)
                continue
            area_id = panel.area_id
            mine = [z for a, z in zones if not area_id or a == area_id][:MAX_ZONES]
            area = area_reg.async_get_area(area_id) if area_id else None
            data = {
                "room": area.name if area else "TLED",
                "names": [z["name"] for z in mine],
                "lights": [z["light"] for z in mine],
                "effects": [z["effect"] for z in mine],
                "ons": [z["on"] for z in mine],
                "levels": [z["level"] for z in mine],
                "fx_now": [z["fx"] for z in mine],
            }
            try:
                await hass.services.async_call("esphome", service, data, blocking=True)
            except Exception:  # noqa: BLE001 - one bad panel must not stop the rest
                _LOGGER.warning("Could not sync TLED panel %s", node, exc_info=True)

    def _board_zones(
        self, dev: dr.DeviceEntry, ent_reg: er.EntityRegistry, watched: set[str]
    ) -> list[tuple[str | None, dict[str, Any]]]:
        """Zones of one board: each light paired with its Effect select, in id order."""
        hass = self.hass
        board_name = dev.name_by_user or dev.name or "TLED"
        entries = sorted(
            er.async_entries_for_device(ent_reg, dev.id), key=lambda e: e.entity_id
        )
        lights = [e for e in entries if e.domain == "light"]
        effects = []
        for e in entries:
            if e.domain != "select":
                continue
            state = hass.states.get(e.entity_id)
            if state and EFFECT_MARKER in (state.attributes.get("options") or []):
                effects.append(e.entity_id)

        out = []
        for i, light in enumerate(lights):
            state = hass.states.get(light.entity_id)
            effect = effects[i] if i < len(effects) else ""
            fx_state = hass.states.get(effect) if effect else None
            on = state is not None and state.state == "on"
            brightness = state.attributes.get("brightness") if state else None
            if not on:
                level = 0
            elif brightness is None:
                level = 100
            else:
                level = max(1, round(int(brightness) * 100 / 255))
            watched.add(light.entity_id)
            if effect:
                watched.add(effect)
            out.append(
                (
                    light.area_id or dev.area_id,
                    {
                        "name": _zone_label(light, board_name, i, len(lights)),
                        "light": light.entity_id,
                        "effect": effect,
                        "on": on,
                        "level": level,
                        "fx": fx_state.state if fx_state else "",
                    },
                )
            )
        return out


def _zone_label(light: er.RegistryEntry, board_name: str, index: int, count: int) -> str:
    """What the panel's zone button says.

    A name you gave the light in HA wins ("Cove"). Otherwise the board's
    default "Light (Zone N)" becomes "<board name> N", or just the board name
    for a single-zone board.
    """
    if light.name:
        return light.name
    if count == 1:
        return board_name
    match = _ZONE_NUMBER.search(light.original_name or "")
    return f"{board_name} {match.group(1) if match else index + 1}"
