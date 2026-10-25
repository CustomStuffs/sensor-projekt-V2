# Compact Board — Feasibility + Floorplan (Oct 2026)

Goal: same circuit as v1 (`../../hardware/`, 100 × 100 mm = 10 000 mm²) on ≤ 50 % of the area,
without relaxing the 230 VAC separation, the pH front-end rules or the "parts must be in stock" rule.

**Result: 82.0 × 60.0 mm = 4 920 mm² = 49.2 % of v1**, 2-layer, parts on both sides.

---

## 1. Area budget of the big parts

| Block | Size (courtyard) | Notes |
|-------|------------------|-------|
| Relay G2RL-1-E (×2) | 29.4 × 13.1 each | coil pins at one end, contact rows 15 / 20 / 25 mm away. Kept (see §3) |
| Wago 236-403 mains terminal (×2) | 18.4 × 15.1 each | kept, mains-rated |
| X2 snubber cap (×2) | 13.6 × 6.6 each | 10 mm pitch box, no SMD X2 at 100 nF |
| 8 mm MAINS ↔ SELV separation | 8 mm band on every MAINS edge facing SELV, both layers | the relay coil end overlaps this band |
| Pico WH on sockets | 23 × 54 | on the **bottom** — its top-side footprint is only the two socket rows |
| BNC Radiall R141.426.168 (vertical) | 12 × 12 body, 14.3 × 14.3 courtyard | v1 used the 25 × 15 right-angle TE courtyard |
| SELV terminals | 5 × Wago 2601-1103 (13.1 × 15.6) + 2601-1104 (16.6 × 15.6) + 2601-1102 (9.6 × 15.6) in v1 | ≈ 1 430 mm² of top side in v1 |
| VEML7700 + light-pipe holder | v1: 3 M2 holes on r = 7 mm → ≈ 19 × 17 | |
| J11 (2 × 8 holes), HDR1 (1 × 4) | 21.4 × 6.2, 3.6 × 11.3 | |

### Why the MAINS block is a 30 mm wide column

The relay is turned so its **length runs across the board** (coil end left = SELV, contacts right =
MAINS). Its three contact columns (NC / COM / NO at 5 mm pitch) then line up exactly with the
5 mm pins of a 236-403 placed *above* (K1) or *below* (K2) the relay, so every mains track is a
**straight 3 mm vertical run** relay → terminal. The two channels stack vertically with the
terminals at the top and bottom edges:

```
 KX = coil pads     KX+15/20/25 = NC/COM/NO          (all x in board mm, KX = 46.07)
      |             |    |    |
      |          [  J7  236-403  ]   wire entry ↑ top edge        y 0 … 15.1
   ┌──●──────────────●────●────●──┐  K1 (contacts on 2 rows)  ┌C19┐ y 15.1 … 28.2
   │  ●   slot ║     ●    ●    ●  │                           └───┘
   └──────────────────────────────┘  ≥ 4 mm K1 ↔ K2 copper
   ┌──●──────────────●────●────●──┐  K2                       ┌C20┐ y 29.1 … 42.2
   │  ●        ║     ●    ●    ●  │                           └───┘
   └──────────────────────────────┘
                 [  J10 236-403  ]   wire entry ↓ bottom edge     y 42.2 … 57.3
   SELV ≤ x 51.57 | slot x 54.1–56.1 | MAINS copper ≥ x 59.57
```

- MAINS copper starts at x = KX + 13.5 (left edge of the 3 mm NC tracks) → SELV copper must end at
  x ≤ KX + 5.5 = 51.57 on both layers. The coil pads (x = KX) and the drivers sit in that strip.
- Height of the column = J7 (15.1) + relay (13.1) + 4 mm K1↔K2 + relay + J10 (15.1) ≈ 57.3 mm →
  sets the board height (57.3 → 60.0 mm: 2.7 mm were added below the Pico so the spare-GPIO
  tracks from the pin-21…34 row get a channel past the antenna keep-out; at 57.5 mm Freerouting
  left 1–5 nets open).
- Width of the MAINS part (slot to right edge) ≈ 26 mm; the 8 mm band is mostly under the relay
  coil ends, so it costs little extra area.
- The alternative — both channels side by side at the bottom edge with the terminals below the
  relays — was estimated at ≈ 47 × 51 mm for the same parts (terminal pins at 5 mm cannot line up
  with the relay rows, so the tracks have to go around the rows, plus the snubber caps), i.e.
  ≈ 700 mm² more than the column (incl. its 8 mm band).

### SELV side (x 0 … 51.6)

