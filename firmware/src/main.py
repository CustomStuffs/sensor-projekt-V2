"""Boot and scheduler loop for the Pico W sensor hub.

Two modes, picked by config.json → power.always_on:
- true (default, mains power): WiFi stays on. Sensors are read every interval_s; in between
  the hub long-polls the station for commands, so a dashboard click switches a relay
  within about a second, and the schedule is checked every loop.
- false (power bank): read, upload, poll once, then lightsleep until the next cycle.
"""

import gc
import time
from machine import I2C, Pin

import config_store
from drivers.ads1115 import ADS1115
from drivers.ezo import EZO
from drivers.relay import Relay
import sensors.ph as ph_sensor
import sensors.ec as ec_sensor
import sensors.temperature as temp_sensor
import sensors.humidity as hum_sensor
import sensors.light as light_sensor
import sensors.motion as motion_sensor
import sensors.soil as soil_sensor
import sensors.probe_temp as probe_temp_sensor
import sensors.water_level as water_level_sensor
from communication import wifi, time_sync, protocol
from storage.ringbuffer import RingBuffer
from power import manager as power
from automation.control import handle_relays, run_command, run_schedule, run_rules
from setup import portal

# On-board relays (hardware/docs/schematic.md): K1 via Q1 on GP10, K2 via Q3 on GP15
RELAY_PINS = {1: 10, 2: 15}

LONG_POLL_S = 25          # longest single wait for a command (server caps at 30)
CONFIG_SYNC_S = 60        # always-online: fetch schedule + clock this often between readings
OFFLINE_RETRY_S = 10      # pause before the next WiFi / station attempt


def init_hardware(cfg):
    """Returns (hw, relays). hw = {"i2c", "ads", "ezo"}; entries are None if not needed."""
    s = cfg["sensors"]
    hw = {"i2c": None, "ads": None, "ezo": None}

    needs_ads = s.get("ph", {}).get("enabled") or s.get("probe_temp", {}).get("enabled")
    needs_i2c = needs_ads or s.get("light", {}).get("enabled")
    if needs_i2c:
        hw["i2c"] = I2C(1, sda=Pin(2), scl=Pin(3), freq=400_000)
        if needs_ads:
            hw["ads"] = ADS1115(hw["i2c"])

    if s.get("ec", {}).get("enabled"):
        # EZO-EC on the isolated carrier, own bus on the J11 holes (GP4 SDA, GP5 SCL)
        hw["ezo"] = EZO(I2C(0, sda=Pin(4), scl=Pin(5), freq=100_000), addr=s["ec"].get("i2c_addr", 0x64))

    if s.get("motion", {}).get("enabled"):
        motion_sensor.start(warmup_s=s["motion"].get("warmup_s", 60))

    max_on_s = cfg["relay"]["max_on_duration_s"]
    relays = {n: Relay(pin_num=pin, max_on_s=max_on_s) for n, pin in RELAY_PINS.items()}
    return hw, relays


def read_all_sensors(cfg, hw):
    s = cfg["sensors"]
    cal = cfg["calibration"]
    ads, ezo, i2c = hw["ads"], hw["ezo"], hw["i2c"]
    reading = {}

    if s["ph"]["enabled"]:
        reading["ph"] = ph_sensor.read(ads, cal["ph"], channel=s["ph"]["ads_channel"])

    if s["temperature"]["enabled"]:
        reading["temp_c"] = temp_sensor.read()

    if s["humidity"]["enabled"]:
        h, t = hum_sensor.read()
        reading["humidity_pct"] = h
        if reading.get("temp_c") is None:
            reading["temp_c"] = t   # fallback if DS18B20 absent

    if s["light"]["enabled"]:
        reading["lux"] = light_sensor.read(i2c)

    if s["soil"]["enabled"]:
        reading["soil_pct"] = soil_sensor.read(s["soil"], cal["soil"])

    if s["motion"]["enabled"]:
        reading["motion"] = motion_sensor.read()

    if s.get("probe_temp", {}).get("enabled"):
        reading["probe_temp_c"] = probe_temp_sensor.read(
            ads, cal["probe_temp"], channel=s["probe_temp"].get("ads_channel", 1))

    if s.get("water_level", {}).get("enabled"):
        reading["water_level"] = water_level_sensor.read(s["water_level"])

    if s["ec"]["enabled"]:   # after the temperature sensors: EZO compensates with the water temperature
        reading["ec_us"] = ec_sensor.read(ezo, temp_c=reading.get(s["ec"].get("temp_field", "probe_temp_c")))

    reading["ts"] = time.time()
    return reading


def apply_server_config(cfg, new_cfg):
    """Take interval, schedule and time-zone offset from the POST /api/time answer."""
    if not new_cfg:
        return
    if "interval_s" in new_cfg:
        cfg["poll_interval_s"] = int(new_cfg["interval_s"])
    if "relay_schedule" in new_cfg:
        cfg["relay_schedule"] = new_cfg["relay_schedule"]
    if "utc_offset_s" in new_cfg:
        cfg["utc_offset_s"] = int(new_cfg["utc_offset_s"])


