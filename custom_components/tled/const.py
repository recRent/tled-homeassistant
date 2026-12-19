"""Constants for the TLED integration."""

DOMAIN = "tled"

# TLED scene panels are ESPHome devices built with `project: tled.scene_panel`.
# HA's ESPHome integration turns that into manufacturer "tled", model "scene_panel".
PANEL_MANUFACTURER = "tled"
PANEL_MODEL = "scene_panel"

# TLED lighting boards are Matter devices whose Basic Information vendor name is "TLED".
BOARD_MANUFACTURER = "TLED"

# A board's Effect dropdown is the select entity whose options include this effect.
# (The other selects on a board, e.g. power-on behaviour, never offer it.)
EFFECT_MARKER = "Pacifica"

# The panel has six zone slots.
MAX_ZONES = 6

# Fired by a panel when it connects to HA, so it gets its zones immediately.
HELLO_EVENT = "esphome.tled_panel_hello"

# ESPHome action on the panel: HA exposes it as esphome.<node>_tled_sync.
SYNC_ACTION = "tled_sync"

# ESPHome config entries keep the device's node name under this key.
ESPHOME_NODE_KEY = "device_name"
