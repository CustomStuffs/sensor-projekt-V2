"""JLCPCB fabrication + assembly files for the COMPACT sensor_hub.kicad_pcb.
Run from the repo root:  python3 hardware-compact/tools/jlc_export.py [--full]
Writes hardware-compact/fab/: gerbers.zip (Gerbers + drill), bom_jlc.csv, cpl_jlc.csv.

Default: only SMD parts are assembled by JLCPCB; THT parts (Pico sockets, relays,
Wago/JST terminals, BNC, X2 caps, UART header) are hand-soldered. DNP parts are skipped.
Compact board: the SMD parts sit on BOTH sides (U6 + C9 on top under the light pipe,
everything else on the bottom) -> JLC double-sided assembly. Bottom rows get
Layer = Bottom and the rotation convention of Bouni/kicad-jlcpcb-tools
(rotation mirrored: 180 - KiCad angle, then the same per-package offset as on top).
Bottom rotations are NOT verified in JLC's preview yet.
--full: also the THT parts (JLC Standard PCBA, THT assembly), written to
bom_jlc_full.csv / cpl_jlc_full.csv. U1 (Pico WH) is fitted as two 1x20 female
headers U1A/U1B; the Pico itself is plugged in by hand.
LCSC numbers checked against JLCPCB stock on 2026-09-28 (BC817-40 on 2026-10-24,
THT parts on 2026-10-25). SMD rotation offsets checked against JLCPCB's placement
preview on 2026-10-07; THT rotations NOT yet checked (see ROT_THT)."""
import csv, os, subprocess, sys, tempfile, zipfile
from collections import defaultdict
import pcbnew

F = "hardware-compact/kicad/sensor_hub.kicad_pcb"
OUT = "hardware-compact/fab"

# (value, footprint name) -> LCSC part number.  "base" = JLC basic part (no setup fee)
LCSC = {
    ("100nF", "C_0603_1608Metric"): "C14663",          # base  CC0603KRX7R9BB104 50V X7R
    ("1uF", "C_0603_1608Metric"): "C15849",            # base  CL10A105KB8NNNC 50V X5R
    ("10uF", "C_0805_2012Metric"): "C15850",           # base  CL21A106KAYNNNE 25V X5R
    ("10M", "R_0603_1608Metric"): "C7250",             # base  0603WAF1005T5E 1%
    ("100k", "R_0603_1608Metric"): "C25803",           # base  0603WAF1003T5E 1%
    ("10k", "R_0603_1608Metric"): "C25804",            # base  0603WAF1002T5E 1%
    ("4k7", "R_0603_1608Metric"): "C23162",            # base  0603WAF4701T5E 1%
    ("1k", "R_0603_1608Metric"): "C21190",             # base  0603WAF1001T5E 1%
    ("100R", "R_1206_3216Metric"): "C17901",           # base  1206W4F1000T5E 200 V
    ("BAV99", "SOT-23"): "C2500",                      # base  BAV99,215
    ("1N4148W", "D_SOD-123"): "C81598",                # base
    ("BC817-40", "SOT-23"): "C545563",                 # ext   (C52801 Nexperia ran out of stock)
    ("BSS84PXUMA1", "SOT-23"): "C152212",              # ext   BSS84PH6327 (same Infineon die)
    ("ADS1115IDGSR", "MSOP-10_3x3mm_P0.5mm"): "C37593",  # ext
    ("AD8603AUJZ", "TSOT-23-5"): "C14937",             # ext   AD8603AUJZ-REEL7
    ("AP2112K-3.3TRG1", "SOT-23-5"): "C51118",         # ext
    ("VEML7700-TT", "VEML7700_TT"): "C1850416",        # ext
}

# footprint name -> degrees added to KiCad's rotation so JLC's part model lands pin 1 on pad 1
# (JLC models are drawn in other orientations; passives, SOD-123 and VEML7700 match as is)
ROT = {
    "SOT-23": 180,                                     # D1, Q1-Q3
    "TSOT-23-5": 180,                                  # U4
    "SOT-23-5": 270,                                   # U5
    "MSOP-10_3x3mm_P0.5mm": 270,                       # U2
}

# THT parts for --full, keyed by footprint name (board values can lag behind the
# fitted part, e.g. J1) -> (comment, LCSC part number).  All JLC "extended".
LCSC_THT = {
    "RaspberryPi_Pico_Common_THT": ("Pico socket 1x20 female 2.54mm H8.5", "C2905423"),        # Kinghelm KH-2.54FH-1X20P-H8.5, x2 per board
    "Relay_SPDT_Omron_G2RL-1-E": ("G2RL-1-E DC5", "C1524515"),                                  # Omron, reinforced insulation, do not substitute
    "BNC_Radiall_R141426168_Vertical": ("BNC Radiall R141426168", "C3174843"),                  # pre-order (0 pcs on 2026-10-25)
    "TerminalBlock_WAGO_2601-1103_1x03_P3.50mm_Horizontal": ("WAGO 2601-1103", "C7472698"),     # pre-order (0 pcs on 2026-10-25)
    "TerminalBlock_WAGO_2601-1102_1x02_P3.50mm_Horizontal": ("WAGO 2601-1102", "C7509568"),     # J8 NTC
    "JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical": ("JST B3B-XH-A", "C144394"),                       # J5, J6 (W4/W5)
    "JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical": ("JST B2B-XH-A", "C158012"),                       # J9 (5 V in)
    "TerminalBlock_WAGO_236-403_1x03_P5.00mm_45Degree": ("WAGO 236-403", "C3820233"),
    "C_Rect_L13.0mm_W6.0mm_P10.00mm_FKS3_FKP3_MKS4": ("100nF X2 275VAC R46KF310000M1M", "C183560"),
    "PinHeader_1x04_P2.54mm_Vertical": ("Header 1x4 2.54mm", "C2905435"),                        # Kinghelm KH-2.54PH180-1X4P
}