def sync_and_upload(cfg, reading, buf, vbus_mv):
    """Time sync + upload of the buffer and this reading (WiFi already up). Buffers on failure."""
    srv = cfg["server"]
    new_cfg = time_sync.sync(srv["url"], cfg["device_id"], power.uptime_ms(), timeout_s=srv["timeout_s"])
    apply_server_config(cfg, new_cfg)
    if reading.get("ts", 0) < 1_700_000_000:        # read before the very first sync
        reading["ts"] = time.time()

    stored = protocol.upload_readings(
        srv["url"], cfg["device_id"], cfg["fw_version"], vbus_mv, buf.peek_all() + [reading], srv)
    if stored is not None:
        buf.clear()
    else:
        buf.push(reading)


# ── always online (mains power) ──────────────────────────────────────────────

def online_loop(cfg, hw, relays, buf, led):
    srv = cfg["server"]
    w = cfg["wifi"]
    reading = {}
    next_read = next_sync = time.ticks_ms()

    while True:
        try:
            online = wifi.connect(w["ssid"], w["password"], timeout_s=w["timeout_s"])

            if time.ticks_diff(time.ticks_ms(), next_read) >= 0:
                led.value(1)
                vbus_mv = protocol.vsys_mv()
                reading = read_all_sensors(cfg, hw)
                print("Reading:", reading)
                if online:
                    sync_and_upload(cfg, reading, buf, vbus_mv)
                else:
                    buf.push(reading)
                run_rules(relays, reading, cfg)
                next_read = time.ticks_add(time.ticks_ms(), cfg["poll_interval_s"] * 1000)
                next_sync = time.ticks_add(time.ticks_ms(), CONFIG_SYNC_S * 1000)
                led.value(0)
            elif online and time.ticks_diff(time.ticks_ms(), next_sync) >= 0:
                # a schedule saved on the dashboard arrives within a minute
                apply_server_config(cfg, time_sync.sync(srv["url"], cfg["device_id"], power.uptime_ms(),
                                                        timeout_s=srv["timeout_s"]))
                next_sync = time.ticks_add(time.ticks_ms(), CONFIG_SYNC_S * 1000)

            run_schedule(relays, reading, cfg, time.time())

            # Wait for commands until the next reading, settings sync or relay switch-off
            wait_ms = min(time.ticks_diff(next_read, time.ticks_ms()),
                          time.ticks_diff(next_sync, time.ticks_ms()))
            for r in relays.values():
                left = r.remaining_ms()
                if left is not None:
                    wait_ms = min(wait_ms, left)
            wait_s = max(1, min(LONG_POLL_S, (wait_ms + 999) // 1000))

            commands = None
            if online:
                commands = protocol.wait_for_commands(srv["url"], cfg["device_id"], srv, wait_s)
            if commands is None:                         # offline or station down: don't spin
                time.sleep(min(wait_s, OFFLINE_RETRY_S))
            for cmd in commands or ():
                result = run_command(cmd, relays, hw, cfg)
                print("Command", cmd.get("id"), cmd.get("action"), "->", result)
                protocol.ack_command(srv["url"], cmd["id"], srv, result)
        except Exception as e:
            import sys
            sys.print_exception(e)
            time.sleep(2)
        finally:
            for r in relays.values():
                r.tick()
            gc.collect()


# ── sleep between cycles (power bank) ────────────────────────────────────────

def sleep_loop(cfg, hw, relays, buf, led):
    srv = cfg["server"]
    w = cfg["wifi"]
    ack = None                                         # (command id, result) from the last cycle

    while True:
        try:
            led.value(1)
            reading = read_all_sensors(cfg, hw)
            print("Reading:", reading)

            commands = []
            vbus_mv = protocol.vsys_mv()               # measure before WiFi uses GPIO29
            if wifi.connect(w["ssid"], w["password"], timeout_s=w["timeout_s"]):
                if ack and ack[0] is not None:
                    protocol.ack_command(srv["url"], ack[0], srv, ack[1])
                sync_and_upload(cfg, reading, buf, vbus_mv)
                commands = protocol.poll_commands(srv["url"], cfg["device_id"], srv)
                wifi.disconnect()
            else:
                buf.push(reading)
            ack = handle_relays(commands, relays, reading, cfg, hw)
        except Exception as e:
            import sys
            sys.print_exception(e)
        finally:
            led.value(0)
            gc.collect()
            print("free mem:", gc.mem_free())

        power.sleep(cfg["poll_interval_s"], relays=relays.values())


def main():
    led = Pin("LED", Pin.OUT)
    try:
        cfg = config_store.load()
    except Exception as e:
        print("config.json load failed:", e)
        while True:
            for _ in range(5):
                led.value(1); time.sleep_ms(100)
                led.value(0); time.sleep_ms(100)
            time.sleep_ms(2000)

    if not cfg.get("device_id"):
        cfg["device_id"] = "hub_" + wifi.mac_suffix()
    if portal.requested(cfg):
        portal.run(cfg, led)
    problem = portal.verify(cfg)
    if problem:
        portal.run(cfg, led, error=problem)

    hw, relays = init_hardware(cfg)
    buf = RingBuffer(max_slots=cfg["storage"]["buffer_slots"])

    if cfg.get("power", {}).get("always_on", True):
        online_loop(cfg, hw, relays, buf, led)
    else:
        sleep_loop(cfg, hw, relays, buf, led)


main()
