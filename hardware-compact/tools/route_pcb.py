"""Routing for sensor_hub.kicad_pcb.  usage: route_pcb.py pre|post <dsn> <ses> [board]
stage 'pre'  : clear tracks, hand-route MAINS + snubbers + NODE_A, add temp keepout, export DSN
stage 'post' : import SES, remove temp keepout, add GND / GND_ANA / guard zones, fill, save"""
import sys, pcbnew

F = sys.argv[4] if len(sys.argv) > 4 else "hardware-compact/kicad/sensor_hub.kicad_pcb"
DSN, SES = sys.argv[2], sys.argv[3]
stage = sys.argv[1]
b = pcbnew.LoadBoard(F)
MM = pcbnew.FromMM
OX = OY = 40.0
P = lambda x, y: pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))

def FP(ref):
    for f in b.GetFootprints():
        if f.GetReference() == ref: return f
    raise KeyError(ref)

def pad(ref, num, near=None):
    """pad position in board coords; for duplicated pad numbers pick the one nearest `near`"""
    ps = [p for p in FP(ref).Pads() if p.GetNumber() == num]
    xy = [(pcbnew.ToMM(p.GetPosition().x) - OX, pcbnew.ToMM(p.GetPosition().y) - OY) for p in ps]
    if near: xy.sort(key=lambda q: (q[0] - near[0]) ** 2 + (q[1] - near[1]) ** 2)
    return xy[0]

def net(name): return b.FindNet(name)

def track(pts, netname, w, layer=pcbnew.F_Cu, locked=True):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1))
        t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net(netname)); t.SetLocked(locked); b.Add(t)

def poly_zone(name, netname, layer, pts, prio, clearance=0.3, keepout=False, tracks_ok=False):
    z = pcbnew.ZONE(b); z.SetZoneName(name); z.SetLayer(pcbnew.F_Cu if layer is None else layer)
    if keepout:
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(not tracks_ok); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    else:
        z.SetNet(net(netname)); z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(clearance)); z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.4)); z.SetThermalReliefSpokeWidth(MM(0.5))
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts: ch.Append(P(x, y).x, P(x, y).y)
    ch.SetClosed(True)
    o = pcbnew.SHAPE_POLY_SET(); o.AddOutline(ch); o.thisown = False; z.SetOutline(o)   # zone owns it
    b.Add(z)
    return z

