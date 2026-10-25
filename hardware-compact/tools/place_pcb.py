"""Board setup for the COMPACT sensor_hub.kicad_pcb (KiCad 10 pcbnew API).
Outline W x H, mounting holes, isolation slot, rule areas, footprint swaps, two-sided
placement, silkscreen. Board coordinates: (0,0) = top-left board corner = page (OX, OY),
y pointing down. Floorplan + reasoning: hardware-compact/docs/compact_plan.md.

  x=0            ~22              ~48 |slot|                         x=W
  +--------------+------------------+--+-----------------------------+ y=0
  | J2 W1  (top) | J8 NTC  J9 J5 J6 |  | J7 W6 (wire entry: top edge)|
  | J3 W2        | BNC J1  (pH)     |K1 coil | K1 contacts    C19    |
  | J4 W3        | U6 light pipe    |K2 coil | K2 contacts    C20    |
  | (Pico WH on  | J11 spare GPIO   |  | J10 W7 (wire entry: bottom) |
  |  the BOTTOM) |                  |  |                              |
  +--------------+------------------+--+-----------------------------+ y=H
  SELV (left of x ~47.5)                MAINS (right of the slot)
"""
import math, sys
import pcbnew

F = sys.argv[1] if len(sys.argv) > 1 else "hardware-compact/kicad/sensor_hub.kicad_pcb"
b = pcbnew.LoadBoard(F)
MM = pcbnew.FromMM
OX, OY = 40.0, 40.0
W, H = 82.0, 60.0
# relay column: K1/K2 rotated 90 deg, coil pads at x = KX (SELV), contacts at KX+15/20/25
KX = W - 35.93           # leaves room for the snubber caps right of the relays
K1Y = 25.4               # K1 pad A1 (and the far contact row); near row = K1Y - 7.5
K2Y = K1Y + 14.0         # K2 pad A1 (near contact row); far row = K2Y - 7.5
SELV_MAX_X = KX + 15 - 1.5 - 8.0   # 8 mm left of the 3 mm NC tracks at KX+15


def FP(ref):
    for f in b.GetFootprints():
        if f.GetReference() == ref: return f
    raise KeyError(ref)
P = lambda x, y: pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))

# ── clean previous generated items (idempotent) ─────────────────────────────
DR = b.Drawings()
for d in [DR[i] for i in range(len(DR))]:
    if d.GetLayer() in (pcbnew.Edge_Cuts,) or (d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and d.GetClass() == "PCB_TEXT"):
        b.Delete(d)
for z in list(b.Zones()):
    b.Delete(z)
for f in list(b.GetFootprints()):
    if f.GetReference() in ("H1", "H2", "H3", "H4", "H5", "H6", "H7", "U3", "R15", "R16", "C3", "C4", "C5"):
        b.Delete(f)
for p in FP("U1").Pads():                          # GP13/GP14 were the EC PWM outputs, now unused
    if p.GetNumber() in ("17", "19"): p.SetNetCode(0)