```
  x=0          x≈22                       x≈51.6
  ┌───────────┬──(H1)──┬──────┬──(H2)──┐
  │ J2 W1  ⇐  │  J9 5V │ J8   │ J5 W4  │   top: Wago 2601 J2–J4 over the Pico (wire entry ⇐ left edge)
  │ J3 W2  ⇐  │ ┌─────┐│ NTC⇑ │ U6 ◎   │        J8 wire entry ⇑ top edge, J5/J6/J9 JST XH (top entry)
  │ J4 W3  ⇐  │ │ BNC │  LDO*│ light  │        BNC J1 points up; U6 under the light pipe (H5/H6)
  │ (Pico WH  │ └─────┘      │ pipe   │   bottom (*): pH front-end + guard, ADS1115, NTC divider,
  │  on the   │ R1 D1 U4 *guard*     │        LDO, relay drivers, pull-ups (under the Pico)
  │  bottom,  │ U2 ADC *     │        │
  │  antenna ↓│ J11 spare GPIO (2×8)  │ HDR1
  │ keep-out  │ (H4) J6 W5 (H3)       │
  └───────────┴───────────────────────┘
```

- **Pico WH on the bottom** (sockets on B.Cu, USB at the top edge, antenna end toward the bottom
  edge, i.e. toward a board edge and not toward the MAINS column on the right). The module
  hangs ≈ 11 mm below the board (8.5 mm socket + 2.5 mm header spacer), so the top side above it
  carries the three Wago terminals and the bottom side under it carries SMD pull-ups. Its antenna
  keep-out (no copper, both layers, x 4.7–20.5, y 44.0–60.0 = from 38 mm past pin 1 as in v1) is kept.
- The Pico rows are at x 3.7 and 21.48 (a 2.9 mm strip outside the left row carries the escapes
  of pins 21–25, which sit next to the antenna keep-out). The Wago bodies sit 4.6 mm in from the
  left edge so they stand *between* the socket rows (the socket tails poke through the top side).
- **Bottom side = all SMD except U6/C9** (they must see the light pipe from the lid). The
  pH front-end is on the bottom next to the BNC centre pin, with the guard pour on both layers and
  the *bottom* guard exposed (NODE_A side). The top side above the front-end is empty.

## 2. 4-layer?

Not needed. The binding constraints are mechanical (terminal/relay footprints, 8 mm separation on
both layers, the socketed Pico) — inner layers would add routing room but no area. JLCPCB 4-layer
would roughly double the bare-board price for no size gain.

## 3. Part changes vs v1 (stock checked 2026-10-25, JLCPCB/LCSC parts API; Mouser.ch blocks scripted access, not checked)

| Ref | v1 | Compact | Why | Stock evidence |
|-----|----|---------|-----|----------------|
| J5, J6 (W4, W5 generic GP16/GP17) | Wago 2601-1103 push-in, 13.1 × 15.6 | **JST XH B3B-XH-A** vertical, 2.5 mm, 11 × 6.8 | −60 % area, no edge needed (top entry). Trade-off: crimped JST XHP-3 housing on the cable instead of bare wire (pre-crimped leads or a crimp tool) | LCSC **C144394**, 102 324 pcs, active |
| J9 (5 V in) | Wago 2601-1102 | **JST XH B2B-XH-A** vertical, 3 A | internal lead from the panel USB-C/Bulgin connector — a crimped lead is fine there | LCSC **C158012**, 425 887 pcs, active |
| J8 (NTC) | Wago 2601-1104 (4-pole, pins 1–2 unconnected) | **Wago 2601-1102** (2-pole): 1 = NTC+, 2 = NTC− | the two dead poles go; same push-in family | LCSC **C7509568**, 8 230 pcs (already used for J9 in v1) |
| J1 footprint | TE 1-1478035-0 right-angle pattern (25 × 15 courtyard) | project footprint `sensor_hub:BNC_Radiall_R141426168_Vertical` — same holes, 14.3 × 14.3 courtyard | the fitted part is the vertical Radiall anyway | part unchanged (C3174843, pre-order at JLC as in v1) |
| H5–H7 light-pipe holes | 3 × M2 on r = 7 mm | **2 × M2** (H5, H6) 7 mm above/below U6; H7 retired | 5 mm wide column instead of 19 × 17 mm; a two-screw holder keyed on the U6/C9 recess | — |
| H1–H4 | M3 in the four corners | M3 at (26.2, 3.6), (48.5, 3.6), (44.5, 56.4), (26.2, 56.4) | corners are taken by the Pico (bottom) and the MAINS column; all four are ≥ 8 mm + screw head from MAINS copper. The MAINS column and the left Wago column are cantilevered → enclosure ledges under the left and right board edges (see enclosure.md) | — |

Kept on purpose:

