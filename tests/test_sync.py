from homeassistant.core import ServiceCall
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant import config_entries
from datetime import timedelta
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.tled.const import DOMAIN


async def _setup_world(hass):
    calls = []
    async def handler(call: ServiceCall):
        calls.append(dict(call.data))
    hass.services.async_register("esphome", "tled_panel_great_room_tled_sync", handler)

    area = ar.async_get(hass).async_create("Living Room")
    matter = MockConfigEntry(domain="matter"); matter.add_to_hass(hass)
    esph = MockConfigEntry(domain="esphome", data={"device_name": "tled-panel-great-room"}); esph.add_to_hass(hass)
    devreg = dr.async_get(hass); entreg = er.async_get(hass)
    board = devreg.async_get_or_create(config_entry_id=matter.entry_id, identifiers={("matter", "b1")},
                                       manufacturer="TLED", model="SLR-RGB-2Z-24V", name="Media Wall")
    devreg.async_update_device(board.id, area_id=area.id)
    panel = devreg.async_get_or_create(config_entry_id=esph.entry_id, identifiers={("esphome", "p1")},
                                       manufacturer="tled", model="scene_panel", name="Great Room Panel")
    devreg.async_update_device(panel.id, area_id=area.id)
    l1 = entreg.async_get_or_create("light", "matter", "l1", device_id=board.id, config_entry=matter,
                                    suggested_object_id="media_wall_light_zone_1", original_name="Light (Zone 1)")
    l2 = entreg.async_get_or_create("light", "matter", "l2", device_id=board.id, config_entry=matter,
                                    suggested_object_id="media_wall_light_zone_2", original_name="Light (Zone 2)")
    entreg.async_update_entity(l2.entity_id, name="Cove")
    s1 = entreg.async_get_or_create("select", "matter", "s1", device_id=board.id, config_entry=matter,
                                    suggested_object_id="media_wall_effect", original_name="Effect")
    s2 = entreg.async_get_or_create("select", "matter", "s2", device_id=board.id, config_entry=matter,
                                    suggested_object_id="media_wall_effect_2", original_name="Effect")
    s3 = entreg.async_get_or_create("select", "matter", "s3", device_id=board.id, config_entry=matter,
                                    suggested_object_id="media_wall_power_on_behavior_zone_1", original_name="Power-on behavior (Zone 1)")
    opts = ["Plain White", "Pacifica", "Fire"]
    hass.states.async_set(l1.entity_id, "on", {"brightness": 180})
    hass.states.async_set(l2.entity_id, "off", {})
    hass.states.async_set(s1.entity_id, "Plain White", {"options": opts})
    hass.states.async_set(s2.entity_id, "Fire", {"options": opts})
    hass.states.async_set(s3.entity_id, "Previous", {"options": ["On", "Previous"]})
    return calls, l1, l2, s1, s2


async def test_sync_and_state_push(hass):
    calls, l1, l2, s1, s2 = await _setup_world(hass)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN); entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    sync = entry.runtime_data
    await sync.async_sync()
    await hass.async_block_till_done()
    last = calls[-1]
    print(last)
    assert last["room"] == "Living Room"
    assert last["names"] == ["Media Wall 1", "Cove"]
    assert last["lights"] == [l1.entity_id, l2.entity_id]
    assert last["effects"] == [s1.entity_id, s2.entity_id]
    assert last["ons"] == [True, False] and last["levels"] == [71, 0]
    assert last["fx_now"] == ["Plain White", "Fire"]
    n = len(calls)
    hass.states.async_set(l2.entity_id, "on", {"brightness": 255})
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert len(calls) > n and calls[-1]["levels"] == [71, 100]
    n = len(calls)
    hass.states.async_set("light.kitchen", "on", {})
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=4))
    await hass.async_block_till_done()
    assert len(calls) == n   # unrelated light: no sync
    # panel offline (action gone): sync must not raise
    hass.services.async_remove("esphome", "tled_panel_great_room_tled_sync")
    await sync.async_sync()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_config_flow_user(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry" and result["title"] == "TLED"