def rect(x0, y0, x1, y1, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(P(x0, y0)); s.SetEnd(P(x1, y1)); s.SetLayer(layer); s.SetWidth(MM(w)); b.Add(s)

rect(0, 0, W, H)                                   # board outline
# isolation slot (2 mm, Edge.Cuts) under both relay bodies between coil pads (KX) and
# contact pads (KX+15), continued through the K1/K2 gap = along the MAINS/SELV boundary.
# The board bridges above and below it carry the terminals.
SLOT = (KX + 8.0, 13.0, KX + 10.0, 46.0)
rect(*SLOT)

# ── footprint swaps (keep nets / UUID path; schematic carries the same footprint) ──
def swap(ref, lib, name, value, padmap=None, fallback_pad=None, libdir=None):
    old = FP(ref)
    if old.GetFPIDAsString() == "%s:%s" % (lib, name): return
    path = libdir or "/usr/share/kicad/footprints/%s.pretty" % lib
    new = pcbnew.FootprintLoad(path, name)
    new.SetFPID(pcbnew.LIB_ID(lib, name))
    new.SetReference(ref); new.SetValue(value); new.SetPath(old.GetPath())
    new.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(old.GetField(pcbnew.FIELD_T_DESCRIPTION).GetText())
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    b.Add(new)
    for p in new.Pads():
        n = (padmap or {}).get(p.GetNumber(), p.GetNumber())
        p.SetNet(nets.get(n) or nets.get(fallback_pad))
    b.Delete(old)
PRJ = F.rsplit("/", 1)[0] if "/" in F else "."
# J1: vertical Radiall R141.426.168 (12 x 12 mm body) on the holes of the old TE pattern
swap("J1", "sensor_hub", "BNC_Radiall_R141426168_Vertical", "R141426168", fallback_pad="2",
     libdir=PRJ + "/sensor_hub.pretty")
# J8: NTC only -> 2-pole (pins 1/2 of the 4-pole were never connected); new 1 = NTC+, 2 = NTC-
swap("J8", "TerminalBlock_WAGO", "TerminalBlock_WAGO_2601-1102_1x02_P3.50mm_Horizontal", "Wago-NTC",
     padmap={"1": "3", "2": "4"})
# J5/J6 (W4/W5 generic) and J9 (5 V in, internal lead) -> JST XH vertical, top entry
swap("J5", "Connector_JST", "JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", "JST-XH-GP16")
swap("J6", "Connector_JST", "JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", "JST-XH-GP17")
swap("J9", "Connector_JST", "JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", "JST-XH-5V")

# ── 3D models (vendor STEP files in kicad/3d/, not in git; see kicad/3d/README.md) ──
def model(ref, name, off, rot=(-90, 0, 90), lib=False):
    m = pcbnew.FP_3DMODEL(); m.m_Filename = (name if lib else "${KIPRJMOD}/3d/" + name)
    m.m_Offset = pcbnew.VECTOR3D(*off); m.m_Rotation = pcbnew.VECTOR3D(*rot); m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
    ms = FP(ref).Models(); ms.clear(); ms.push_back(m)
model("J8", "Wago_2601-1102.step", (4.56, 0.08, 0))
for r in ("J2", "J3", "J4"):
    model(r, "Wago_2601-1103.step", (8.06, 0.08, 0))
for r in ("J7", "J10"):
    model(r, "Wago_236-403.step", (13.1, 0, 0))
for r in ("K1", "K2"):
    model(r, "Omron_G2RL-14-E.step", (3.75, -12.2, 0))
for r in ("J5", "J6"):
    model(r, "${KICAD10_3DMODEL_DIR}/Connector_JST.3dshapes/JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical.step", (0, 0, 0), (0, 0, 0), True)
model("J9", "${KICAD10_3DMODEL_DIR}/Connector_JST.3dshapes/JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical.step", (0, 0, 0), (0, 0, 0), True)
FP("J1").Models().clear()          # no model for the vertical Radiall BNC (12 x 12 x ~22 mm)

# ── holes (no copper). M3 only on the SELV side, >= 8 mm + screw head from MAINS copper,
# and outside the bottom-side Pico WH outline (x 0.6..21.6) so standoffs fit.
HOLES_M3 = [(26.2, 3.6), (48.5, 3.6), (44.5, H - 3.6), (26.2, H - 3.6)]   # bottom pair follows H
for i, (x, y) in enumerate(HOLES_M3, 1):
    h = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3")
    h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    h.SetReference("H%d" % i); h.SetPosition(P(x, y)); h.SetBoardOnly(True); h.SetExcludedFromBOM(True); b.Add(h)
# light pipe for U6 (rotated 90): two M2 holes 6.5 mm above/below the sensor for a 3D-printed
# holder (v1 had three on r = 7 mm; the two-screw holder needs a 5 mm wide column instead of 19 mm)
LP = (41.2, 24.5)
for i, dy in ((5, -7.0), (6, 7.0)):
    h = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_2.2mm_M2")
    h.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_2.2mm_M2"))
    h.SetReference("H%d" % i); h.SetPosition(P(LP[0] - 0.3, LP[1] + dy)); h.SetBoardOnly(True); h.SetExcludedFromBOM(True); h.Reference().SetVisible(False); b.Add(h)

# ── placement helpers ──────────────────────────────────────────────────────
def side(f, bottom):
    if f.IsFlipped() != bottom:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)

