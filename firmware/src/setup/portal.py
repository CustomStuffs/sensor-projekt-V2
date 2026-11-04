"""First-time setup: the hub opens its own WiFi and serves a setup page.

Starts when config.json has no WiFi name yet (factory state), when BOOTSEL is held for
2 s while the green light blinks after power-on (boot.py writes setup.flag), or when the
settings saved here don't work on the next start (then the page shows why).

The phone or laptop joins "SensorHub-xxxx" (password AP_PASSWORD). Every DNS name
answers with the hub's address, so phones open the page by themselves (captive portal);
otherwise it is at http://192.168.4.1. Saving writes config.json, leaves setup.check
behind and restarts; main.py then tests WiFi + station once (verify()).
"""

import gc
import os
import select
import socket
import time

import machine
import network

import config_store
from communication import wifi, time_sync

AP_PASSWORD = "sensorhub"
AP_IP = "192.168.4.1"
TIMEOUT_S = 15 * 60       # re-entered setup (WiFi already saved) gives up and restarts
FLAG = "setup.flag"       # boot.py: BOOTSEL held
CHECK = "setup.check"     # saved here, not tested yet

SENSORS = (
    ("temperature", "Temperature probe DS18B20 (W1)"),
    ("humidity", "Air temperature + humidity DHT22 (W2)"),
    ("motion", "Motion sensor PIR (W3)"),
    ("water_level", "Float switch (W4)"),
    ("probe_temp", "Water temperature NTC (J8)"),
    ("soil", "Soil moisture (J11)"),
    ("ph", "pH electrode (BNC)"),
    ("ec", "EC module (J11)"),
    ("light", "Light (built in)"),
)


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def requested(cfg):
    """True if setup should start now (consumes the BOOTSEL flag)."""
    if _exists(FLAG):
        _remove(FLAG)
        return True
    return not cfg.get("wifi", {}).get("ssid")


def verify(cfg):
    """
    After a save: test WiFi and the station once. Returns None if fine (or nothing to
    check), else the message for the setup page.
    """
    if not _exists(CHECK):
        return None
    w = cfg["wifi"]
    if not wifi.connect(w["ssid"], w["password"], timeout_s=w.get("timeout_s", 20)):
        return "Couldn't connect to the WiFi \u201c%s\u201d. Check the name and the password." % w["ssid"]
    url = cfg["server"]["url"]
    if time_sync.sync(url, cfg["device_id"], 0, timeout_s=cfg["server"]["timeout_s"]) is None:
        return "Connected to the WiFi, but the station at %s didn't answer. Check the address." % url
    _remove(CHECK)
    return None


# ── form helpers ─────────────────────────────────────────────────────────────

