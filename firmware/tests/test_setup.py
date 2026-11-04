"""
Desktop unit tests for the setup page (form parsing, station address, DNS answer)
and the dashboard calibration commands.
Run with: python3 firmware/tests/test_setup.py
No hardware required.
"""

import json
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# ── Stub MicroPython-only modules ─────────────────────────────────────────────

for name in ("network", "machine", "urequests"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["machine"].reset = lambda: None

from setup import portal
from automation import remote
import config_store


def base_cfg():
    return {
        "device_id": "", "wifi": {"ssid": "", "password": "", "timeout_s": 20},
        "server": {"url": "", "timeout_s": 10},
        "sensors": {"ph": {"enabled": False, "ads_channel": 0}, "soil": {"enabled": True, "adc_pin": 26},
                    "light": {"enabled": False}},
        "calibration": {"ph": {"v_at_ph4": 1.855, "v_at_ph7": 1.65}, "soil": {"dry_count": 1, "wet_count": 2}},
    }


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_parse_form():
    f = portal.parse_form("name=Green+house&ssid=Caf%C3%A9+WLAN&password=a%26b%3Dc&s=ph&s=light")
    assert f == {"name": ["Green house"], "ssid": ["Café WLAN"], "password": ["a&b=c"], "s": ["ph", "light"]}
    assert portal.unquote_plus("100%") == "100%", "a stray % stays"
    print("PASS  parse_form")


def test_station_url():
    assert portal.station_url("192.168.1.50") == "http://192.168.1.50:8080"
    assert portal.station_url(" 192.168.1.50:9000/ ") == "http://192.168.1.50:9000"
    assert portal.station_url("http://pi.local") == "http://pi.local:8080"
    assert portal.station_url("https://hub.example.ch:443") == "https://hub.example.ch:443"
    assert portal.station_url("") == ""
    print("PASS  station_url")


def test_apply_form():
    cfg = base_cfg()
    f = portal.parse_form("name=my+hub!&ssid=Home&password=pw&server=10.0.0.2&s=ph&s=light")
    assert portal.apply_form(cfg, f, "hub_ab12") is None
    assert portal.clean_name("Gewächshaus 1", "h") == "Gewchshaus_1"
    assert cfg["device_id"] == "my_hub" and cfg["wifi"]["ssid"] == "Home" and cfg["wifi"]["password"] == "pw"
    assert cfg["server"]["url"] == "http://10.0.0.2:8080"
    assert {k: v["enabled"] for k, v in cfg["sensors"].items()} == {"ph": True, "soil": False, "light": True}

    f = portal.parse_form("name=&ssid=Home&password=&server=10.0.0.2")
    assert portal.apply_form(cfg, f, "hub_ab12") is None
    assert cfg["wifi"]["password"] == "pw", "same WiFi, empty password: keep the saved one"
    assert cfg["device_id"] == "hub_ab12", "empty name: default name"

    assert portal.apply_form(cfg, portal.parse_form("ssid=&server=x"), "h") == "Choose or type your WiFi name."
    assert "station" in portal.apply_form(cfg, portal.parse_form("ssid=a&server="), "h")
    print("PASS  apply_form")


def test_form_page_escapes():
    cfg = base_cfg()
    cfg["device_id"] = "<b>"
    html = portal.form_page(cfg, ["Net \"1\""], error="x<y")
    assert "&lt;b&gt;" in html and "Net &quot;1&quot;" in html and "x&lt;y" in html
    assert "value='soil' checked" in html and "value='ph'>" in html
    print("PASS  form_page_escapes")


def test_dns_reply():
    q = (b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
         b"\x07example\x03com\x00\x00\x01\x00\x01")
    r = portal.dns_reply(q)
    assert r[:2] == b"\x12\x34" and r[2:4] == b"\x81\x80"
    assert r[6:8] == b"\x00\x01", "one answer"
    assert r[12:12 + len(q) - 12] == q[12:], "question echoed"
    assert r.endswith(bytes([192, 168, 4, 1]))
    assert portal.dns_reply(b"\x00" * 5) is None
    print("PASS  dns_reply")


def test_set_calibration_writes_file():
    d = tempfile.mkdtemp()
    old = config_store.PATH
    config_store.PATH = os.path.join(d, "config.json")
    try:
        stored = base_cfg()
        stored["wifi"]["ssid"] = "Home"
        config_store.save(stored)
        cfg = base_cfg()
        cfg["relay_schedule"] = [{"time": "08:00"}]           # server state, must not end up in the file
        r = remote.run({"action": "set_calibration", "params": {"ph": {"v_at_ph4": 1.83, "v_at_ph7": 1.66}}},
                       {}, cfg)
        assert r == {"ok": True}
        with open(config_store.PATH) as f:
            on_disk = json.load(f)
        assert on_disk["calibration"]["ph"] == {"v_at_ph4": 1.83, "v_at_ph7": 1.66}
        assert on_disk["wifi"]["ssid"] == "Home" and "relay_schedule" not in on_disk
        assert cfg["calibration"]["ph"]["v_at_ph7"] == 1.66, "running config updated too"

        bad = remote.run({"action": "set_calibration", "params": {"ph": {"v_at_ph4": "x"}}}, {}, cfg)
        assert bad["ok"] is False
        bad = remote.run({"action": "set_calibration", "params": {"wifi": {"ssid": "evil"}}}, {}, cfg)
        assert bad["ok"] is False
        with open(config_store.PATH) as f:
            assert json.load(f)["wifi"]["ssid"] == "Home"
    finally:
        config_store.PATH = old
    print("PASS  set_calibration_writes_file")


def test_ec_cal_validation():
    assert remote.run({"action": "ec_cal", "params": {"step": "boil"}}, {}, base_cfg())["ok"] is False
    assert "needs a value" in remote.run({"action": "ec_cal", "params": {"step": "low"}}, {}, base_cfg())["error"]
    print("PASS  ec_cal_validation")


# ── Runner ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [test_parse_form, test_station_url, test_apply_form, test_form_page_escapes, test_dns_reply,
             test_set_calibration_writes_file, test_ec_cal_validation]
    failures = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            print(f"FAIL  {t.__name__}: {e}")
            failures += 1
        except Exception as e:
            print(f"ERROR {t.__name__}: {type(e).__name__}: {e}")
            failures += 1
    if failures:
        sys.exit(1)
    print(f"\n{len(tests)}/{len(tests)} tests passed.")