def crt(f):
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    return c.BBox() if not c.IsEmpty() else f.GetBoundingBox(False)

def ctr(ref, rot, x, y, bottom=True):
    """courtyard centre at board (x, y); SMD defaults to the bottom side"""
    f = FP(ref); side(f, bottom); f.SetOrientationDegrees(rot)
    f.SetPosition(P(0, 0)); bb = crt(f)
    f.Move(pcbnew.VECTOR2I(P(x, y).x - bb.GetCenter().x, P(x, y).y - bb.GetCenter().y))

def at(ref, rot, x, y, bottom=False):
    """footprint origin (pad 1 / A1) at board (x, y)"""
    f = FP(ref); side(f, bottom); f.SetOrientationDegrees(rot); f.SetPosition(P(x, y))

# ── MAINS column (right) ────────────────────────────────────────────────────
# Relays rot 90: A1 (KX, KY), A2 (KX, KY-7.5); NC/COM/NO at x KX+15/20/25 on rows KY and KY-7.5
at("K1", 90, KX, K1Y)
at("K2", 90, KX, K2Y)
# J7 above K1, wire entry toward the top edge: pin 1 NO (KX+25), 2 COM (KX+20), 3 NC (KX+15)
at("J7", 180, KX + 25, K1Y - 7.5 - 8.33)
# J10 below K2, wire entry toward the bottom edge: pin 1 NC (KX+15), 2 COM, 3 NO (KX+25)
at("J10", 0, KX + 15, K2Y + 8.33)
# X2 snubber caps right of the relays: C19 pad 1 SNUB (top), pad 2 NO; C20 mirrored
CX = KX + 32.64
at("C19", 270, CX, 14.0)               # pad1 K1_SNUB (CX,14), pad2 K1_NO (CX,24)
at("C20", 90, CX, K2Y + 4.1)           # pad1 K2_SNUB (CX,43.5), pad2 K2_NO (CX,33.5)
# snubber resistors on the bottom, between terminal and relay, inside the MAINS zone
ctr("R19", 0, KX + 22.5, (K1Y - 7.5 + K1Y - 7.5 - 8.33) / 2 + 0.2)
ctr("R20", 0, KX + 22.5, (K2Y + K2Y + 8.33) / 2 - 0.2)

# relay drivers (bottom, SELV): a 5 mm column between the coil pads (x KX) and the SELV limit
DX = KX + 3.4
ctr("C10", 90, DX, K1Y - 9.4)                       # VSYS decoupling at the coils
ctr("D2", 90, DX, K1Y - 3.75)                       # across A2 (K1Y-7.5) / A1 (K1Y)
ctr("Q1", 90, DX, K1Y + 2.4); ctr("R8", 90, DX - 2.6, K1Y + 2.4)
ctr("D3", 90, DX, K2Y - 3.75)
ctr("Q3", 0, KX + 0.5, K2Y + 3.6); ctr("R18", 90, KX - 4.2, K2Y + 3.6)

# ── SELV, top side ──────────────────────────────────────────────────────────
# Pico WH on the BOTTOM (sockets on B.Cu), USB at the top edge, antenna end toward the
# bottom edge. Flipped: pins 1-20 on the right row (x 19.98), 21-40 on the left (x 2.2).
PICO = (21.48, 6.0)          # left row at x 3.7: leaves a 2.9 mm edge strip for the pin 21-25 escapes
at("U1", 180, PICO[0], PICO[1], bottom=True)
# The Pico WH sits ~11 mm below the board (8.5 mm socket + 2.5 mm header spacer), so the only
# real footprint on this board is the two 1x20 socket strips: courtyard = the strips. SMD parts
# under the module (bottom) and THT parts above it (top) are fine.
u1 = FP("U1")
GI = u1.GraphicalItems()
strips = 0
for g in [GI[i] for i in range(len(GI))]:          # deleting footprint items crashes pcbnew: re-layer
    if g.GetLayer() in (pcbnew.B_CrtYd, pcbnew.F_CrtYd):
        if g.GetBoundingBox().GetWidth() > MM(4): g.SetLayer(pcbnew.Dwgs_User)
        else: strips += 1
