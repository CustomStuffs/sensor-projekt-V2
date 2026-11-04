# Firmware Agent

> **Scope: `firmware/` only. Do not read, modify, or suggest changes to files outside this directory.**

MicroPython firmware for Raspberry Pi Pico W. This subproject owns everything that runs on the device.

## Tooling (always use these, never raw mpremote commands ad-hoc)

| Script | When to use |
|--------|------------|
| `tools/setup.sh` | First time — installs mpremote, checks device |
| `tools/mount.sh` | **Daily dev loop** — mounts src/ on device, edit locally, Ctrl-D to reload |
| `tools/flash.sh` | Release build — copies all files to device |
| `tools/repl.sh` | Interactive REPL / inspect device state |
| `tools/monitor.sh` | Watch serial output (minicom, 115200 baud) |
| `tools/reset.sh` | Soft-reset device |

Full workflow documentation: `docs/WORKFLOW.md`

## MicroPython Version

**1.28+ required.** This project uses the **Pico W (RP2040)**. Use the `RPI_PICO_W` build — not the generic RP2040 build (no WiFi) and not the Pico 2 W build.

Download page: https://micropython.org/download/RPI_PICO_W/  
Latest stable: https://micropython.org/resources/firmware/RPI_PICO_W-20260406-v1.28.0.uf2

Flash: hold BOOTSEL, plug USB, release, drag `.uf2` onto the `RPI-RP2` drive.  
Confirm chip: the `INDEX.HTM` on the bootloader drive should redirect to `raspberrypi.com/device/RP2?version=...` (RP2040). If it says RP2350 you have a Pico 2 W and need the `RPI_PICO2_W` build instead.

## GPIO Pinout

Source: `hardware/docs/schematic.md` (v1 board).

| GPIO | Net | Connected to |
|------|-----|-------------|
| GP0 | UART0 TX | Debug header HDR1 pin 1 |
| GP1 | UART0 RX | Debug header HDR1 pin 2 |
| GP2 | I2C1 SDA | ADS1115 (0x48) + VEML7700 (0x10); 4.7 kΩ pull-up R10 |
| GP3 | I2C1 SCL | ADS1115 + VEML7700; 4.7 kΩ pull-up R11 |
| GP4 | I2C0 SDA | J11 hole 1: Atlas EZO-EC on its isolated carrier (0x64); add a 4.7 kΩ pull-up to 3.3 V |
| GP5 | I2C0 SCL | J11 hole 2: EZO-EC; add a 4.7 kΩ pull-up to 3.3 V |
| GP6, GP7 | free | J11 solder holes 3–4 |
| GP8 | 1-Wire | DS18B20, Wago W1 (J2); 4.7 kΩ pull-up R5 |
| GP9 | DHT_DATA | DHT22, Wago W2 (J3); 10 kΩ pull-up R6 |
| GP10 | RELAY1_DRV | K1 via Q1 (BC817) + 1 kΩ R8 |
| GP11 | PIR_OUT | PIR output + wake IRQ, Wago W3 (J4); 10 kΩ pull-up R9 |
| GP12 | PIR_EN_N | PIR power gate Q2 (BSS84): LOW = PIR on; R17 pulls it off at boot |
| GP13, GP14 | not connected | were the LMP91200 EC excitation outputs (part EOL, removed) |
| GP15 | RELAY2_DRV | K2 via Q3 (BC817) + 1 kΩ R18 |
| GP16 | W4_SIG | Wago W4 (J5), generic digital (e.g. float switch) |
| GP17 | W5_SIG | Wago W5 (J6), generic digital |
| GP18–GP22 | free | J11 solder holes 5–9 |
| GP26–GP28 | free, ADC0–2 | J11 solder holes 10–12 (0–3.3 V analog, e.g. capacitive soil sensor on GP26) |
| RUN | RUN | J11 hole 13 |

**Pico W LED**: `Pin("LED", Pin.OUT)` — NOT `Pin(25)`.

## Source Layout

```
src/
├── main.py              # boot, setup check, always-online loop or sleep loop
├── boot.py              # 5 s flash window; BOOTSEL held 2 s → setup.flag
├── config.json          # user config (WiFi, server URL, intervals, relay rules); factory state = empty WiFi
├── config_store.py      # load/save config.json (temp file + rename)
├── setup/portal.py      # setup page on the hub's own WiFi (AP + captive DNS + HTTP)
├── sensors/             # one file per sensor, all return float | None
├── drivers/             # low-level hardware (I2C, SPI register access)
├── communication/       # WiFi, HTTP, time sync
├── storage/             # ringbuffer persisted to flash
├── power/               # lightsleep + wake IRQ
└── automation/          # relay rules + schedule (rules.py), per-relay control (control.py),
                         # calibration commands (remote.py)
```

## Run modes (`config.json` → `power.always_on`)

- **`true` (default, mains power)** — `online_loop()`: WiFi stays connected. Every `interval_s` (from the station, default 1800 s): read sensors, `POST /api/time` + `POST /api/readings`, run the sensor rules. Every 60 s (`CONFIG_SYNC_S`): `POST /api/time` again, so a saved schedule arrives within a minute. In between: `GET /api/commands?wait=…` (long poll, ≤ 25 s, cut short by the next reading, sync or relay switch-off), run each command at once and ack it with its result. The schedule is checked every loop. A dashboard click reaches the relay in ~0.1–1 s.
- **`false` (power bank)** — `sleep_loop()`: the old cycle. Read, connect, ack last cycle's command, sync, upload, `GET /api/commands` once, disconnect, run relays, lightsleep `interval_s`. Commands wait for the next cycle.