def rectpts(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

def zones():
    return [b.Zones()[i] for i in range(len(b.Zones()))] if not isinstance(b.Zones(), tuple) else list(b.Zones())

if stage == "pre":
    TR = b.Tracks()
    for t in [TR[i] for i in range(len(TR))]: b.Delete(t)
    for z in zones():
        if z.GetZoneName().startswith(("TEMP_", "GND", "GUARD")): b.Delete(z)

    # geometry from place_pcb.py (compact board)
    W = pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetWidth()); H = pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetHeight())
    KX = pad("K1", "A1")[0]
    # ── MAINS: straight vertical 3 mm tracks terminal -> relay, both relay pin rows ──
    # K1: J7 rows (far, near) above, relay rows K1Y-7.5 (near) and K1Y (far)
    # K2: relay rows K2Y-7.5 (far) and K2Y (near), J10 rows below
    # The link to the far relay row stops 0.6 mm short of the pad centre so the K1/K2
    # copper keeps >= 4 mm (the round track end would otherwise reach past the pad).
    for K, J, cols in (("K1", "J7", (("12", "3", "/K1_NC"), ("11", "2", "/K1_COM"), ("14", "1", "/K1_NO"))),
                       ("K2", "J10", (("12", "1", "/K2_NC"), ("11", "2", "/K2_COM"), ("14", "3", "/K2_NO")))):
        for kp, jp, n in cols:
            ks = sorted(q[1] for q in [pad(K, kp, (0, -100)), pad(K, kp, (0, 100))])
            x = pad(K, kp)[0]
            js = sorted(q[1] for q in [pad(J, jp, (x, -100)), pad(J, jp, (x, 100))])
            if K == "K1":
                track([(x, js[0]), (x, ks[1] - 0.6)], n, 3.0)
            else:
                track([(x, ks[0] + 0.6), (x, js[1])], n, 3.0)
    # snubbers: C19/C20 right of the relays (top), R19/R20 on the bottom between relay and terminal
    for K, R, C in (("K1", "R19", "C19"), ("K2", "R20", "C20")):
        com, nn, snub = "/%s_COM" % K, "/%s_NO" % K, "/%s_SNUB" % K
        r1, r2 = pad(R, "1"), pad(R, "2")                          # 1 = COM, 2 = SNUB
        kcom = pad(K, "11", r1)                                     # nearest relay COM pad
        track([r1, (kcom[0], r1[1] + (1.0 if kcom[1] > r1[1] else -1.0)), kcom], com, 0.8, pcbnew.B_Cu)
        c_snub, c_no = pad(C, "1"), pad(C, "2")
        track([r2, (c_snub[0] - 2.0, r2[1]), c_snub], snub, 0.8, pcbnew.B_Cu)
        kno = pad(K, "14", c_no)                                    # nearest relay NO pad
        track([kno, c_no], nn, 1.0)

    # ── NODE_A (bottom): R1 -> U4 +IN and D1 common node, inside the guard pour ──
    r1, d1, u4 = pad("R1", "2"), pad("D1", "3"), pad("U4", "3")
    knee = (r1[0] + 0.55, u4[1])
    track([r1, knee, u4], "/NODE_A", 0.25, pcbnew.B_Cu)
    track([knee, (knee[0], d1[1] - 0.45), d1], "/NODE_A", 0.25, pcbnew.B_Cu)

    # ── 3V3_ANA: leave U2 pin 8 thin (0.5 mm pitch) to C7 ────────────────────
    u2 = pad("U2", "8"); c7 = [q for q in FP("C7").Pads() if q.GetNetname() == "/3V3_ANA"][0]
    c7 = (pcbnew.ToMM(c7.GetPosition().x) - OX, pcbnew.ToMM(c7.GetPosition().y) - OY)
    track([u2, (c7[0], u2[1]), c7], "/3V3_ANA", 0.25, pcbnew.B_Cu)

    # ── a net Freerouting cannot finish on this dense board ─────────────────────
    # UART_TX (Pico pin 1 -> HDR1 pin 1): along the top edge, then down the SELV strip just
    # inside the 8 mm limit (x 51.2, under the relay coil ends) to HDR1 (F.Cu).
    p1, h1 = pad("U1", "1"), pad("HDR1", "1")
    track([p1, (p1[0], 0.9), (51.2, 0.9), (51.2, h1[1] - 1.2), h1], "/UART_TX", 0.25, pcbnew.F_Cu)

    # ── guard pour on F.Cu needs its own connection to PH_BUF (U4 pin 4 is on B.Cu) ──
    u4p4 = pad("U4", "4"); gv = (u4p4[0], u4p4[1] - 1.3)
    track([u4p4, gv], "/PH_BUF", 0.25, pcbnew.B_Cu)
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(*gv)); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4))
    v.SetNet(net("/PH_BUF")); v.SetLocked(True); b.Add(v)

    # ── temporary track keepout for the autorouter: everything >= 8 mm from MAINS copper ──
    poly_zone("TEMP_MAINS", None, None, rectpts(KX + 15 - 1.5 - 8.0 - 0.1, 0, W, H), 0, keepout=True)

    pcbnew.ExportSpecctraDSN(b, DSN)
    b.Save(F)
    print("pre done")

elif stage == "post":
    # SES import leaves pcbnew's SWIG wrappers unusable for the rest of the process,
    # so only import + save here and do the rest in a fresh interpreter ('finish')
    ok = pcbnew.ImportSpecctraSES(b, SES)
    print("SES import:", ok)
    b.Save(F)
    import subprocess
    sys.exit(subprocess.call([sys.executable, __file__, "finish", DSN, SES, F]))