for x in ((PICO[0], PICO[0] - 17.78) if not strips else ()):
    s_ = pcbnew.PCB_SHAPE(u1, pcbnew.SHAPE_T_RECT)
    s_.SetStart(P(x - 1.52, PICO[1] - 1.52)); s_.SetEnd(P(x + 1.52, PICO[1] + 48.26 + 1.52))
    s_.SetLayer(pcbnew.B_CrtYd); s_.SetWidth(MM(0.05)); u1.Add(s_)
# left-edge Wago 2601-1103 over the Pico (wire entry -x), pads between the Pico pin rows
# front face 4.6 mm in from the edge so the body sits between the Pico socket rows
# (the socket tails at x 3.7 / 21.48 poke up through the top side)
for ref, y in (("J2", 3.0), ("J3", 16.2), ("J4", 29.4)):
    at(ref, 270, 10.5, y)
# top band: H1 | J9 (5 V) below it | J8 (NTC, wire entry up) | J5 (JST) below H2
at("J9", 90, 25.3, 12.9)                    # JST XH 2P, pads (25.3,12.9) (25.3,10.4)
at("J8", 180, 36.41, 5.89)                  # pads x 36.41 / 32.91
at("J5", 0, 42.5, 11.0)
at("HDR1", 0, 50.5, 47.0)                   # debug UART, below the K2 coil
# BNC (pH), pointing up
ctr("J1", 0, 29.9, 23.4, bottom=False)
# light sensor column right of the BNC (top side: U6 + C9 are the only top SMD parts)
ctr("U6", 90, LP[0], LP[1], bottom=False); ctr("C9", 90, LP[0] - 3.05, LP[1], bottom=False)
# bottom band: J11 spare-GPIO holes, J6 (JST) at the edge between H3 and H4
at("J11", 90, 24.8, 50.4)
at("J6", 0, 32.8, H - 4.2)

# ── SELV, bottom side SMD ───────────────────────────────────────────────────
# pH front-end below the BNC (top side above it stays empty: guard on both layers)
ctr("R1", 0, 29.9, 31.9); ctr("U4", 0, 34.6, 33.4); ctr("D1", 0, 29.9, 35.0); ctr("C2", 90, 37.6, 33.4)
ctr("R2", 90, 24.4, 33.8); ctr("R3", 90, 26.0, 33.8); ctr("C1", 90, 24.4, 37.4)
# ADC + NTC divider
ctr("U2", 0, 32.5, 39.6); ctr("C7", 90, 36.4, 39.6); ctr("C16", 90, 38.5, 39.6); ctr("NT1", 270, 32.5, 43.2)
ctr("R7", 90, 28.4, 39.8); ctr("C6", 90, 26.6, 39.8)
# LDO (VSYS -> 3V3_ANA) right of the BNC under the U6 column, between the M2 screw heads
ctr("U5", 0, 40.9, 24.6)
for ref, x, y in (("C14", 37.9, 20.9), ("C17", 39.9, 20.9), ("C8", 41.9, 20.9),
                  ("C15", 37.9, 28.3), ("C18", 39.9, 28.3), ("C12", 41.9, 28.3)):
    ctr(ref, 90, x, y)
# VSYS entry caps at J9, I2C + sensor pull-ups, PIR gate (under the Pico, between the rows)
ctr("C13", 90, 28.2, 9.6); ctr("C11", 90, 30.0, 9.6)
ctr("R10", 90, 18.6, 9.0); ctr("R11", 90, 18.6, 12.5)
ctr("R5", 90, 18.6, 5.5); ctr("R6", 90, 18.6, 21.5); ctr("R9", 90, 18.6, 34.0)
ctr("Q2", 90, 7.6, 35.0); ctr("R17", 90, 7.6, 31.0)

# terminal pin -> net (straight mains tracks): J7 1 NO, 2 COM, 3 NC; J10 1 NC, 2 COM, 3 NO
NETS = {n: b.FindNet(n) for n in ("/K1_NO", "/K1_COM", "/K1_NC", "/K2_NC", "/K2_COM", "/K2_NO")}
for ref, m in (("J7", {"1": "/K1_NO", "2": "/K1_COM", "3": "/K1_NC"}), ("J10", {"1": "/K2_NC", "2": "/K2_COM", "3": "/K2_NO"})):
    for pd in FP(ref).Pads():
        pd.SetNet(NETS[m[pd.GetNumber()]])

