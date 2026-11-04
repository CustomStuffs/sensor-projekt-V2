#!/usr/bin/env python3
"""Build the Sensor Hub V2 user manual: user_manual.html (+ user_manual.pdf via headless Chrome).

All graphics are inline SVG drawn from the real board coordinates
(hardware/kicad/sensor_hub.kicad_pcb, origin shifted to the board corner).
Screenshots in img/ come from the dashboard with demo data.

Run from anywhere:  python3 manual/build_manual.py   (add --no-pdf to skip the PDF)
"""

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- colours
INK, MUTED, ACCENT = "#1d2433", "#5b6475", "#0f7c8c"
PCB, PCB_DARK, SILK = "#1f6b45", "#17553a", "#f4f4ef"
WAGO, WAGO_EDGE, ORANGE = "#d5d8dd", "#9aa0a8", "#f08a24"
RED, BLACK, YELLOW, BLUE, WHITE, GREEN = "#d93a2b", "#2b2b2b", "#e8b90f", "#2f6fd6", "#f2f2f2", "#2e9b4f"


def badge(x, y, n, r=11):
    return (f'<g class="badge"><circle cx="{x}" cy="{y}" r="{r}" fill="{ACCENT}" stroke="#fff" stroke-width="2"/>'
            f'<text x="{x}" y="{y + 4.5}" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">{n}</text></g>')


# ---------------------------------------------------------------- board overview
S = 4.4            # px per mm
OX, OY = 20, 20    # board corner in the svg


def P(x, y):
    return OX + x * S, OY + y * S


def rect_mm(x, y, w, h, fill, stroke="none", rx=0.6, sw=1, extra=""):
    X, Y = P(x, y)
    return (f'<rect x="{X:.1f}" y="{Y:.1f}" width="{w * S:.1f}" height="{h * S:.1f}" rx="{rx * S:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')


def text_mm(x, y, t, size=9, fill=SILK, anchor="middle", weight=600, rot=None):
    X, Y = P(x, y)
    tr = f' transform="rotate({rot} {X:.1f} {Y:.1f})"' if rot else ""
    return (f'<text x="{X:.1f}" y="{Y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}"{tr}>{t}</text>')


def wago_bottom(x0, pins, label):
    """2601 terminal on the bottom edge, wire entries facing down. pins = pad x positions (mm)."""
    w = pins[-1] - pins[0] + 6.0
    out = [rect_mm(x0, 84.6, w, 15.0, WAGO, WAGO_EDGE, 0.5)]
    for i, px in enumerate(pins):
        out.append(rect_mm(px - 1.2, 86.2, 2.4, 3.4, ORANGE, rx=0.4))          # push button
        cx, cy = P(px, 96.6)
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.15 * S:.1f}" fill="#4a4f57"/>')  # wire entry
        out.append(text_mm(px, 93.2, str(i + 1), 8, INK, weight=700))
    out.append(text_mm(x0 + w / 2, 82.6, label, 8.5))
    return "".join(out)