- **Relays: Omron G2RL-1-E DC5** (C1524515, 388 pcs at JLC). A slimmer reinforced relay (e.g. a
  5 mm "slim" relay) would not shrink the board: the column width is set by the 236-403 terminal
  (18.4 mm courtyard) and the column height by terminal + relay + terminal. Not worth a new,
  unverified footprint on the safety-critical part.
- **Mains terminals: Wago 236-403** (C3820233, 233 pcs). A smaller mains-rated push-in would need
  its own footprint check; the 5 mm pitch is what makes the straight 3 mm tracks work.
- W1–W3 (DS18B20, DHT22, PIR) stay Wago 2601-1103 push-in for bare field wires
  (C7472698 — 0 pcs at JLC today, pre-order, same situation as v1; buy at Mouser/Distrelec for hand
  soldering). Checked and rejected: Phoenix PTSM 0,5/3-2,5-V THR 1770966 (C5443579: 1 pc in stock),
  Wago 2601-3103 vertical (0 pcs).

## 4. What could make it smaller still (and why it was not done)

- Board height: the MAINS column needs 57.3 mm (two 236-403 + two G2RL + 4 mm); the last 2.7 mm
  are a routing channel (see above). Only a
  smaller mains terminal or putting both terminals on one edge would cut it.
- Width: ~22 mm of the 82 mm is the Pico column (the module is 21 mm wide); the middle 30 mm is
  BNC + LDO/light pipe; the last 30 mm is the MAINS column. Dropping the J11 breakout or the
  light-pipe holder would save maybe 4 mm of height in the middle, not enough to shorten the
  MAINS column.

## 5. Result: DRC / ERC (2026-10-25)

- `kicad-cli pcb drc` (errors + warnings): **0 errors**, 0 unconnected items, 9 warnings — all waived:
  - 6 × `silk_edge_clearance`: the G2RL relay outlines cross the isolation slot (Edge.Cuts) and
    the J7/J8 terminal outlines touch the board edge (edge-mounted terminals). Silkscreen only;
    JLC clips it.
  - 2 × `silk_over_copper`: the pin-1 marker polygons of the J3/J4 Wago footprints sit on a Pico
    socket pad (the Wagos stand between the socket rows). Clipped by the mask opening.
  - 1 × `lib_footprint_mismatch` on U1: its courtyard is replaced by the two socket strips on
    purpose (the module hangs 11 mm below the board).
- Independent check (pcbnew script, polygons per layer incl. all non-MAINS holes): minimum
  MAINS → SELV distance **8.22 mm on F.Cu, 8.60 mm on B.Cu** (straight-line clearance; creepage
  along the surface is ≥ that, the slot only lengthens it). Bottom side right of the SELV limit:
  only R19/R20 (MAINS nets).
- `kicad-cli sch erc`: 1 error, the same as v1 — `pin_to_pin` Pico GND ↔ AGND (both "power
  output", tied on purpose; documented in schematic.md).
- Routing: Freerouting 2.4.1 routes everything except, depending on the footprint order in the
  file, 1–4 of the spare-GPIO nets around the Pico. `autoroute.sh` therefore tries several pass
  counts and falls back to the reviewed session `kicad/sensor_hub_routed.ses` (valid only for the
  current placement — after moving parts, rerun with `NO_SES_FALLBACK=1` and fix open nets).
  Hand-routed: MAINS columns, snubbers, NODE_A, 3V3_ANA at U2, the guard via, UART_TX.

## 6. Unverified / to check before ordering

- Bottom-side rotations in `fab/cpl_jlc*.csv` (kicad-jlcpcb-tools convention, not checked in
  JLC's preview) and all THT rotations for `--full`.
- JLC double-sided SMD assembly: 2 parts on top (U6, C9) + 37 on the bottom. Double-sided PCBA
  needs a second setup and stencil side (JLC charges the setup fee per side — roughly a few
  USD to ~25 USD per side on Standard PCBA at the time of writing; not quoted). Cheaper option:
  order bottom-only assembly and hand-solder U6 + C9 (move them out of `bom_jlc.csv`).
- The Radiall BNC footprint holes are copied from the TE pattern (as in v1) — test-fit. No 3D
  model for J1, so renders show the BNC as bare pads.
- Wago J2–J4 bodies stand between the Pico socket rows with ≈ 0.1 mm (left row) and ≈ 0.5 mm (right row) to the socket pads:
  print 1:1 and test-fit with the real socket.
- The 236-403 and 2601 3D model offsets for the new rotations were not checked against the
  real parts (renders only).
- Stock: JLC/LCSC numbers from the JLCPCB parts API on 2026-10-25. Mouser.ch blocks scripted
  access, so Mouser stock was not checked; Wago 2601-1103 and the Radiall BNC are 0 pcs at JLC
  (same as v1 — buy at Mouser/Distrelec and hand-solder).