elif stage == "fixclear":
    # Freerouting rounds geometry and now and then lands a few µm under a clearance. Take
    # those violations from a kicad-cli JSON DRC report (argv[2]) and make the offending
    # tracks 0.01 mm narrower (never below 0.2 mm); the routing itself does not change.
    import json, re
    rep = json.load(open(DSN))
    uuids = set()
    for v in rep.get("violations", []):
        m = re.search(r"clearance ([\d.]+) mm; actual ([\d.]+) mm", v.get("description", ""))
        if v.get("type") != "clearance" or not m or float(m.group(1)) - float(m.group(2)) > 0.01:
            continue
        uuids |= {it["uuid"] for it in v.get("items", []) if it.get("description", "").startswith("Track")}
    TR = b.Tracks(); n = 0
    for t in [TR[i] for i in range(len(TR))]:
        if t.m_Uuid.AsString() in uuids and t.GetWidth() >= MM(0.21):
            t.SetWidth(t.GetWidth() - MM(0.01)); n += 1
    if n:
        pcbnew.ZONE_FILLER(b).Fill(zones()); b.Save(F)
    print("fixclear: narrowed %d track(s)" % n)

else:  # finish
    TR = b.Tracks()                                # before any zone access: that breaks TRACKS wrappers
    for t in [TR[i] for i in range(len(TR))]:
        if t.GetClass() == "PCB_TRACK" and t.GetWidth() < MM(0.2): t.SetWidth(MM(0.2))
    # Freerouting leaves vias/stubs that connect on one side only: strip them (signal nets only;
    # vias on pour nets are stitching). Repeat until nothing more dangles.
    POUR = {"/GND", "/GND_ANA", "/PH_BUF"}
    tol = MM(0.01)
    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads(): pads.setdefault(p.GetNetname(), []).append(p)
    removed = 0
    while True:
        TR = b.Tracks(); items = [TR[i] for i in range(len(TR))]
        segs = [x for x in items if x.GetClass() == "PCB_TRACK"]
        vias = [x for x in items if x.GetClass() == "PCB_VIA"]
        def hit(pt, n, layer, skip):
            if any(p.IsOnLayer(layer) and p.HitTest(pt, tol) for p in pads.get(n, [])): return True
            if any(v is not skip and v.GetNetname() == n and v.HitTest(pt, tol) for v in vias): return True
            return any(s is not skip and s.GetNetname() == n and s.GetLayer() == layer and s.HitTest(pt, tol) for s in segs)
        dead = [v for v in vias if v.GetNetname() not in POUR and not v.IsLocked()
                and not all(hit(v.GetPosition(), v.GetNetname(), L, v) for L in (pcbnew.F_Cu, pcbnew.B_Cu))]
        dead += [s for s in segs if s.GetNetname() not in POUR and not s.IsLocked()
                 and not all(hit(pt, s.GetNetname(), s.GetLayer(), s) for pt in (s.GetStart(), s.GetEnd()))]
        if not dead: break
        for x in dead: b.Delete(x)
        removed += len(dead)
    print("removed dangling vias/stubs:", removed)

    for z in zones():
        if z.GetZoneName().startswith(("TEMP_", "GND", "GUARD")): b.Delete(z)   # rerunnable
    W = pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetWidth()); H = pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetHeight())
    KX = pad("K1", "A1")[0]
    selv = rectpts(0.3, 0.3, KX + 15 - 1.5 - 8.0 - 0.1, H - 0.3)   # GND: SELV side only, 8 mm off MAINS
    ana_b = rectpts(22.3, 16.3, 44.0, 43.2)       # bottom: LDO, pH front-end, ADC, NTC divider
    ana_t = rectpts(22.3, 16.3, 37.4, 43.2)       # top: under the BNC / front-end (U6 column stays GND)
    guard = rectpts(27.4, 30.75, 37.2, 36.9)      # around R1 / D1 / U4 (+ NODE_A), both layers
    for L in (pcbnew.F_Cu, pcbnew.B_Cu):
        poly_zone("GND", "/GND", L, selv, 0)
        poly_zone("GND_ANA", "/GND_ANA", L, ana_t if L == pcbnew.F_Cu else ana_b, 1)
        poly_zone("GUARD_PH", "/PH_BUF", L, guard, 2, clearance=0.3)
    filler = pcbnew.ZONE_FILLER(b)
    filler.Fill(zones())

    # Stitching vias: wherever GND (or GND_ANA) is poured on BOTH layers with room for a
    # 0.8/0.4 mm via + clearance, drop one on a grid. Ties the top GND_ANA under the BNC to
    # the bottom one (it has no pads of its own) and removes islands / starved thermals.
    def fills(netname, layer):
        u = pcbnew.SHAPE_POLY_SET()
        for z in zones():
            if not z.GetIsRuleArea() and z.GetNetname() == netname and z.GetLayer() == layer:
                u.BooleanAdd(pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(layer)))
        u.Deflate(MM(0.4 + 0.35), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
        return u
    TR = b.Tracks()
    have = [TR[i].GetPosition() for i in range(len(TR)) if TR[i].GetClass() == "PCB_VIA"]
    near = lambda p: any(abs(q.x - p.x) < MM(1.5) and abs(q.y - p.y) < MM(1.5) for q in have)
    nst = 0
    for netname, (x0, y0, x1, y1), pitch in (("/GND_ANA", (22.3, 16.3, 37.4, 43.2), 3.0),
                                             ("/GND", (0.3, 0.3, KX + 5.4, H - 0.3), 4.0)):
        fF, fB = fills(netname, pcbnew.F_Cu), fills(netname, pcbnew.B_Cu)
        y = y0 + pitch / 2
        while y < y1:
            x = x0 + pitch / 2
            while x < x1:
                p = P(x, y)
                if fF.Contains(p) and fB.Contains(p) and not near(p):
                    v = pcbnew.PCB_VIA(b); v.SetPosition(p); v.SetWidth(MM(0.8)); v.SetDrill(MM(0.4))
                    v.SetNet(net(netname)); b.Add(v); nst += 1
                x += pitch
            y += pitch
    filler.Fill(zones())
    print("stitching vias:", nst)

    # Exposed guard on B.Cu (NODE_A side, the front-end is on the bottom): solder mask absorbs moisture and leaks, bare
    # (ENIG) guard copper does not. Opening = guard fill shrunk by 0.1 mm, so the mask
    # still covers the clearance gaps, NODE_A and every foreign pad/track.
    DR = b.Drawings()
    for d in [DR[i] for i in range(len(DR))]:
        if d.GetLayer() in (pcbnew.F_Mask, pcbnew.B_Mask): b.Delete(d)
    for z in zones():
        if z.GetZoneName() == "GUARD_PH" and z.GetLayer() == pcbnew.B_Cu:
            fill = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(pcbnew.B_Cu))
            fill.Deflate(MM(0.1), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.005))
            silk = pcbnew.SHAPE_POLY_SET()                 # keep mask under footprint silkscreen
            for f in b.GetFootprints():
                GI = f.GraphicalItems()
                texts = [t for t in (f.Reference(), f.Value()) if t.IsVisible()]
                for g in [GI[i] for i in range(len(GI))] + texts:
                    if g.GetLayer() == pcbnew.B_SilkS:
                        g.TransformShapeToPolygon(silk, pcbnew.B_SilkS, MM(0.15), MM(0.005), pcbnew.ERROR_OUTSIDE)
            fill.BooleanSubtract(silk)
            fill.Simplify()
            for i in range(fill.OutlineCount()):
                one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(fill.Outline(i))
                for h in range(fill.HoleCount(i)): one.AddHole(fill.Hole(i, h))
                one.thisown = False
                s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_POLY); s.SetPolyShape(one)
                s.SetFilled(True); s.SetWidth(0); s.SetLayer(pcbnew.B_Mask); b.Add(s)
            print("guard mask openings:", fill.OutlineCount())
    b.Save(F)
    print("post done")