def board_svg(with_badges=True):
    W, H = 100 * S + 2 * OX, 100 * S + 2 * OY
    o = [f'<svg viewBox="0 0 {W:.0f} {H:.0f}" class="board" xmlns="http://www.w3.org/2000/svg">']
    o.append(rect_mm(0, 0, 100, 100, PCB, PCB_DARK, 2.2, 2))
    for hx, hy in ((3.5, 3.5), (96.5, 3.5), (3.5, 96.5), (96.5, 96.5)):
        cx, cy = P(hx, hy)
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{3.0 * S:.1f}" fill="#c9a94a"/>'
                 f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.6 * S:.1f}" fill="#fff"/>')
    # relay area
    o.append(rect_mm(63.5, 0.8, 35.7, 66.5, "none", SILK, 1.0, 1.2, 'stroke-dasharray="6 4" opacity="0.55"'))
    # Pico W
    o.append(rect_mm(29.4, 2.2, 21.0, 51.0, "#2c8a4d", "#145c30", 1.0, 1.5))
    o.append(rect_mm(36.0, 0.0, 8.0, 5.6, "#b9bec6", "#7c838c", 0.6))           # micro-USB
    o.append(rect_mm(33.5, 15.0, 13.0, 13.0, "#c8ccd2", "#8a9099", 0.8))         # RF shield
    o.append(rect_mm(34.0, 33.0, 7.0, 7.0, "#2b2b2b", rx=0.4))                   # RP2040
    o.append(rect_mm(31.8, 6.2, 1.6, 1.0, "#7dff9a", rx=0.3))                     # LED
    for k in range(20):
        for px in (31.0, 48.78):
            cx, cy = P(px, 4.0 + k * 2.54)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.2" fill="#d6b65a"/>')
    o.append(text_mm(40, 46.5, "Raspberry Pi", 9, "#fff"))
    o.append(text_mm(40, 50.0, "Pico W", 9, "#fff"))
    # J9 5 V input, wire entries to the top edge
    o.append(rect_mm(8.5, 0.6, 9.6, 15.0, WAGO, WAGO_EDGE, 0.5))
    for i, px in enumerate((15.1, 11.6)):          # pad 1 (+5 V) right, pad 2 (GND) left
        cx, cy = P(px, 3.6)
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.15 * S:.1f}" fill="#4a4f57"/>')
        o.append(rect_mm(px - 1.2, 10.6, 2.4, 3.4, ORANGE, rx=0.4))
    o.append(text_mm(15.1, 8.4, "+", 11, RED, weight=800))
    o.append(text_mm(11.6, 8.4, "−", 11, INK, weight=800))
    o.append(text_mm(13.3, 19.2, "5V IN", 8.5))
    # analog parts
    for x, y, w, h in ((49 - 40 + 0.9, 61 - 40, 4.2, 3.6), (48.9 - 40, 72.2 - 40, 6.2, 3.6), (62.4 - 40, 87.1 - 40, 4.2, 3.6)):
        o.append(rect_mm(x, y, w, h, "#2b2b2b", rx=0.3))
    # BNC (pH)
    cx, cy = P(7.6, 52.0)
    o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{5.2 * S:.1f}" fill="#c7cbd1" stroke="#7c838c" stroke-width="1.5"/>'
             f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{3.3 * S:.1f}" fill="#9097a0"/>'
             f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{0.9 * S:.1f}" fill="#d6b65a"/>')
    o.append(text_mm(7.6, 61.5, "pH", 9))
    # relays
    for y in (1.3, 35.5):
        o.append(rect_mm(67.1, y, 13.2, 29.5, "#30343b", "#15171a", 0.8, 1.5))
        o.append(text_mm(73.7, y + 15.5, "RELAY", 7.5, "#cfd3da", rot=-90))
    o.append(text_mm(73.7, 0.0 + 33.6, "K1", 7, SILK))
    o.append(text_mm(73.7, 67.0, "K2", 7, SILK))
    # W6 / W7 relay outputs, wire entries to the right edge
    for top, names, lab in ((15.0, ("NC", "COM", "NO"), "W6 RELAY 1"), (33.4, ("NO", "COM", "NC"), "W7 RELAY 2")):
        o.append(rect_mm(85.0, top, 14.6, 17.8, WAGO, WAGO_EDGE, 0.5))
        for k, nm in enumerate(names):
            py = top + 4.0 + k * 5.0
            o.append(rect_mm(86.0, py - 1.4, 4.0, 2.8, ORANGE, rx=0.4))
            cx, cy = P(96.4, py)
            o.append(f'<rect x="{cx - 1.6 * S:.1f}" y="{cy - 1.4 * S:.1f}" width="{3.2 * S:.1f}" height="{2.8 * S:.1f}" rx="2" fill="#4a4f57"/>')
            o.append(text_mm(82.6, py + 0.8, nm, 7.5, SILK, "end"))
        o.append(text_mm(92.3, top - 1.0 if top < 20 else top + 20.6, lab, 7.5))
    o.append(text_mm(81.5, 77.0, "Sensor Hub V2.0", 8, SILK, weight=500))
    # J11 expansion holes
    for k in range(8):
        for y in (59.3, 61.9):
            cx, cy = P(31.3 + k * 2.54, y)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#d6b65a"/><circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.8" fill="{PCB_DARK}"/>')
    o.append(text_mm(40.2, 56.8, "J11", 8))
    # light sensor + light-pipe holder holes
    o.append(rect_mm(43.6, 73.6, 2.8, 1.6, "#e9e3c6", rx=0.3))
    for hx, hy in ((45.0, 66.45), (38.94, 76.95), (51.06, 76.95)):
        cx, cy = P(hx, hy)
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.5 * S:.1f}" fill="#c9a94a"/><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * S:.1f}" fill="#fff"/>')
    cx, cy = P(45.0, 74.35)
    o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{7 * S:.1f}" fill="none" stroke="{SILK}" stroke-width="1" stroke-dasharray="3 3" opacity="0.7"/>')
    # bottom terminals
    o.append(wago_bottom(7.0, (10.0, 13.5, 17.0, 20.5), "J8 NTC"))
    for x0, pins, lab in ((23.8, (26.8, 30.3, 33.8), "W1"), (37.5, (40.5, 44.0, 47.5), "W2"),
                          (51.2, (54.2, 57.7, 61.2), "W3"), (64.9, (67.9, 71.4, 74.9), "W4"),
                          (78.6, (81.6, 85.1, 88.6), "W5")):
        o.append(wago_bottom(x0, pins, lab))
    if with_badges:
        for (x, y), n in (((40, 26), 1), ((47.5, -0.6), 2), ((20.5, 4.5), 3), ((15.5, 52), 4),
                          ((61.5, 18), 5), ((61.5, 44.5), 6), ((57.5, 78.5), 7), ((15.3, 78.5), 8),
                          ((54.5, 60.5), 9), ((45, 84 - 14.5), 10)):
            o.append(badge(*P(x, y), n))
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- wiring cards
def terminal_card(title, pins, wires, sensor, sensor_label, width=250, pitch=52, height=250):
    """pins: [(number, signal)], wires: [(pin index or None, colour)], sensor: svg drawn at (cx, 166)."""
    n = len(pins)
    tw = (n - 1) * pitch + 50
    tx = (width - tw) / 2
    o = [f'<svg viewBox="0 0 {width} {height}" class="card-svg" xmlns="http://www.w3.org/2000/svg">']
    o.append(f'<rect x="{tx - 14}" y="0" width="{tw + 28}" height="20" fill="{PCB}" rx="3"/>'
             f'<text x="{width / 2}" y="14.5" text-anchor="middle" font-size="12" fill="{SILK}" font-weight="700">{title}</text>')
    o.append(f'<rect x="{tx}" y="20" width="{tw}" height="76" rx="4" fill="{WAGO}" stroke="{WAGO_EDGE}" stroke-width="1.5"/>')
    xs = [tx + 25 + i * pitch for i in range(n)]
    for (num, sig), x in zip(pins, xs):
        o.append(f'<rect x="{x - 10}" y="26" width="20" height="15" rx="3" fill="{ORANGE}"/>'
                 f'<text x="{x}" y="58" text-anchor="middle" font-size="15" font-weight="800" fill="{INK}">{num}</text>'
                 f'<text x="{x}" y="72" text-anchor="middle" font-size="10" fill="{INK}" font-weight="600">{sig}</text>'
                 f'<circle cx="{x}" cy="86" r="6.5" fill="#4a4f57"/>')
    targets = [width / 2 + (i - (len(wires) - 1) / 2) * 13 for i in range(len(wires))]
    for (pi, col), tgt in zip(wires, targets):
        if pi is None:
            continue
        x = xs[pi]
        d = f"M{x} 86 L{x} 108 C{x} 140 {tgt} 132 {tgt} 166"
        o.append(f'<path d="{d}" fill="none" stroke="#222" stroke-width="6.5" stroke-linecap="round"/>'
                 f'<path d="{d}" fill="none" stroke="{col}" stroke-width="4.5" stroke-linecap="round"/>')
    o.append(f'<g transform="translate({width / 2} 166)">{sensor}</g>')
    o.append(f'<text x="{width / 2}" y="{height - 4}" text-anchor="middle" font-size="12" font-weight="700" fill="{INK}">{sensor_label}</text>')
    o.append("</svg>")
    return "".join(o)


SENSOR_DS18B20 = ('<rect x="-26" y="0" width="52" height="10" rx="3" fill="#333"/>'
                  '<rect x="-9" y="10" width="18" height="52" rx="8" fill="#c3c8cf" stroke="#8a9099"/>')
SENSOR_DHT22 = ('<rect x="-26" y="0" width="52" height="62" rx="4" fill="#f4f4f4" stroke="#9aa0a8"/>'
                + "".join(f'<rect x="{-18 + c * 9}" y="{8 + r * 9}" width="6" height="6" rx="1" fill="#c9ccd1"/>'
                          for r in range(5) for c in range(5)))
SENSOR_PIR = ('<rect x="-30" y="0" width="60" height="14" rx="3" fill="#1f6b45"/>'
              '<path d="M-24 14 A24 26 0 0 0 24 14 Z" fill="#f7f7f2" stroke="#b9bdc4"/>'
              '<path d="M-16 22 L16 22 M-12 30 L12 30" stroke="#dde0e4" stroke-width="2"/>')
SENSOR_FLOAT = ('<rect x="-30" y="0" width="60" height="9" rx="2" fill="#555"/>'
                '<rect x="-3" y="9" width="6" height="50" fill="#9aa0a8"/>'
                '<rect x="-14" y="26" width="28" height="18" rx="9" fill="#fff" stroke="#888"/>'
                '<path d="M-40 52 q10 -6 20 0 t20 0 t20 0 t20 0" fill="none" stroke="#5aa9e6" stroke-width="3"/>')
SENSOR_NTC = ('<rect x="-26" y="0" width="52" height="10" rx="3" fill="#333"/>'
              '<rect x="-6" y="10" width="12" height="50" rx="6" fill="#e5e7ea" stroke="#8a9099"/>'
              '<circle cx="0" cy="54" r="4" fill="#3b3b3b"/>')
SENSOR_SOIL = ('<path d="M-22 0 H22 V34 L8 62 H-8 L-22 34 Z" fill="#1d1d1d"/>'
               '<rect x="-14" y="4" width="28" height="12" rx="2" fill="#333"/>'
               '<path d="M-14 36 H14" stroke="#d6b65a" stroke-width="2"/>')