def unquote_plus(s):
    s = s.replace("+", " ")
    out = bytearray()
    i = 0
    while i < len(s):
        c = s[i]
        if c == "%" and i + 2 < len(s):
            try:
                out.append(int(s[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                pass
        out.extend(c.encode())
        i += 1
    return out.decode()


def parse_form(body):
    """application/x-www-form-urlencoded → {name: [values]}."""
    fields = {}
    for part in body.split("&"):
        if not part:
            continue
        k, _, v = part.partition("=")
        fields.setdefault(unquote_plus(k), []).append(unquote_plus(v))
    return fields


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


_NAME_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"


def clean_name(name, fallback):
    """Hub name for URLs and the dashboard: ASCII letters, digits, _ and - (ä → a etc. dropped)."""
    keep = "".join(c for c in name.strip().replace(" ", "_") if c in _NAME_CHARS)
    return keep[:32] or fallback


def station_url(text):
    """'192.168.1.50' → 'http://192.168.1.50:8080'; full URLs stay as they are."""
    url = text.strip().rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    host = url.split("://", 1)[1]
    if ":" not in host.split("/", 1)[0]:
        scheme, rest = url.split("://", 1)
        hostpart, _, path = rest.partition("/")
        url = "%s://%s:8080%s" % (scheme, hostpart, "/" + path if path else "")
    return url


def apply_form(cfg, f, fallback_name):
    """Merge the submitted form into cfg. Returns an error message or None."""
    ssid = (f.get("ssid") or [""])[0].strip()
    if not ssid:
        return "Choose or type your WiFi name."
    url = station_url((f.get("server") or [""])[0])
    if not url:
        return "Enter the address of your Sensor Hub station."
    password = (f.get("password") or [""])[0]
    if not password and ssid == cfg["wifi"].get("ssid"):
        password = cfg["wifi"].get("password", "")      # unchanged WiFi: keep the saved password
    cfg["device_id"] = clean_name((f.get("name") or [""])[0], fallback_name)
    cfg["wifi"]["ssid"] = ssid
    cfg["wifi"]["password"] = password
    cfg["server"]["url"] = url
    chosen = f.get("s") or []
    for key in cfg["sensors"]:
        cfg["sensors"][key]["enabled"] = key in chosen
    return None


# ── pages ────────────────────────────────────────────────────────────────────

_CSS = ("body{font-family:system-ui,sans-serif;margin:0;background:#f2f4f6;color:#1d2433}"
        "main{max-width:30rem;margin:auto;padding:1.2rem}h1{font-size:1.5rem;margin:.4rem 0 1rem}"
        "form,.box{background:#fff;border-radius:12px;padding:1rem 1.1rem;box-shadow:0 1px 4px #0001}"
        "label{display:block;font-weight:600;margin:.9rem 0 .3rem}"
        "input[type=text],input[type=password]{width:100%;box-sizing:border-box;padding:.7rem;"
        "font-size:1rem;border:1px solid #c9ccd1;border-radius:8px}"
        ".chk{font-weight:400;margin:.45rem 0;display:flex;gap:.6rem;align-items:center}"
        ".chk input{width:1.2rem;height:1.2rem}small{color:#5b6475}"
        "button{margin-top:1.3rem;width:100%;padding:.85rem;font-size:1.05rem;font-weight:700;"
        "border:0;border-radius:8px;background:#0f7c8c;color:#fff}"
        ".err{background:#fdecea;color:#8a1c12;border-radius:8px;padding:.7rem .9rem;margin-bottom:1rem}"
        "a{color:#0f7c8c}")


def _page(title, body):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>%s</title><style>%s</style></head><body><main><h1>%s</h1>%s</main></body></html>"
            % (esc(title), _CSS, esc(title), body))


def form_page(cfg, networks, error=None):
    s = cfg["sensors"]
    opts = "".join("<option value='%s'>" % esc(n) for n in networks)
    checks = "".join(
        "<label class='chk'><input type='checkbox' name='s' value='%s'%s>%s</label>"
        % (k, " checked" if s.get(k, {}).get("enabled") else "", esc(label))
        for k, label in SENSORS if k in s)
    saved = cfg["wifi"].get("ssid")
    body = ("<div class='err'>%s</div>" % esc(error) if error else "") + (
        "<form method='post' action='/save'>"
        "<label>Name of this hub</label><input type='text' name='name' value='%s' autocapitalize='off'>"
        "<small>Shown on the dashboard, e.g. greenhouse</small>"
        "<label>WiFi name</label><input type='text' name='ssid' list='nets' value='%s' "
        "autocapitalize='off' autocorrect='off'><datalist id='nets'>%s</datalist>"
        "<small>Tap to pick a network found nearby (2.4 GHz). <a href='/scan'>Search again</a></small>"
        "<label>WiFi password</label><input type='password' name='password' %s>"
        "<label>Station address</label><input type='text' name='server' value='%s' "
        "autocapitalize='off' inputmode='url'><small>The address of your Sensor Hub station, "
        "e.g. 192.168.1.50</small>"
        "<label>Connected sensors</label>%s"
        "<button type='submit'>Save and connect</button></form>"
        % (esc(cfg.get("device_id", "")), esc(saved or ""), opts,
           "placeholder='unchanged'" if saved else "",
           esc(cfg["server"].get("url", "").replace("http://", "")), checks))
    return _page("Sensor Hub setup", body)


def done_page(cfg):
    return _page("Saved", (
        "<div class='box'><p>The hub restarts now and connects to <b>%s</b>.</p>"
        "<p>In about 30 seconds it appears on the dashboard as <b>%s</b>.</p>"
        "<p>If something doesn't work, the <b>SensorHub</b> WiFi comes back with a note "
        "on what to fix.</p></div>") % (esc(cfg["wifi"]["ssid"]), esc(cfg["device_id"])))


# ── servers ──────────────────────────────────────────────────────────────────

def dns_reply(q):
    """Answer the first question of a DNS query with AP_IP (A record, TTL 60 s)."""
    if len(q) < 17:
        return None
    i = 12
    while i < len(q) and q[i] != 0:
        i += q[i] + 1
    qend = i + 5                                         # 0 byte + QTYPE + QCLASS
    if qend > len(q):
        return None
    hdr = q[0:2] + b"\x81\x80" + q[4:6] + q[4:6] + b"\x00\x00\x00\x00"
    ans = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + bytes(int(x) for x in AP_IP.split("."))
    return hdr + q[12:qend] + ans


def _read_request(conn):
    data = b""
    while b"\r\n\r\n" not in data and len(data) < 4096:
        chunk = conn.recv(512)
        if not chunk:
            break
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    method, path = (lines[0].split(" ") + ["", ""])[:2]
    length = 0
    for line in lines[1:]:
        if line.lower().startswith("content-length:"):
            length = int(line.split(":", 1)[1])
    while len(body) < length:
        chunk = conn.recv(512)
        if not chunk:
            break
        body += chunk
    return method, path, body.decode()


def _send(conn, status, html=None, location=None):
    hdr = "HTTP/1.1 %s\r\nConnection: close\r\nCache-Control: no-store\r\n" % status
    if location:
        hdr += "Location: %s\r\n" % location
    data = html.encode() if html else b""
    hdr += "Content-Type: text/html; charset=utf-8\r\nContent-Length: %d\r\n\r\n" % len(data)
    conn.sendall(hdr.encode())
    if data:
        conn.sendall(data)


def _scan(sta):
    try:
        found = sta.scan()
    except Exception:
        return []
    names = []
    for net in sorted(found, key=lambda n: -n[3]):          # strongest first
        name = net[0].decode("utf-8", "ignore")
        if name and name not in names:
            names.append(name)
    return names


def _start_ap():
    ap = network.WLAN(network.AP_IF)
    name = "SensorHub-" + wifi.mac_suffix()
    try:
        ap.config(ssid=name, key=AP_PASSWORD)
    except Exception:
        ap.config(ssid=name, password=AP_PASSWORD)
    ap.active(True)
    return ap


def run(cfg, led, error=None):
    """Serve the setup page until the user saves (then restart). Never returns."""
    print("Setup mode:", error or "")
    fallback = "hub_" + wifi.mac_suffix()
    if not cfg.get("device_id"):
        cfg["device_id"] = fallback
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    networks = _scan(sta)
    _start_ap()

    dns = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dns.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    dns.bind(("0.0.0.0", 53))
    web = socket.socket()
    web.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    web.bind(("0.0.0.0", 80))
    web.listen(2)
    poller = select.poll()
    poller.register(dns, select.POLLIN)
    poller.register(web, select.POLLIN)

    deadline = time.time() + TIMEOUT_S if cfg["wifi"].get("ssid") and not error else None
    while True:
        led.toggle()                                        # slow blink = setup mode
        for sock, _ in poller.poll(500):
            if sock is dns:
                try:
                    q, addr = dns.recvfrom(512)
                    r = dns_reply(q)
                    if r:
                        dns.sendto(r, addr)
                except Exception:
                    pass
                continue
            conn = None
            try:
                conn, _ = web.accept()
                conn.settimeout(5)
                method, path, body = _read_request(conn)
                if method == "POST" and path.startswith("/save"):
                    msg = apply_form(cfg, parse_form(body), fallback)
                    if msg:
                        _send(conn, "200 OK", form_page(cfg, networks, msg))
                    else:
                        config_store.save(cfg)
                        open(CHECK, "w").close()
                        _send(conn, "200 OK", done_page(cfg))
                        conn.close()
                        time.sleep(2)
                        machine.reset()
                elif path.startswith("/scan"):
                    networks = _scan(sta) or networks
                    _send(conn, "302 Found", location="http://%s/" % AP_IP)
                elif path == "/" or path.startswith("/?"):
                    _send(conn, "200 OK", form_page(cfg, networks, error))
                else:                                       # captive-portal probes and anything else
                    _send(conn, "302 Found", location="http://%s/" % AP_IP)
            except Exception as e:
                print("setup page error:", e)
            finally:
                if conn:
                    conn.close()
                gc.collect()
        if deadline and time.time() > deadline:
            machine.reset()
