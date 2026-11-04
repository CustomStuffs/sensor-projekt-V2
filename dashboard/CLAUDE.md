# Dashboard Agent

> **Scope: `dashboard/` only. Do not read, modify, or suggest changes to files outside this directory.**

Vanilla HTML/JS frontend. No build step, no framework, no bundler. Served as static files by the FastAPI server.

## Stack

- Plain HTML5 + CSS3
- Vanilla JavaScript (ES2020 modules)
- Chart.js (loaded via CDN) for time-series charts

**No framework unless explicitly changed.** If you're tempted to add React/Vue/Svelte — don't. Ask first.

## File Layout

```
dashboard/
├── index.html       # single-page app shell, loads all scripts
├── src/
│   ├── api.js       # all fetch() calls to backend — one function per endpoint
│   ├── charts.js    # Chart.js setup, dataset management, sensor toggles
│   ├── relay.js     # relay manual button + automation rule editor UI
│   ├── calibrate.js # calibration wizard (pH, soil, EC) over read_raw / set_calibration / ec_cal
│   └── app.js       # page init, device selector, wires everything together
└── styles/
    └── main.css
```

## API Endpoints Used

All base URLs are relative (same host, port 8080). Full shapes in root `CLAUDE.md`.

| Call | Where used |
|------|-----------|
| `GET /api/devices` | `app.js` — populates device selector on load |
| `GET /api/readings?...` | `api.js` → `charts.js` — fetches data for chart |
| `POST /api/commands` | `relay.js` — relay_on / relay_off; `calibrate.js` — read_raw, set_calibration, ec_cal |
| `GET /api/commands/{id}` | `api.waitForAck()` — polls every 1 s until the hub acks (relay 15 s, calibration 30 s) |
| `GET/POST /api/schedule/{id}` | `relay.js` — schedule editor |

## How to Add a New Sensor

1. Add a toggle `<input type="checkbox">` in `index.html`
2. Add a dataset to the chart in `charts.js` keyed by the new field name
3. The API already returns the new field if the server was updated — nothing else needed here

## Relay UI

- Manual buttons: one ON/OFF row per relay (Relay 1 = W6, Relay 2 = W7) plus a shared duration in minutes; sends `POST /api/commands` with `action`, `duration_s` and `relay`, then shows "sending…" → "Relay 1 is on for 5 min" once the hub acks, or "waiting for the hub…" for a sleeping hub
- Schedule editor: each slot has a relay (column + selector); saved with `relay`, older slots without it show as relay 1
- Status indicator: result of the last click (from the ack)
- Header: "● Online" when the device's `last_seen` is under 90 s old (always-online hubs long-poll), else "Last seen: …"
- Chart legend is on (one entry per ticked sensor)
- Rule display: read-only view of `relay_rules` from latest device config (future feature)

## Rules

- All backend calls go through `api.js` — no raw fetch() in other files
- Device selector in `app.js` determines which `device_id` is used globally
- No inline styles — everything in `main.css`