# footprint name -> degrees added for THT parts.  All 0 = KiCad rotation as is; NOT
# verified yet: check every THT part in JLCPCB's placement preview (pin 1, Wago wire
# entry toward the board edge, BNC centre pin on the square pad) and fill this in.
ROT_THT = {
    "Relay_SPDT_Omron_G2RL-1-E": 270,                  # preview 2026-10-25: JLC model 90 deg off, +90 put its pins 180 deg wrong (bottom view)
    "PinHeader_1x04_P2.54mm_Vertical": 90,             # preview 2026-10-25: HDR1 lay across its pins
}

FULL = "--full" in sys.argv

b = pcbnew.LoadBoard(F)
os.makedirs(OUT, exist_ok=True)

# (designator, comment, footprint, lcsc, x_mm, y_mm, layer, rotation)
parts = []
for f in b.GetFootprints():
    if f.IsDNP() or f.IsExcludedFromBOM():
        continue
    ref, fp = f.GetReference(), str(f.GetFPID().GetLibItemName())
    p, rot = f.GetPosition(), f.GetOrientationDegrees()
    layer = "Top" if f.GetLayer() == pcbnew.F_Cu else "Bottom"
    if layer == "Bottom":
        rot = (180 - rot) % 360                      # JLC looks at bottom parts mirrored (Y axis)
    if f.GetAttributes() & pcbnew.FP_SMD:
        key = (f.GetValue(), fp)
        if key not in LCSC:
            sys.exit("no LCSC part for %s %s" % (ref, key))
        parts.append((ref, key[0], fp, LCSC[key], pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), layer, (rot + ROT.get(fp, 0)) % 360))
        continue
    if not FULL:
        continue
    if fp not in LCSC_THT:
        sys.exit("no LCSC part for THT %s %s" % (ref, fp))
    comment, lcsc = LCSC_THT[fp]
    if fp == "RaspberryPi_Pico_Common_THT":
        # one female header per pin row: pads 1-20 -> U1A, 21-40 -> U1B, placed at the row centre
        for suffix, nums in (("A", range(1, 21)), ("B", range(21, 41))):
            pads = [q for q in f.Pads() if q.GetNumber() in {str(n) for n in nums}]
            x = sum(pcbnew.ToMM(q.GetPosition().x) for q in pads) / len(pads)
            y = sum(pcbnew.ToMM(q.GetPosition().y) for q in pads) / len(pads)
            parts.append((ref + suffix, comment, "PinSocket_1x20_P2.54mm_Vertical", lcsc, x, y, layer, (rot + 90 + ROT_THT.get(fp, 0)) % 360))
        continue
    # JLC places THT parts by their centre, KiCad THT footprints sit on pin 1 -> use the pad bounding-box centre
    xs = [pcbnew.ToMM(q.GetPosition().x) for q in f.Pads()]; ys = [pcbnew.ToMM(q.GetPosition().y) for q in f.Pads()]
    parts.append((ref, comment, fp, lcsc, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, layer, (rot + ROT_THT.get(fp, 0)) % 360))

suffix = "_full" if FULL else ""

# ── BOM: Comment, Designator, Footprint, LCSC Part # ──────────────────────────
groups = defaultdict(list)
for d, comment, fp, lcsc, *_ in parts:
    groups[(comment, fp, lcsc)].append(d)
nat = lambda r: (r.rstrip("0123456789AB"), int(r.rstrip("AB")[len(r.rstrip("0123456789AB")):] or 0), r)
with open(os.path.join(OUT, "bom_jlc%s.csv" % suffix), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for key in sorted(groups, key=lambda k: nat(sorted(groups[k], key=nat)[0])):
        w.writerow([key[0], ",".join(sorted(groups[key], key=nat)), key[1], key[2]])

# ── CPL: Designator, Mid X, Mid Y, Layer, Rotation (KiCad pos convention, Y up) ──
with open(os.path.join(OUT, "cpl_jlc%s.csv" % suffix), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for d, _, _, _, x, y, layer, rot in sorted(parts, key=lambda s: nat(s[0])):
        w.writerow([d, "%.4fmm" % x, "%.4fmm" % -y, layer, "%g" % rot])

# ── Gerbers + drill -> gerbers.zip ────────────────────────────────────────────
with tempfile.TemporaryDirectory() as tmp:
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask",
                    "-o", tmp + "/", F], check=True, capture_output=True)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                    "--generate-map", "--map-format", "gerberx2", "-o", tmp + "/", F], check=True, capture_output=True)
    with zipfile.ZipFile(os.path.join(OUT, "gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(tmp)):
            z.write(os.path.join(tmp, n), n)
        names = z.namelist()

print("%s parts: %d in %d BOM lines -> bom_jlc%s.csv, cpl_jlc%s.csv" % ("SMD+THT" if FULL else "SMD", len(parts), len(groups), suffix, suffix))
print("  by side: top %d, bottom %d (both sides populated -> JLC double-sided assembly)"
      % (sum(1 for q in parts if q[6] == "Top"), sum(1 for q in parts if q[6] == "Bottom")))
print("bottom-side rotations not verified: check them in JLCPCB's placement preview before ordering")
if FULL:
    print("THT rotations not verified: check every THT part in JLCPCB's placement preview before ordering")
print("gerbers.zip:", ", ".join(names))