def j11_svg():
    """Zoomed J11 hole map with soil sensor and EC module wiring."""
    sc, x0, y0 = 26, 70, 50
    o = ['<svg viewBox="0 0 400 300" class="card-svg mid" xmlns="http://www.w3.org/2000/svg">',
         f'<rect x="40" y="18" width="320" height="118" rx="8" fill="{PCB}"/>',
         f'<text x="200" y="34" text-anchor="middle" font-size="11" font-weight="700" fill="{SILK}">J11 expansion holes (seen from the top)</text>']
    names = {1: "GP4\nEC SDA", 2: "GP5\nEC SCL", 10: "GP26\nSOIL", 14: "3.3V", 15: "GND", 16: "GND"}
    hole = {}
    for k in range(8):
        for row, num in ((0, 2 * k + 2), (1, 2 * k + 1)):
            x, y = x0 + 12 + k * (sc + 11), y0 + 22 + row * 44
            hole[num] = (x, y)
            hi = num in names
            o.append(f'<circle cx="{x}" cy="{y}" r="9" fill="#d6b65a"/><circle cx="{x}" cy="{y}" r="4" fill="{PCB_DARK}"/>'
                     f'<text x="{x}" y="{y - 12 if row == 0 else y + 21}" text-anchor="middle" font-size="9.5" '
                     f'font-weight="{800 if hi else 500}" fill="{"#fff" if hi else "#a9d3bb"}">{num}</text>')
    wires = [(10, YELLOW, 160), (14, RED, 175), (15, BLACK, 190),
             (1, GREEN, 260), (2, BLUE, 275), (14, RED, 290), (15, BLACK, 305)]
    for num, col, tx in wires:
        x, y = hole[num]
        o.append(f'<path d="M{x} {y} C{x} {y + 60} {tx} 170 {tx} 205" fill="none" stroke="#222" stroke-width="5.5" stroke-linecap="round"/>'
                 f'<path d="M{x} {y} C{x} {y + 60} {tx} 170 {tx} 205" fill="none" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>')
    o.append(f'<g transform="translate(175 205)">{SENSOR_SOIL}</g>'
             f'<text x="175" y="290" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">Soil moisture sensor</text>')
    o.append('<rect x="242" y="205" width="82" height="56" rx="4" fill="#1e3d8f"/>'
             '<text x="283" y="230" text-anchor="middle" font-size="10" font-weight="700" fill="#fff">EZO-EC</text>'
             '<text x="283" y="245" text-anchor="middle" font-size="8.5" fill="#cfd8ff">isolated carrier</text>'
             f'<text x="283" y="290" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">EC module</text>')
    o.append("</svg>")
    return "".join(o)


def power_svg():
    o = ['<svg viewBox="0 0 400 230" class="card-svg sm" xmlns="http://www.w3.org/2000/svg">',
         f'<rect x="0" y="150" width="400" height="80" fill="{PCB}" rx="6"/>',
         f'<text x="110" y="222" text-anchor="middle" font-size="10.5" font-weight="700" fill="{SILK}">5V IN (top edge)</text>',
         f'<rect x="60" y="150" width="100" height="56" rx="4" fill="{WAGO}" stroke="{WAGO_EDGE}" stroke-width="1.5"/>']
    for x, lab, col in ((88, "GND", BLACK), (132, "+5 V", RED)):
        o.append(f'<circle cx="{x}" cy="164" r="8" fill="#4a4f57"/><rect x="{x - 9}" y="180" width="18" height="16" rx="3" fill="{ORANGE}"/>'
                 f'<path d="M{x} 164 L{x} 110 C{x} 80 {x + 40} 76 {x + 40} 52" fill="none" stroke="#222" stroke-width="6" stroke-linecap="round"/>'
                 f'<path d="M{x} 164 L{x} 110 C{x} 80 {x + 40} 76 {x + 40} 52" fill="none" stroke="{col}" stroke-width="4" stroke-linecap="round"/>'
                 f'<text x="{x - 12 if lab == "GND" else x + 12}" y="134" text-anchor="{"end" if lab == "GND" else "start"}" font-size="10.5" font-weight="700" fill="{INK}">{lab}</text>')
    o.append('<rect x="100" y="8" width="104" height="44" rx="8" fill="#3a3f47"/>'
             '<text x="152" y="35" text-anchor="middle" font-size="11" font-weight="700" fill="#fff">5 V supply</text>')
    # micro-USB alternative
    o.append(f'<rect x="250" y="150" width="96" height="70" rx="5" fill="#2c8a4d"/>'
             f'<rect x="280" y="140" width="36" height="18" rx="3" fill="#b9bec6" stroke="#7c838c"/>'
             f'<path d="M298 140 L298 80 C298 60 300 56 300 52" fill="none" stroke="#333" stroke-width="7" stroke-linecap="round"/>'
             f'<rect x="262" y="8" width="76" height="44" rx="8" fill="#f2f2f2" stroke="#b9bdc4"/>'
             f'<text x="300" y="35" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">USB charger</text>'
             f'<text x="298" y="196" text-anchor="middle" font-size="10" font-weight="700" fill="#fff">Pico W</text>'
             f'<text x="214" y="112" text-anchor="middle" font-size="12" font-weight="700" fill="{MUTED}">or</text>')
    o.append("</svg>")
    return "".join(o)


def relay_svg():
    o = ['<svg viewBox="0 0 440 260" class="card-svg mid" xmlns="http://www.w3.org/2000/svg">',
         f'<rect x="0" y="20" width="96" height="220" fill="{PCB}" rx="6"/>',
         f'<text x="48" y="14" text-anchor="middle" font-size="10.5" font-weight="700" fill="{INK}">W6 RELAY 1</text>',
         f'<rect x="20" y="60" width="76" height="150" rx="4" fill="{WAGO}" stroke="{WAGO_EDGE}" stroke-width="1.5"/>']
    ys = {"NC": 90, "COM": 135, "NO": 180}
    for nm, y in ys.items():
        o.append(f'<rect x="28" y="{y - 10}" width="20" height="20" rx="3" fill="{ORANGE}"/>'
                 f'<rect x="72" y="{y - 9}" width="24" height="18" rx="3" fill="#4a4f57"/>'
                 f'<text x="60" y="{y + 30 if nm == "NO" else y - 14}" text-anchor="middle" font-size="10" font-weight="800" fill="{INK}">{nm}</text>')
    # 12 V supply and pump
    o.append('<rect x="190" y="30" width="110" height="56" rx="8" fill="#3a3f47"/>'
             '<text x="245" y="55" text-anchor="middle" font-size="11" font-weight="700" fill="#fff">Pump supply</text>'
             '<text x="245" y="72" text-anchor="middle" font-size="10" fill="#cfd3da">e.g. 12 V DC</text>'
             '<text x="205" y="102" font-size="11" font-weight="800" fill="#d93a2b">+</text>'
             '<text x="280" y="102" font-size="11" font-weight="800" fill="#2b2b2b">−</text>')
    cx, cy = 360, 190
    o.append(f'<circle cx="{cx}" cy="{cy}" r="36" fill="#2f6fd6"/><circle cx="{cx}" cy="{cy}" r="12" fill="#cfe0ff"/>'
             f'<path d="M{cx} {cy - 26} L{cx + 8} {cy - 12} M{cx + 26} {cy} L{cx + 12} {cy + 8} M{cx} {cy + 26} L{cx - 8} {cy + 12} M{cx - 26} {cy} L{cx - 12} {cy - 8}" stroke="#cfe0ff" stroke-width="4" stroke-linecap="round"/>'
             f'<text x="{cx}" y="{cy + 56}" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">Pump / valve</text>')
    for d, col in ((f"M96 135 C150 135 205 140 210 86", RED),
                   (f"M96 180 C200 180 250 200 324 196", RED),
                   (f"M285 86 C300 140 360 120 360 154", BLACK)):
        o.append(f'<path d="{d}" fill="none" stroke="#222" stroke-width="6" stroke-linecap="round"/>'
                 f'<path d="{d}" fill="none" stroke="{col}" stroke-width="4" stroke-linecap="round"/>')
    o.append("</svg>")
    return "".join(o)


