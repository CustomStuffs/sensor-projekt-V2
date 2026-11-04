"""Calibration commands from the dashboard wizard: read_raw, set_calibration, ec_cal.

Each returns the result dict the hub sends back with the ack, {"ok": True, ...} or
{"ok": False, "error": "..."}; nothing here raises. hw is the dict from main.init_hardware;
the ADS1115 and EZO-EC are created on first use, so calibration works before the sensor
is switched on in config.json.
"""

import time
import config_store

# Calibration values the wizard may set, per sensor (all numbers)
_CAL_KEYS = {
    "ph": ("v_at_ph4", "v_at_ph7"),
    "soil": ("dry_count", "wet_count"),
    "probe_temp": ("ntc_r0", "ntc_b"),
}
_EC_STEPS = ("dry", "low", "high", "one", "clear")


def run(cmd, hw, cfg):
    action = cmd.get("action")
    p = cmd.get("params") or {}
    try:
        if action == "read_raw":
            return _read_raw(p.get("sensor"), hw if hw is not None else {}, cfg)
        if action == "set_calibration":
            return _set_calibration(p, cfg)
        if action == "ec_cal":
            return _ec_cal(p, hw if hw is not None else {}, cfg)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "unknown action %s" % action}


def _ads(hw):
    if hw.get("ads") is None:
        from machine import I2C, Pin
        from drivers.ads1115 import ADS1115
        hw["ads"] = ADS1115(I2C(1, sda=Pin(2), scl=Pin(3), freq=400_000))
    return hw["ads"]


def _ezo(hw, cfg_ec):
    if hw.get("ezo") is None:
        from machine import I2C, Pin
        from drivers.ezo import EZO
        hw["ezo"] = EZO(I2C(0, sda=Pin(4), scl=Pin(5), freq=100_000), addr=cfg_ec.get("i2c_addr", 0x64))
    return hw["ezo"]


def _read_raw(sensor, hw, cfg):
    s = cfg["sensors"]
    if sensor == "soil":
        from machine import ADC
        adc = ADC(s["soil"].get("adc_pin", 26))
        raw = sum(adc.read_u16() for _ in range(16)) // 16
        return {"ok": True, "raw": raw}
    if sensor == "ph":
        ads = _ads(hw)
        ch = s["ph"].get("ads_channel", 0)
        v = 0.0
        for _ in range(8):
            v += ads.read_voltage(ch)
        return {"ok": True, "v": round(v / 8, 4)}
    if sensor == "ec":
        import sensors.ec as ec_sensor
        ec = ec_sensor.read(_ezo(hw, s["ec"]))
        if ec is None:
            return {"ok": False, "error": "no answer from the EC module"}
        return {"ok": True, "ec_us": ec}
    return {"ok": False, "error": "unknown sensor %s" % sensor}


def _set_calibration(p, cfg):
    """p = {"ph": {"v_at_ph4": 1.83, "v_at_ph7": 1.65}} (one or more sensors)."""
    changes = {}
    for sensor, values in p.items():
        keys = _CAL_KEYS.get(sensor)
        if keys is None or not isinstance(values, dict):
            return {"ok": False, "error": "unknown calibration %s" % sensor}
        for k, v in values.items():
            if k not in keys or not isinstance(v, (int, float)):
                return {"ok": False, "error": "bad value %s.%s" % (sensor, k)}
        changes[sensor] = values
    if not changes:
        return {"ok": False, "error": "nothing to save"}
    stored = config_store.load()          # the file, not cfg: cfg also holds server state
    for sensor, values in changes.items():
        stored["calibration"].setdefault(sensor, {}).update(values)
        cfg["calibration"].setdefault(sensor, {}).update(values)
    config_store.save(stored)
    return {"ok": True}


def _ec_cal(p, hw, cfg):
    """p = {"step": "dry" | "low" | "high" | "one" | "clear", "value": µS/cm for low/high/one}."""
    step = p.get("step")
    if step not in _EC_STEPS:
        return {"ok": False, "error": "unknown EC step %s" % step}
    if step in ("dry", "clear"):
        cmd = "Cal," + step
    else:
        value = p.get("value")
        if not isinstance(value, (int, float)) or value <= 0:
            return {"ok": False, "error": "EC step %s needs a value" % step}
        cmd = "Cal,%d" % value if step == "one" else "Cal,%s,%d" % (step, value)
    ezo = _ezo(hw, cfg["sensors"]["ec"])
    ezo.send("i")                          # wake from Sleep
    time.sleep_ms(300)
    ezo.command(cmd, 600)
    state = ezo.command("Cal,?", 300)      # "?CAL,n": number of calibrated points
    ezo.send("Sleep")
    return {"ok": True, "cal": state}
