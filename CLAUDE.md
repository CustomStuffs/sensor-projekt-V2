# Sensor Hub — Master Agent

Outdoor environmental monitoring system based on Raspberry Pi Pico W. Four independent subprojects, each with its own CLAUDE.md. Work inside a subproject without touching others.

## System Data Flow

```
Pico W (MicroPython)
  └─ POST JSON ──► RPi FastAPI server (port 8080)
                      └─ SQLite DB
                      └─ Static files ──► Browser dashboard
```

## Subproject Ownership

| Folder | Owns | Must not touch |
|--------|------|----------------|
| `hardware/` | PCB schematic, BOM, KiCad files | any code |
| `firmware/` | MicroPython source, tools scripts | server/, dashboard/ |
| `server/` | FastAPI app, SQLite schema | firmware/, dashboard/src/ |
| `dashboard/` | HTML/JS/CSS frontend | server/, firmware/ |

**Rule: never change an API endpoint shape without updating `firmware/CLAUDE.md`, `server/CLAUDE.md`, and `dashboard/CLAUDE.md` in the same session.**

---

## API Contract (single source of truth)

### POST /api/time — time sync, Pico W calls before every upload
```json
Request:  { "device_id": "pico_001", "uptime_ms": 123456 }
Response: {
  "unix_ts": 1748000000,
  "config": {
    "interval_s": 1800,
    "relay_schedule": [
      { "time": "08:00", "duration_s": 600, "days": ["mon","wed","fri"], "skip_if": null, "relay": 1 }
    ],
    "utc_offset_s": 3600
  }
}
```
`utc_offset_s` is the station's (Pi's) offset from UTC right now (`timedatectl set-timezone Europe/Zurich`), DST included. Schedule `time` values are local time; the firmware compares them against UTC + `utc_offset_s`. An always-online hub calls this once a minute too, so a saved schedule arrives within a minute.
`relay_schedule` is an empty array if no schedule is saved. `skip_if` is null or `{ "sensor": "soil_pct", "op": ">=", "value": 60 }`.

### POST /api/readings — sensor data upload
```json
Request: {
  "device_id": "pico_001",
  "fw": "1.0.0",
  "vbus_mv": 4850,
  "readings": [{
    "ts": 1748000000,
    "ph": 6.8,
    "ec_us": 1250,
    "temp_c": 22.5,
    "humidity_pct": 65.2,
    "lux": 850,
    "soil_pct": 45,
    "motion": false,
    "water_level": 0.0,
    "probe_temp_c": 18.4
  }]
}
Response: { "ok": true, "stored": 1 }
```
All sensor fields are nullable (null if sensor not connected). Duplicate (device_id + ts) rows silently ignored.

### GET /api/commands?device_id=pico_001&wait=25 — Pico W polls for commands
```json
Response: { "commands": [{ "id": 42, "action": "relay_on", "duration_s": 300, "relay": 1, "params": null }] }
```
`wait` (0–30 s, default 0): long poll. With no pending command the server holds the request until one is posted for this device (answers within ~0.1 s) or `wait` passes (empty list). An always-online hub loops on this; a battery hub calls it once per cycle without `wait`. Every call updates the device's `last_seen`, so the dashboard shows an always-online hub as online.

### POST /api/commands/42/ack — Pico W acknowledges executed command
```json
Request:  { "result": { "ok": true, "v": 1.652 } }      (body optional; result = what the command returned)
Response: { "ok": true }
```

### GET /api/commands/42 — dashboard checks whether a command was carried out
```json
Response: { "id": 42, "action": "read_raw", "relay": 1, "acked": true, "result": { "ok": true, "v": 1.652 } }
```
404 for an unknown id. `result` is null until the ack (or if the ack had none).

### POST /api/commands — dashboard posts manual relay command
```json
Request:  { "device_id": "pico_001", "action": "relay_on", "duration_s": 300, "relay": 2 }
Response: { "id": 42, "queued": true }
```
`action` values (anything else → 422), with `params` and the ack `result`:

| action | params | result |
|--------|--------|--------|
| `relay_on` / `relay_off` | — (`duration_s`, `relay`) | `{ "ok": true }` |
| `read_raw` | `{ "sensor": "ph" \| "soil" \| "ec" }` | `{ "ok": true, "v": 1.652 }` (pH, volts) · `{ "ok": true, "raw": 41234 }` (soil ADC) · `{ "ok": true, "ec_us": 12750 }` |
| `set_calibration` | `{ "ph": { "v_at_ph4", "v_at_ph7" } }` · `{ "soil": { "dry_count", "wet_count" } }` · `{ "probe_temp": { "ntc_r0", "ntc_b" } }` (numbers) | `{ "ok": true }`; the hub writes them to `config.json` |
| `ec_cal` | `{ "step": "dry" \| "low" \| "high" \| "one" \| "clear", "value": 12880 }` (value for low/high/one, µS/cm) | `{ "ok": true, "cal": "?CAL,2" }`; stored on the EZO-EC |

On failure `result` is `{ "ok": false, "error": "..." }`. The calibration actions drive the dashboard wizard; they need an always-online hub (a battery hub answers only at its next cycle).

**`relay`** (commands and schedule slots): which on-board relay — `1` = K1 (GP10, terminal W6), `2` = K2 (GP15, terminal W7). Optional, default `1`; any other value → 422. Older slots/commands without the field mean relay 1 everywhere (server returns them as stored, firmware and dashboard default to 1).

### GET /api/schedule/{device_id} — dashboard fetches saved schedule
```json
Response: { "schedule": [{ "time": "08:00", "duration_s": 600, "days": ["mon","wed","fri"], "skip_if": null, "relay": 1 }] }
```

### POST /api/schedule/{device_id} — dashboard saves schedule
```json
Request:  { "schedule": [{ "time": "08:00", "duration_s": 600, "days": ["mon","wed","fri"], "skip_if": null, "relay": 1 }] }
Response: { "ok": true }
```
Replaces the full schedule for that device. Firmware receives it on the next `POST /api/time` (within a minute for an always-online hub).

### GET /api/readings?device_id=pico_001&from=TS&to=TS&limit=500
```json
Response: { "readings": [...], "total": 142 }
```

### GET /api/devices
```json
Response: { "devices": [{ "id": "pico_001", "last_seen": 1748000000, "fw": "1.0.0" }] }
```

---

## Stack Summary

- **Firmware**: MicroPython 1.28+ on Pico W (`RPI_PICO_W` build)
- **Server**: FastAPI + uvicorn + aiosqlite, runs on Raspberry Pi
- **Remote access**: Tailscale VPN — no auth layer needed, no port forwarding
- **Dashboard**: Vanilla HTML/JS, served as static files by the FastAPI server
- **Relay**: Auto rules (config.json) + schedule + manual override from dashboard (command queue, long poll: an always-online hub switches within ~1 s)
- **First setup**: the hub opens its own WiFi `SensorHub-xxxx` with a setup page (WiFi, station address, hub name, sensors) — `firmware/src/setup/portal.py`
- **Calibration**: dashboard wizard → `read_raw` / `set_calibration` / `ec_cal` commands
- **Data**: Append-only SQLite, forever, multi-device from the start

## PCB Note

An empty V1 KiCad skeleton exists at `PCB/V1 pico sensorhub/` (KiCad 10, historical). The active design lives in `hardware/kicad/` and is generated by the scripts in `hardware/tools/`; JLCPCB order files are in `hardware/fab/`. Use `hardware/docs/schematic.md` as the source of truth for all electrical connections. v1 board facts that touch firmware: EC via an off-board Atlas EZO-EC (isolated carrier) on I2C0, J11 holes GP4/GP5; the on-board EC front-end is gone (GP13, GP14 unused), relay 2 on GP15 (firmware, server and dashboard all handle `"relay": 1|2`), light sensor VEML7700, spare GPIOs (GP4–7, GP18–22, GP26–28) on the J11 solder holes.