def system_svg():
    def box(x, w, title, sub, fill="#fff"):
        return (f'<rect x="{x}" y="40" width="{w}" height="80" rx="10" fill="{fill}" stroke="#c9ccd1" stroke-width="1.5"/>'
                f'<text x="{x + w / 2}" y="76" text-anchor="middle" font-size="13" font-weight="700" fill="{INK}">{title}</text>'
                f'<text x="{x + w / 2}" y="96" text-anchor="middle" font-size="10.5" fill="{MUTED}">{sub}</text>')

    def arrow(x1, x2, lab):
        return (f'<path d="M{x1} 80 L{x2 - 8} 80" stroke="{ACCENT}" stroke-width="3"/>'
                f'<path d="M{x2 - 10} 73 L{x2} 80 L{x2 - 10} 87 Z" fill="{ACCENT}"/>'
                f'<text x="{(x1 + x2) / 2}" y="68" text-anchor="middle" font-size="10" font-weight="600" fill="{ACCENT}">{lab}</text>')
    return ('<svg viewBox="0 0 720 150" class="wide-svg" xmlns="http://www.w3.org/2000/svg">'
            + box(10, 150, "Sensor Hub", "measures + switches", "#eaf5ef")
            + arrow(160, 270, "WiFi")
            + box(270, 140, "WiFi router", "your home network")
            + arrow(410, 500, "network")
            + box(500, 210, "Sensor Hub station", "Raspberry Pi: stores data, dashboard", "#e8f3f5")
            + '<text x="605" y="142" text-anchor="middle" font-size="10.5" fill="#5b6475">open it in any browser: phone, tablet, PC</text>'
            + "</svg>")


# ---------------------------------------------------------------- page
CARDS = [
    ("W1 · Temperature probe", terminal_card(
        "W1  DS18B20", [(1, "3.3 V"), (2, "GND"), (3, "DATA")],
        [(0, RED), (1, BLACK), (2, YELLOW)], SENSOR_DS18B20, "DS18B20 waterproof probe"),
     "DS18B20 1-Wire probe. Red to 1, black to 2, yellow (data) to 3. Some probes use white or blue for data."),
    ("W2 · Air temperature + humidity", terminal_card(
        "W2  DHT22", [(1, "3.3 V"), (2, "GND"), (3, "DATA")],
        [(0, RED), (1, BLACK), (2, YELLOW)], SENSOR_DHT22, "DHT22 / AM2302"),
     "DHT22 module or bare sensor. + to 1, − to 2, out to 3. The pull-up resistor is on the board. "
     "If no DS18B20 is connected, its temperature fills the temperature line."),
    ("W3 · Motion sensor", terminal_card(
        "W3  PIR", [(1, "3.3 V"), (2, "GND"), (3, "OUT")],
        [(0, RED), (1, BLACK), (2, YELLOW)], SENSOR_PIR, "PIR sensor (e.g. AM312)"),
     "A 3.3 V PIR such as the AM312. The hub switches the sensor's power itself. After power-on the sensor needs "
     "about one minute to settle."),
    ("W4 · Water level", terminal_card(
        "W4  FLOAT", [(1, "3.3 V"), (2, "GND"), (3, "GP16")],
        [(None, RED), (1, WHITE), (2, WHITE)], SENSOR_FLOAT, "Float switch"),
     "Two-wire float switch to pins 2 and 3 (any order), pin 1 stays empty. Contact closed = water in the tank. "
     "Mount or flip the float so it closes when there is water."),
    ("J8 · Water temperature probe (NTC)", terminal_card(
        "J8  NTC", [(1, "—"), (2, "—"), (3, "NTC"), (4, "NTC")],
        [(None, RED), (None, RED), (2, RED), (3, BLACK)], SENSOR_NTC, "10 kΩ NTC probe (B 3950)", pitch=46),
     "10 kΩ NTC probe on pins 3 and 4 (any order); pins 1 and 2 stay empty. Use it as the water temperature for the "
     "EC reading."),
    ("W5 · Spare input", terminal_card(
        "W5  GP17", [(1, "3.3 V"), (2, "GND"), (3, "GP17")],
        [], "", "Reserved for future sensors"),
     "Same layout as W4. Reserved for future firmware features; the current firmware doesn't read it."),
]


def sensor_table():
    rows = [
        ("Temperature probe DS18B20", "W1", "1 · 2 · 3", "temperature", "Temperature"),
        ("Air temperature + humidity DHT22", "W2", "1 · 2 · 3", "humidity", "Humidity, Temperature"),
        ("Motion PIR", "W3", "1 · 2 · 3", "motion", "—"),
        ("Float switch", "W4", "2 · 3", "water_level", "Water Level"),
        ("Water temperature NTC", "J8", "3 · 4", "probe_temp", "Probe Temp"),
        ("Soil moisture (capacitive)", "J11", "holes 10 · 14 · 15", "soil", "Soil"),
        ("EC (Atlas EZO-EC)", "J11", "holes 1 · 2 · 14 · 15", "ec", "EC"),
        ("pH electrode", "pH socket", "BNC", "ph", "pH"),
        ("Light", "on the board", "—", "light", "Light"),
    ]
    return "".join(f"<tr><td>{a}</td><td><b>{b}</b></td><td>{c}</td><td>{e}</td></tr>"
                   for a, b, c, d, e in rows)