# ── rule areas ─────────────────────────────────────────────────────────────
def rule_area(name, x0, y0, x1, y1, no_pour=True, no_vias=True, no_tracks=False):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    z.SetDoNotAllowZoneFills(no_pour); z.SetDoNotAllowVias(no_vias); z.SetDoNotAllowTracks(no_tracks)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(P(x, y).x, P(x, y).y)
    b.Add(z)
rule_area("MAINS_keepout", KX + 11.0, 0, W, H)      # MAINS zone right of the slot: no pour, no vias
# Pico W antenna (pin-20 end, toward the bottom edge): no copper between the pin rows, both layers
rule_area("PicoW_antenna_keepout", PICO[0] - 16.78, PICO[1] + 38.0, PICO[0] - 1.0, H, no_tracks=True)

# ── silkscreen ─────────────────────────────────────────────────────────────
def silk(t, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS):
    s = pcbnew.PCB_TEXT(b); s.SetText(t); s.SetPosition(P(x, y)); s.SetLayer(layer)
    s.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); s.SetTextThickness(MM(size * 0.15))
    s.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: s.SetMirrored(True)
    b.Add(s)
for ref, t_, y in (("J2", "J2 W1 DS18B20", 9.5), ("J3", "J3 W2 DHT22", 22.7), ("J4", "J4 W3 PIR", 35.9)):
    silk(t_, 1.75, y, 0.8, 90)
    FP(ref).Reference().SetVisible(False)
silk("J8 NTC", 34.1, 14.6, 0.8); FP("J8").Reference().SetVisible(False)
silk("J7 W6 RELAY1", KX + 20, 16.2, 0.9); silk("J10 W7 RELAY2", KX + 20, K2Y + 2.0, 0.9)
for r_ in ("J7", "J10", "J1", "J6", "J9"): FP(r_).Reference().SetVisible(False)
silk("! 230 VAC max 5 A", KX + 20, (K1Y + K2Y - 7.5) / 2, 1.0, 0, pcbnew.B_SilkS)   # between the pin rows, bottom (top is under the relays)
silk("MAINS", CX, 28.7, 1.0, 90)
silk("J1 pH", 29.9, 31.4, 1.0); silk("J9 5V", 25.3, 6.7, 0.8); silk("J6 W5", 35.3, H - 7.3, 0.8)
silk("Sensor Hub V2.0c  2026-10", 9.0, H - 1.5, 0.8)
silk("Sensor Hub V2.0c compact  bottom", 12.0, H - 1.4, 0.8, 0, pcbnew.B_SilkS)

# reference fields: hide the hole refs, small refs for the dense bottom SMD
for f in b.GetFootprints():
    r = f.Reference()
    if f.GetReference()[0] == "H" and f.GetReference()[1:].isdigit():
        r.SetVisible(False)
    elif f.IsFlipped() and f.GetAttributes() & pcbnew.FP_SMD:
        # too dense for bottom silkscreen: keep the designators on B.Fab (assembly drawing)
        r.SetLayer(pcbnew.B_Fab); r.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); r.SetTextThickness(MM(0.12))
def ref_at(ref, x, y, rot=0, size=0.8):
    r = FP(ref).Reference(); r.SetPosition(P(x, y)); r.SetTextAngleDegrees(rot)
    r.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); r.SetTextThickness(MM(size * 0.15))
ref_at("K1", KX + 12.0, K1Y - 3.75, 90); ref_at("K2", KX + 12.0, K2Y - 3.75, 90)
ref_at("U6", LP[0], LP[1] - 4.3); ref_at("J11", 34.0, 45.3)
FP("U1").Reference().SetLayer(pcbnew.B_Fab)
# the Pico module outline on B.Silkscreen runs over its own socket pads: keep it on B.Fab
GI = FP("U1").GraphicalItems()
for g in [GI[i] for i in range(len(GI))]:
    if g.GetLayer() == pcbnew.B_SilkS: g.SetLayer(pcbnew.B_Fab)

b.Save(F)
print("saved")
