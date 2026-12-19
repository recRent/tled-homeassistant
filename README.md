# TLED for Home Assistant

Keeps **TLED scene panels** (ESPHome touch panels) in sync with the **TLED lighting
boards** (Matter over Thread) in the same room. There is nothing to configure.

## How it works

- A TLED panel shows the TLED boards that are in **the same Home Assistant area** as the
  panel. A panel with no area shows every board.
- Each board zone becomes a button on the panel. A zone still named "Light (Zone 1)"
  shows as "<board name> 1"; rename the light in HA (e.g. "Cove") and the panel uses that.
- The panel's title is the area name. Up to 6 zones per panel.
- The panel follows live state: on/off, brightness and the current effect.

Add a board later: pair it with HA (Matter), put it in the panel's area. That's it.

## Install

Home Assistant 2026.11 and newer (built-in Marketplace, which replaced HACS):

1. **Settings → Marketplace** (accept the community-content notice the first time).
2. **Add from link** (upper right) → enter `recRent/tled-homeassistant` → **Add**.
   If asked for a type, choose **Integration**. Connect GitHub if prompted.
3. Open the TLED page → **Install**. Restart Home Assistant if a repair asks you to.
4. **Settings → Devices & services**: TLED appears under **Discovered** as soon as a TLED
   panel is on the network. Click **Add**. (Or: Add Integration → TLED.)

Older Home Assistant with HACS: HACS → ⋮ → Custom repositories → this repository's URL,
category Integration → download → restart.

### Panel and board requirements

- Panel firmware built with `project: name: tled.scene_panel` and the `tled_sync` API
  action (TLED panel config v0.2 or later).
- In the ESPHome integration, the panel needs **Allow the device to perform Home
  Assistant actions** turned on, or its buttons can't control lights.
- Boards report manufacturer **TLED** over Matter. Each zone's Effect dropdown is the
  select whose options include "Pacifica".

## Development

`pip install pytest-homeassistant-custom-component` then `pytest tests`.