CSS = f"""
@page {{ size: A4; margin: 15mm 15mm 16mm 15mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: "Inter", "Helvetica Neue", Arial, sans-serif; color: {INK}; font-size: 10.5pt; line-height: 1.5; margin: 0; background: #fff; }}
.page {{ max-width: 180mm; margin: 0 auto; }}
h1 {{ font-size: 30pt; margin: 0 0 4mm; letter-spacing: -0.5px; }}
h2 {{ font-size: 17pt; margin: 0 0 4mm; padding-bottom: 2mm; border-bottom: 2.5px solid {ACCENT}; break-after: avoid; }}
h2 .num {{ color: {ACCENT}; margin-right: 3mm; }}
h3 {{ font-size: 12pt; margin: 5mm 0 2mm; break-after: avoid; }}
section {{ break-before: page; padding-top: 2mm; }}
section.cover {{ break-before: auto; min-height: 260mm; display: flex; flex-direction: column; }}
.cover .kicker {{ color: {ACCENT}; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; font-size: 10pt; margin-top: 16mm; }}
.cover .lead {{ font-size: 13pt; color: {MUTED}; max-width: 140mm; }}
.cover .board {{ width: 118mm; margin: 10mm auto 0; display: block; }}
.cover .foot {{ margin-top: auto; color: {MUTED}; font-size: 9pt; border-top: 1px solid #e3e5e9; padding-top: 3mm; }}
.board {{ width: 100%; max-width: 104mm; display: block; margin: 0 auto; }}
.wide-svg {{ width: 100%; display: block; margin: 3mm 0 5mm; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 3.5mm; }}
.card {{ border: 1px solid #e1e4e8; border-radius: 3mm; padding: 3mm 4mm 4mm; break-inside: avoid; background: #fbfcfc; }}
.card h4 {{ margin: 0 0 1mm; font-size: 11pt; }}
.card p {{ margin: 1.5mm 0 0; font-size: 8.8pt; color: #333a48; }}
.card-svg {{ width: 100%; display: block; margin: 0 auto; }}
.card-svg.mid {{ max-width: 112mm; }}
.card-svg.sm {{ max-width: 92mm; }}
.legend {{ list-style: none; padding: 0; margin: 4mm 0 0; columns: 2; column-gap: 8mm; font-size: 9.8pt; }}
.legend li {{ break-inside: avoid; margin-bottom: 2.2mm; display: flex; gap: 2.5mm; }}
.legend .n {{ flex: none; width: 6mm; height: 6mm; border-radius: 50%; background: {ACCENT}; color: #fff; font-weight: 700; font-size: 9pt; display: inline-flex; align-items: center; justify-content: center; }}
table {{ width: 100%; border-collapse: collapse; margin: 2mm 0 4mm; font-size: 9.6pt; break-inside: avoid; }}
th {{ text-align: left; background: #eef4f5; color: {INK}; padding: 1.8mm 2.2mm; font-weight: 700; }}
td {{ padding: 1.6mm 2.2mm; border-bottom: 1px solid #e7e9ec; vertical-align: top; }}
code {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 0.9em; background: #f1f3f5; padding: 0.2mm 1mm; border-radius: 1mm; }}
pre {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 8.8pt; background: #f4f6f8; border: 1px solid #e1e4e8; border-radius: 2mm; padding: 3mm 4mm; white-space: pre-wrap; break-inside: avoid; margin: 2mm 0 4mm; }}
ol.steps {{ counter-reset: s; list-style: none; padding: 0; margin: 2mm 0 4mm; }}
ol.steps > li {{ counter-increment: s; position: relative; padding-left: 10mm; margin-bottom: 3mm; break-inside: avoid; }}
ol.steps > li::before {{ content: counter(s); position: absolute; left: 0; top: 0; width: 6.5mm; height: 6.5mm; border-radius: 50%; background: {INK}; color: #fff; font-weight: 700; font-size: 9pt; display: flex; align-items: center; justify-content: center; }}
.tip {{ background: #eef7f8; border-left: 3px solid {ACCENT}; padding: 2.5mm 4mm; margin: 3mm 0; font-size: 9.8pt; break-inside: avoid; }}
.shot {{ position: relative; border: 1px solid #d9dce1; border-radius: 2mm; overflow: hidden; margin: 3mm 0 3mm; break-inside: avoid; }}
.shot img {{ width: 100%; display: block; }}
.shot .b {{ position: absolute; transform: translate(-50%, -50%); width: 7mm; height: 7mm; border-radius: 50%; background: {ORANGE}; color: #fff; font-weight: 800; font-size: 10pt; display: flex; align-items: center; justify-content: center; border: 2px solid #fff; box-shadow: 0 1px 3px rgba(0,0,0,.4); }}
.toc {{ columns: 2; column-gap: 10mm; padding-left: 5mm; }}
.setup {{ display: grid; grid-template-columns: 1fr 52mm; gap: 6mm; align-items: start; }}
.phone {{ border: 2.5mm solid #1d2433; border-radius: 6mm; overflow: hidden; background: #f2f4f6; }}
.phone img {{ width: 100%; display: block; }}
.toc li {{ margin-bottom: 1.5mm; }}
.small {{ font-size: 9pt; color: {MUTED}; }}
.kv td:first-child {{ width: 52mm; font-weight: 600; }}
@media screen {{ body {{ background: #eceef1; }} .page {{ background: #fff; padding: 14mm 15mm; margin: 8mm auto; box-shadow: 0 2px 12px rgba(0,0,0,.08); max-width: 210mm; }} section {{ border-top: 1px dashed #d5d8dc; margin-top: 10mm; padding-top: 8mm; }} section.cover {{ border: none; margin: 0; }} }}
"""


def shot(img, badges):
    b = "".join(f'<span class="b" style="left:{x}%;top:{y}%">{n}</span>' for n, x, y in badges)
    return f'<div class="shot"><img src="img/{img}" alt=""/>{b}</div>'


def build_html():
    cards = "".join(f'<div class="card"><h4>{t}</h4>{svg}<p>{txt}</p></div>' for t, svg, txt in CARDS)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/><title>Sensor Hub V2 — User Manual</title>
<style>{CSS}</style></head><body><div class="page">

<section class="cover">
  <div class="kicker">User Manual</div>
  <h1>Sensor Hub V2</h1>
  <p class="lead">Measure your garden, greenhouse or water tank and switch pumps and valves on a timetable, all from your browser.</p>
  {board_svg(False)}
  <div class="foot">Sensor Hub V2.0 · firmware 1.0 · edition 2026-11</div>
</section>

<section>
  <h2>Contents</h2>
  <ol class="toc">
    <li>How the Sensor Hub works</li><li>The board at a glance</li><li>Connecting sensors</li>
    <li>pH, soil moisture and EC</li><li>Power</li><li>Relay outputs</li>
    <li>Setting up the station</li><li>Connecting the hub to your WiFi</li><li>Advanced settings</li>
    <li>Using the dashboard</li><li>Calibration</li><li>Status light and help</li><li>Technical data</li>
  </ol>

  <h2 style="margin-top:10mm"><span class="num">1</span>How the Sensor Hub works</h2>
  <p>The Sensor Hub reads all connected sensors at a fixed interval (every 30 minutes by default) and sends the values over WiFi to the <b>Sensor Hub station</b>, a Raspberry Pi in your home network. The station stores every reading and shows them on the <b>dashboard</b>, a web page you open on your phone, tablet or computer. The hub stays connected, so a click on the dashboard switches a relay within a second.</p>
  {system_svg()}
  <h3>What you need</h3>
  <table>
    <tr><th>Item</th><th>Notes</th></tr>
    <tr><td>Sensor Hub V2</td><td>Board with Raspberry Pi Pico W, firmware installed</td></tr>
    <tr><td>Sensor Hub station</td><td>Raspberry Pi (3, 4, 5 or Zero 2 W) with Raspberry Pi OS, on the same network (chapter 7)</td></tr>
    <tr><td>5 V power supply</td><td>USB charger (micro-USB) or a 5 V / 1 A supply on the <b>5V IN</b> terminal</td></tr>
    <tr><td>Phone, tablet or computer</td><td>With WiFi, once for the setup page (chapter 8), then for the dashboard</td></tr>
    <tr><td>Sensors</td><td>Any of the sensors in chapter 3 and 4, as many as you need</td></tr>
  </table>
</section>