Offline (WiFi or station down): readings go into the ring buffer and are sent with the next successful upload; the online loop retries every 10 s without spinning.

## First setup (`setup/portal.py`)

Starts when `wifi.ssid` is empty (factory state), when BOOTSEL is held 2 s during the 5 s boot window (LED blinks quickly; `boot.py` writes `setup.flag`), or when the settings saved last time fail (`setup.check` left by the portal; `portal.verify()` tests WiFi + `POST /api/time` once at the next boot and reopens the portal with the reason).
- AP `SensorHub-<last 4 MAC hex>`, password `sensorhub`, hub at 192.168.4.1. A tiny DNS server answers every name with 192.168.4.1 and every unknown HTTP path redirects to `/`, so phones open the page by themselves (captive portal).
- Page: hub name (`device_id`, ASCII letters/digits/`_`/`-`), WiFi (list from a scan, free text allowed), password (empty = keep the saved one for the same WiFi), station address (`192.168.1.50` → `http://192.168.1.50:8080`), sensor checkboxes (`sensors.*.enabled`).
- Save → `config.json` + `setup.check` → reset. LED blinks slowly while the portal runs. Re-entered setup (WiFi already saved) gives up after 15 min and restarts normally.
- Empty `device_id` → `hub_<last 4 MAC hex>`.

## Calibration commands (`automation/remote.py`)

`read_raw` (pH volts averaged over 8, soil ADC averaged over 16, EC via the EZO), `set_calibration` (whitelisted numeric keys per sensor, merged into the **file** and the running config — the running config also holds server state that must not be saved), `ec_cal` (EZO `Cal,…`, then `Cal,?`). The ADS1115 / EZO are created on first use, so calibration works before the sensor is enabled. Never raises: errors come back as `{ "ok": false, "error": … }`.

## API Contract (firmware side)

Always-online: `POST /api/time` (each reading + every minute), `POST /api/readings` (each reading), `GET /api/commands?wait=N` (loop), `POST /api/commands/{id}/ack` with `{ "result": … }` right after each command.
Sleep mode, per cycle: ack last cycle's command → `POST /api/time` → `POST /api/readings` → `GET /api/commands`.

Full shapes: see root `CLAUDE.md`.

## Relays (K1 = relay 1 on GP10, K2 = relay 2 on GP15)

- Both relays have the same safety timeout (`relay.max_on_duration_s`); `power.sleep()` wakes early for whichever relay's on-time ends first.
- Commands, schedule slots and `relay_rules` entries take an optional `"relay": 1 | 2`; without it they drive relay 1, so existing configs, schedules and commands are unchanged.
- Priority **per relay**: server command > schedule > sensor rules. A command for relay 1 does not stop relay 2's rules or schedule in the same cycle. Sleep mode: one server command per cycle (acked on the next upload); always-online: every command runs when it arrives.
- Schedule times are local: UTC + `utc_offset_s` from `POST /api/time`. Nothing fires before the first time sync. A slot fires once on the first check in the 29 minutes after its time (dedupe keyed by relay|time|days).
- `relay.max_on_duration_s` (factory 7200 = 2 h) caps every command, slot and rule.
- Example rule for relay 2 in `config.json`: `{ "sensor": "lux", "op": "<", "value": 100, "action": "relay_on", "duration_s": 600, "relay": 2 }`
- Server and dashboard send `relay` in commands and schedule slots (see root `CLAUDE.md` → API contract).
- Tests: `python3 firmware/tests/test_relays.py` (desktop, no hardware).

## Power Budget (sleep mode, `power.always_on: false`)

Always-online mode keeps WiFi on: ≈ 40–50 mA continuous, meant for a 5 V mains supply.


| State | Current | Duration per 30-min cycle |
|-------|---------|--------------------------|
| Lightsleep | 0.30 mA | ~1745 s |
| Sensing (all sensors) | 25 mA | ~25 s |
| PIR (powered while motion is enabled) | < 0.1 mA | continuous |
| WiFi active | 80 mA | ~15 s |
| EZO-EC + isolated carrier, asleep between readings | not yet measured | continuous — measure on the bench |
| **Average** | **~1.2 mA** | |

10,000 mAh power bank → ~6–11 months depending on WiFi conditions.

## Calibration

**pH** (2-point): use pH 4.0 and pH 7.0 buffer solutions. Record mV at each point. Update `ph_cal` in config.json.

**EC** (Atlas EZO-EC on J11, I2C0): the calibration and probe K are stored on the EZO itself. Switch it to I2C mode once, then calibrate from the REPL: `docs/SENSOR_CALIBRATION.md` → EC. `sensors.ec.temp_field` picks the reading used for temperature compensation (default `probe_temp_c`).

**Soil moisture**: `dry_count` = raw ADC count in dry air; `wet_count` = raw count in water. Update `calibration.soil` in config.json.

**Probe temperature** (NTC on J8, ADS1115 AIN1): set `sensors.probe_temp.enabled`; `calibration.probe_temp` holds the NTC's R25 (`ntc_r0`) and B value (`ntc_b`) from its datasheet.

## Rules

- No blocking delay longer than 2 s in the main loop, except the command long poll (it is the loop's wait, bounded by the next reading / sync / relay switch-off)
- Every sensor read must return `None` on error, never raise
- config.json is the only user-editable file — all tunables go here
- Desktop tests (no hardware): `python3 firmware/tests/test_calibration.py`, `test_relays.py`, `test_motion.py`, `test_setup.py`