<section>
  <h2><span class="num">2</span>The board at a glance</h2>
  {board_svg(True)}
  <ul class="legend">
    <li><span class="n">1</span><span><b>Raspberry Pi Pico W</b>: the brain, with WiFi and the green status light</span></li>
    <li><span class="n">2</span><span><b>USB port</b>: power, and the connection to a computer for advanced settings</span></li>
    <li><span class="n">3</span><span><b>5V IN</b>: alternative power input (+ right, − left)</span></li>
    <li><span class="n">4</span><span><b>pH socket</b> (BNC) for a pH electrode</span></li>
    <li><span class="n">5</span><span><b>W6 Relay 1</b>: switched output for a pump or valve</span></li>
    <li><span class="n">6</span><span><b>W7 Relay 2</b>: second switched output</span></li>
    <li><span class="n">7</span><span><b>Sensor ports W1–W5</b>: push-in terminals on the bottom edge</span></li>
    <li><span class="n">8</span><span><b>J8</b>: water temperature probe (NTC)</span></li>
    <li><span class="n">9</span><span><b>J11 expansion holes</b>: soil moisture sensor and EC module</span></li>
    <li><span class="n">10</span><span><b>Light sensor</b>: built in, under the light pipe to the lid</span></li>
  </ul>
  <h3>Push-in terminals</h3>
  <p>All sensor ports are push-in terminals. Strip 8–9 mm of insulation and push the wire in; solid wire and wire with a ferrule go straight in. For stranded wire without a ferrule, press the orange button first, insert the wire and let go. To remove a wire, press the orange button and pull. On W1–W5 and J8, pin 1 is the left pin as you look at the board with the text upright.</p>
  <table>
    <tr><th>Terminal</th><th>Wire size</th><th>Strip length</th></tr>
    <tr><td>W1–W5, J8, 5V IN</td><td>0.2–1.5 mm² (AWG 24–16)</td><td>8–9 mm</td></tr>
    <tr><td>W6, W7 (relays)</td><td>0.5–2.5 mm²</td><td>5–6 mm, open the clamp with a small screwdriver</td></tr>
  </table>
</section>

<section>
  <h2><span class="num">3</span>Connecting sensors</h2>
  <p>Connect only the sensors you need. Each sensor has its own port, so there is nothing to set on the board. Then tick the connected sensors on the setup page (chapter 8).</p>
  <div class="grid2">{cards}</div>
</section>

<section>
  <h2><span class="num">4</span>pH, soil moisture and EC</h2>
  <h3>pH electrode</h3>
  <p>Screw the BNC plug of the pH electrode onto the <b>pH socket</b> (or onto the BNC socket in the enclosure wall, if your hub is built into a box). Any standard combination pH electrode with a BNC plug works. Calibrate it before the first use (chapter 11).</p>
  <h3>Soil moisture and EC (J11)</h3>
  <p>The soil moisture sensor and the EC module connect to the J11 expansion holes. Solder the wires in from the top side, or use the pre-made cable if one came with your sensor.</p>
  <div class="card">{j11_svg()}
    <table>
      <tr><th>Sensor</th><th>Wire</th><th>J11 hole</th></tr>
      <tr><td rowspan="3">Capacitive soil moisture sensor v2.0</td><td>AOUT (yellow)</td><td>10</td></tr>
      <tr><td>VCC (red)</td><td>14</td></tr><tr><td>GND (black)</td><td>15</td></tr>
      <tr><td rowspan="4">Atlas EZO-EC on its isolated carrier</td><td>SDA</td><td>1</td></tr>
      <tr><td>SCL</td><td>2</td></tr><tr><td>VCC</td><td>14</td></tr><tr><td>GND</td><td>15 or 16</td></tr>
    </table>
    <p class="small">The EZO-EC needs two 4.7 kΩ resistors in its cable, one from SDA to VCC and one from SCL to VCC, and must be set to I2C mode (address 100). The EC kit for the Sensor Hub comes ready with both.</p>
  </div>
  <h3>Light</h3>
  <p>The light sensor is built into the board. It looks up through the light pipe in the lid, so keep the window in the lid clean.</p>
  <h3>Overview</h3>
  <table><tr><th>Sensor</th><th>Port</th><th>Pins</th><th>Dashboard line</th></tr>{sensor_table()}</table>
</section>

<section>
  <h2><span class="num">5</span>Power</h2>
  <p>Power the hub in one of two ways:</p>
  <div class="card">{power_svg()}</div>
  <ul>
    <li><b>USB:</b> plug a USB charger (5 V, at least 1 A) into the micro-USB port of the Pico W.</li>
    <li><b>5V IN terminal:</b> connect a 5 V supply, <b>+</b> to the right pin, <b>−</b> to the left pin. This suits a fixed installation in an enclosure.</li>
  </ul>
  <p>Using both at the same time is fine. The hub draws about 50 mA and about 80 mA more for each relay that is on.</p>

</section>

<section>
  <h2><span class="num">6</span>Relay outputs</h2>
  <p>The two relays switch pumps, valves, lights or fans. Each output has three contacts:</p>
  <table>
    <tr><th>Contact</th><th>Meaning</th></tr>
    <tr><td><b>COM</b></td><td>Common: the supply wire comes in here</td></tr>
    <tr><td><b>NO</b></td><td>Normally open: connected to COM while the relay is <b>on</b>. Use this for a pump or valve</td></tr>
    <tr><td><b>NC</b></td><td>Normally closed: connected to COM while the relay is <b>off</b></td></tr>
  </table>
  <div class="card">{relay_svg()}</div>
  <p>Example with a 12 V pump: the <b>+</b> wire of the pump supply goes to <b>COM</b>, a wire from <b>NO</b> goes to the pump's <b>+</b>, and the pump's <b>−</b> goes back to the supply's <b>−</b>. The relay works like a switch in the + wire.</p>
  <p>The order of the contacts is printed next to each terminal: on W6 it is NC · COM · NO from top to bottom, on W7 it is NO · COM · NC. Each relay switches up to 230 V AC / 5 A or 24 V DC / 5 A. Connections to the 230 V house installation are made by an electrician.</p>
</section>

<section>
  <h2><span class="num">7</span>Setting up the station</h2>
  <p>The station is a Raspberry Pi that stays on in your home network. Do this once; several hubs can use the same station.</p>
  <ol class="steps">
    <li>Install <b>Raspberry Pi OS</b> with the Raspberry Pi Imager (raspberrypi.com/software). In the Imager settings, enter your WiFi, a user name and switch on SSH.</li>
    <li>Copy the <code>sensor-hub</code> folder that came with your hub into the home folder of the Pi.</li>
    <li>Open a terminal on the Pi (or connect with <code>ssh</code>) and install the station:
<pre>sudo timedatectl set-timezone Europe/Zurich
cd ~/sensor-hub
python3 -m venv venv
venv/bin/pip install -r server/requirements.txt</pre></li>
    <li>Start the station automatically at every boot:
<pre>sudo tee /etc/systemd/system/sensor-hub.service &gt;/dev/null &lt;&lt;EOF
[Unit]
Description=Sensor Hub station
After=network-online.target
[Service]
WorkingDirectory=/home/$USER/sensor-hub/server
ExecStart=/home/$USER/sensor-hub/venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8080
Environment=DB_PATH=/home/$USER/sensor-hub/sensor_hub.db
Restart=on-failure
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl enable --now sensor-hub</pre></li>
    <li>Note the address of the Pi: <code>hostname -I</code> shows it, for example <code>192.168.1.50</code>. The dashboard is now at <b>http://192.168.1.50:8080</b>. You need this address in the next chapter.</li>
  </ol>
  <div class="tip"><b>Measuring interval:</b> the station tells every hub how often to store a reading. The default is every 30 minutes (1800 s). For another interval, add the line <code>Environment=POLL_INTERVAL_S=600</code> (here: 10 minutes) to the <code>[Service]</code> block and restart with <code>sudo systemctl restart sensor-hub</code>.</div>
  <div class="tip"><b>Dashboard away from home:</b> install Tailscale on the Pi and on your phone (tailscale.com). The dashboard is then at <code>http://&lt;tailscale address of the Pi&gt;:8080</code> from anywhere.</div>
</section>

<section>
  <h2><span class="num">8</span>Connecting the hub to your WiFi</h2>
  <p>A new hub has no WiFi details yet. It opens its own WiFi with a setup page, so all you need is a phone, tablet or computer.</p>
  <div class="setup">
    <div class="setup-steps">
      <ol class="steps">
        <li>Connect the sensors (chapters 3 and 4) and power the hub. After about 10 seconds the green light on the Pico W blinks slowly: the hub is in setup mode.</li>
        <li>On your phone, open the WiFi settings and join <b>SensorHub-xxxx</b> (xxxx is different for every hub). Password: <code>sensorhub</code></li>
        <li>The setup page opens by itself. If it doesn't, open <b>http://192.168.4.1</b> in the browser.</li>
        <li>Fill in the page:
          <table class="kv">
            <tr><td>Name of this hub</td><td>How the hub appears on the dashboard, e.g. <i>greenhouse</i>. Give every hub its own name</td></tr>
            <tr><td>WiFi name</td><td>Tap the field to pick your WiFi from the list (2.4 GHz)</td></tr>
            <tr><td>WiFi password</td><td>The password of your WiFi</td></tr>
            <tr><td>Station address</td><td>The address of your station from chapter 7, e.g. <code>192.168.1.50</code></td></tr>
            <tr><td>Connected sensors</td><td>Tick every sensor you connected</td></tr>
          </table></li>
        <li>Tap <b>Save and connect</b>. The hub restarts, joins your WiFi and appears on the dashboard about 30 seconds later, with <b>● Online</b> next to its name.</li>
      </ol>
    </div>
    <div class="phone"><img src="img/setup_page.png" alt="Setup page"/></div>
  </div>
  <div class="tip">If the WiFi password or the station address was wrong, the hub opens the <b>SensorHub</b> WiFi again. The setup page then says what to fix at the top.</div>
  <h3>Changing the settings later</h3>
  <p>To change the WiFi, the station address, the name or the sensors, open setup mode again:</p>
  <ol class="steps">
    <li>Unplug the power and plug it back in. The green light blinks quickly for 5 seconds.</li>
    <li>While it blinks, press and hold the small white <b>BOOTSEL</b> button on the Pico W for 2 seconds, until the light stays on.</li>
    <li>Release the button. The hub opens <b>SensorHub-xxxx</b> again, and the page shows your saved settings. Leave the password field empty to keep the saved password.</li>
  </ol>
  <p class="small">Setup mode ends after 15 minutes without changes, and the hub carries on with its saved settings.</p>
</section>

<section>
  <h2><span class="num">9</span>Advanced settings</h2>
  <p>Everything for daily use is set on the setup page and the dashboard. A few extra settings live in the file <code>config.json</code> on the Pico W. To change them, install the free program <b>Thonny</b> (thonny.org), connect the hub with a micro-USB cable, choose <b>MicroPython (Raspberry Pi Pico)</b> in the bottom-right corner and click the red <b>Stop</b> button. Open <b>View → Files</b>, double-click <code>config.json</code> under <b>Raspberry Pi Pico</b>, edit, save with Ctrl+S and unplug the cable.</p>
  <h3>Automatic rules</h3>
  <p>Besides the timetable on the dashboard, the hub can switch a relay by itself from a sensor value. Rules sit in <code>"relay_rules"</code> and are checked at every reading. Example: water for 5 minutes when the soil is drier than 30 %, and stop as soon as it reaches 60 %:</p>
<pre>"relay_rules": [
  {{ "sensor": "soil_pct", "op": "&gt;=", "value": 60, "action": "relay_off" }},
  {{ "sensor": "soil_pct", "op": "&lt;",  "value": 30, "action": "relay_on", "duration_s": 300 }}
],</pre>
  <p>Add <code>"relay": 2</code> to a rule for relay 2. The factory setting is an empty list <code>[]</code>: no rules.</p>
  <h3>Longest on-time</h3>
  <p><code>"relay": {{ "max_on_duration_s": 7200 }}</code> is the longest time a relay stays on in one go, here 2 hours. Every command, timetable entry and rule stops at this limit.</p>
  <h3>Battery operation</h3>
  <p>On mains power the hub stays connected, so it switches at once. On a power bank, set <code>"power": {{ "always_on": false }}</code>. The hub then sleeps between readings and a power bank lasts for months, but relay commands and calibration wait until its next check-in.</p>
  <h3>Water temperature probe</h3>
  <p>For a 10 kΩ NTC with B = 3950 nothing needs to be set. For another probe, enter its values under <code>"probe_temp": {{ "ntc_r0": 10000, "ntc_b": 3950 }}</code>.</p>
</section>

<section>
  <h2><span class="num">10</span>Using the dashboard</h2>
  <p>Open <b>http://&lt;address of the station&gt;:8080</b> in any browser. Tip: on your phone, add the page to the home screen.</p>
  <h3>Readings</h3>
  {shot("dashboard_chart.png", [(1, 23, 9.5), (2, 36.5, 5), (3, 54.5, 18.2), (4, 18.5, 23.5), (5, 50, 62)])}
  <ol class="steps">
    <li><b>Device</b>: choose the hub. Every hub with its own name appears here.</li>
    <li><b>● Online</b>: the hub is connected right now. Otherwise you see the time of its last contact.</li>
    <li><b>Sensor switches</b>: tick the values you want to see in the chart.</li>
    <li><b>Time range</b>: last 6 hours, 24 hours or 7 days.</li>
    <li><b>Chart</b>: the colours are explained above the chart. Temperature, humidity, soil, pH and water level use the left scale; EC and light use the right scale. Water level is 1 with water in the tank and 0 when it is empty. The page refreshes by itself every 2 minutes.</li>
  </ol>
</section>

<section>
  <h3>Switching the relays</h3>
  {shot("dashboard_relays.png", [(1, 25.5, 17.9), (2, 24.5, 29.8), (3, 21, 34.7), (4, 52, 52), (5, 45, 62), (6, 22.5, 77.8), (7, 84, 93.3)])}
  <ol class="steps">
    <li><b>ON / OFF</b>: switches the relay straight away.</li>
    <li><b>ON for</b>: how long the relay stays on after <b>ON</b>, in minutes.</li>
    <li><b>Status</b>: confirms what the hub did, e.g. <i>Relay 1 is on for 5 min</i>.</li>
    <li><b>Daily schedule</b>: your saved timetable. <b>×</b> removes an entry.</li>
    <li><b>New entry</b>: choose the relay, the start time, the duration in minutes and the days, then click <b>+ Add Slot</b>.</li>
    <li><b>Skip if</b>: the entry is skipped when the soil is already moist enough (<i>Soil moisture ≥</i> a value in %) or when the tank is empty (<i>No water in tank</i>, needs the float switch on W4).</li>
    <li><b>Save Schedule</b>: the hub takes over the timetable within a minute and keeps it, also when the WiFi is down. Entries start within a minute of their time.</li>
  </ol>
</section>

<section>
  <h2><span class="num">11</span>Calibration</h2>
  <p>pH electrode, soil moisture sensor and EC probe are calibrated on the dashboard, in the <b>Calibration</b> box at the bottom. The hub needs to be <b>● Online</b>.</p>
  {shot("dashboard_calibration.png", [(1, 18.5, 24), (2, 58, 48), (3, 11.3, 62), (4, 18, 83)])}
  <ol class="steps">
    <li>Choose the sensor and click <b>Start</b>. The box shows the step you are on.</li>
    <li>Follow the instruction for this step.</li>
    <li><b>Measure</b> reads the sensor, <b>Next</b> goes to the next step. In the last step <b>Save</b> stores the calibration on the hub.</li>
    <li>The measured value, or a note if something looks wrong.</li>
  </ol>
  <table>
    <tr><th>Sensor</th><th>What you need</th><th>Steps</th></tr>
    <tr><td>pH electrode</td><td>pH 7.00 and pH 4.01 buffer solution, distilled water</td><td>Measure in pH 7, rinse, measure in pH 4, save. Repeat every one to two months</td></tr>
    <tr><td>Soil moisture</td><td>A glass of water</td><td>Measure dry in the air, measure in water up to the line, save. Once per sensor</td></tr>
    <tr><td>EC probe</td><td>12 880 and 80 000 µS/cm calibration solution</td><td>Calibrate dry, in 12 880, in 80 000. Each point is stored on the EC module right away</td></tr>
  </table>
  <div class="tip">Wait until the reading is steady before you go on: press <b>Measure</b> a few times. With fresh buffer solutions the result is best.</div>
</section>

<section>
  <h2><span class="num">12</span>Status light and help</h2>
  <table>
    <tr><th>Green light on the Pico W</th><th>Meaning</th></tr>
    <tr><td>Blinks quickly for 5 seconds after power-on</td><td>The hub starts. Hold <b>BOOTSEL</b> now for setup mode (chapter 8)</td></tr>
    <tr><td>Blinks slowly, on and off every half second</td><td>Setup mode: join <b>SensorHub-xxxx</b></td></tr>
    <tr><td>Lights up for a few seconds</td><td>The hub is measuring and sending</td></tr>
    <tr><td>Off</td><td>Normal operation between readings</td></tr>
    <tr><td>5 quick flashes, pause, repeat</td><td>The settings file can't be read: open setup mode again (chapter 8)</td></tr>
  </table>
  <h3>Questions and answers</h3>
  <table>
    <tr><th>What you see</th><th>What to do</th></tr>
    <tr><td>The dashboard says “Could not reach server”</td><td>Check that the station is running: <code>sudo systemctl status sensor-hub</code> on the Pi, and that the address in the browser ends in <code>:8080</code>.</td></tr>
    <tr><td>The hub doesn't appear under <b>Device</b></td><td>Wait one minute. If the <b>SensorHub</b> WiFi is back, join it: the setup page says what to fix.</td></tr>
    <tr><td>The hub shows “Last seen” instead of <b>● Online</b></td><td>The hub has no connection right now, e.g. WiFi out of reach or no power. It keeps measuring and sends up to 48 stored readings as soon as it is back.</td></tr>
    <tr><td>The relay status says “waiting for the hub”</td><td>The hub is offline or set to battery operation (chapter 9); it switches at its next check-in.</td></tr>
    <tr><td>A sensor has no line in the chart</td><td>Tick it at the top of the chart, check that it is ticked on the setup page and check the wiring against chapter 3.</td></tr>
    <tr><td>Soil shows 0 % or 100 % all the time</td><td>Calibrate the sensor (chapter 11).</td></tr>
    <tr><td>Motion is empty after power-on</td><td>The PIR settles for about one minute; the next reading has a value.</td></tr>
    <tr><td>New WiFi or new router</td><td>Open setup mode with the BOOTSEL button (chapter 8) and pick the new WiFi.</td></tr>
  </table>
</section>

<section>
  <h2><span class="num">13</span>Technical data</h2>
  <table class="kv">
    <tr><td>Controller</td><td>Raspberry Pi Pico W (RP2040, WiFi 2.4 GHz)</td></tr>
    <tr><td>Power supply</td><td>5 V DC via micro-USB or 5V IN terminal</td></tr>
    <tr><td>Current draw</td><td>about 50 mA, + 80 mA per relay that is on</td></tr>
    <tr><td>Relays</td><td>2 × changeover (NO/COM/NC), 230 V AC / 5 A, 24 V DC / 5 A</td></tr>
    <tr><td>Sensor ports</td><td>5 × 3-pin (W1–W5), 1 × 4-pin (J8), all 3.3 V</td></tr>
    <tr><td>Analog inputs</td><td>pH (BNC, high-impedance input), NTC, soil moisture</td></tr>
    <tr><td>Built-in sensors</td><td>Light 0–120 000 lux</td></tr>
    <tr><td>Measuring interval</td><td>Default 30 minutes, set on the station</td></tr>
    <tr><td>Relay response</td><td>Under 1 second from the dashboard; timetable within 1 minute</td></tr>
    <tr><td>Setup</td><td>Own WiFi <i>SensorHub-xxxx</i> with setup page, no app needed</td></tr>
    <tr><td>Storage without WiFi</td><td>Last 48 readings on the hub</td></tr>
    <tr><td>Board size</td><td>100 × 100 mm, 4 × M3 mounting holes (3.5 mm from each corner)</td></tr>
  </table>
  <h3>Port pin map</h3>
  <table>
    <tr><th>Port</th><th>Pin 1</th><th>Pin 2</th><th>Pin 3</th><th>Pin 4</th></tr>
    <tr><td>W1</td><td>3.3 V</td><td>GND</td><td>1-Wire (GP8)</td><td></td></tr>
    <tr><td>W2</td><td>3.3 V</td><td>GND</td><td>DHT data (GP9)</td><td></td></tr>
    <tr><td>W3</td><td>3.3 V switched</td><td>GND</td><td>PIR out (GP11)</td><td></td></tr>
    <tr><td>W4</td><td>3.3 V</td><td>GND</td><td>GP16</td><td></td></tr>
    <tr><td>W5</td><td>3.3 V</td><td>GND</td><td>GP17</td><td></td></tr>
    <tr><td>J8</td><td>—</td><td>—</td><td>NTC</td><td>NTC (GND)</td></tr>
    <tr><td>5V IN</td><td colspan="4">+ 5 V right pin, GND left pin</td></tr>
    <tr><td>W6 (Relay 1)</td><td>NO</td><td>COM</td><td>NC</td><td></td></tr>
    <tr><td>W7 (Relay 2)</td><td>NC</td><td>COM</td><td>NO</td><td></td></tr>
  </table>
  <p class="small">J11 holes: 1 GP4 · 2 GP5 · 3 GP6 · 4 GP7 · 5 GP18 · 6 GP19 · 7 GP20 · 8 GP21 · 9 GP22 · 10 GP26 · 11 GP27 · 12 GP28 · 13 RUN · 14 3.3 V · 15–16 GND</p>
</section>

</div></body></html>
"""


def main():
    out = HERE / "user_manual.html"
    out.write_text(build_html(), encoding="utf-8")
    print("wrote", out)
    if "--no-pdf" in sys.argv:
        return
    chrome = next((c for c in ("google-chrome-stable", "google-chrome", "chromium", "brave") if shutil.which(c)), None)
    if not chrome:
        print("no Chrome/Chromium found, skipping the PDF")
        return
    pdf = HERE / "user_manual.pdf"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", out.as_uri()], check=True, capture_output=True)
    print("wrote", pdf)


if __name__ == "__main__":
    main()
