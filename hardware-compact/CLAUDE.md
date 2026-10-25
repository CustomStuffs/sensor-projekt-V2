# Hardware Agent — Compact Board

> **Scope: `hardware-compact/` only.** This is the compact (82 × 60 mm, both sides populated)
> variant of the board in `../hardware/` (100 × 100 mm). Same circuit; do not modify `../hardware/`
> from here. Floorplan, part changes and their stock evidence: `docs/compact_plan.md`.

PCB design for the Pico W sensor hub. This subproject owns all electrical design. No firmware or server code here.

## What's in this folder

| Path | Purpose |
|------|---------|
| `docs/compact_plan.md` | Why the board looks like this: area budget, floorplan, part changes vs v1 with stock evidence |
| `docs/schematic.md` | **Source of truth** for all electrical connections (ASCII schematic + netlist table) |
| `docs/bom.csv` | Bill of materials — part numbers, quantities, CHF prices, LCSC numbers |
| `docs/pcb_guidelines.md` | Layout rules: analog zone, relay clearance, ground plane, both-side placement |
| `docs/enclosure.md` | Enclosure, cable glands, vent plug, PCB envelope (heights above and below the board, wire entries, light-pipe window) |
| `docs/footprints.md` | Footprint + 3D model per part |
| `docs/test_plan.md` | Per-board QC. Every board passes it before mains use |
| `kicad/sensor_hub.*` | KiCad 10 project — generated/maintained by `tools/` (see KiCad Note) |
| `kicad/3d/` | Vendor STEP models (not in git; download list in `kicad/3d/README.md`) |
| `tools/` | Schematic wiring, placement, routing and JLCPCB export scripts (they read/write only inside `hardware-compact/`) |
| `kicad/sensor_hub_routed.ses` | Reviewed Freerouting session for the current placement (fallback of `autoroute.sh`) |
| `fab/` | JLCPCB order files: `gerbers.zip`, `bom_jlc.csv`, `cpl_jlc.csv` (SMD, both sides); `bom_jlc_full.csv`, `cpl_jlc_full.csv` (SMD + THT, `--full`) — regenerate with `tools/jlc_export.py` |

## Key Design Constraints

### Two relays (hard minimum)
- The board **must** carry two independent on-board SPDT relays (K1 + K2).
- Drivers: GP10 → K1, GP15 → K2. Each has its own BC817 + 1N4148 flyback.

### Board sides
- **Top:** all THT parts except the Pico sockets (relays, Wago/JST terminals, BNC, X2 caps, J11, HDR1) plus U6 (VEML7700) and C9 under the light pipe.
- **Bottom:** the Pico WH on two 1×20 sockets (USB at the top edge, antenna end toward the bottom edge) and every other SMD part, incl. the pH front-end, ADC, LDO, relay drivers and the snubber resistors R19/R20.
- The Pico hangs ≈ 11 mm below the board (8.5 mm socket + 2.5 mm header spacer): SMD parts under it and THT parts above it are fine. Its courtyard is only the two socket strips (set in `place_pcb.py`, so KiCad flags `lib_footprint_mismatch` on U1 — expected).
- Pico W antenna keep-out: no copper on either layer between the pin rows at the pin-20 end (x 4.7–20.5, y 44.0–60.0).

### Analog zone (middle, under the BNC, bottom side)
- No GND / GND_ANA pour under AD8603, the 10 MΩ input resistor (R1) and BAV99 — instead a guard pour `GUARD_PH` on both layers, net PH_BUF (AD8603 output), priority above GND_ANA. The top side above it carries no parts.
- AD8603 is a plain unity-gain follower (IN– tied to OUT); no resistor from VREF to IN–
- NODE_A (R1 → AD8603 IN+ / BAV99) is hand-routed on B.Cu inside the guard.
- The **bottom** guard copper (NODE_A side) is exposed (B.Mask opening = guard fill shrunk 0.1 mm, minus silkscreen). NODE_A and all foreign copper stay masked. Keep the area flux-free (IPA clean)
- Single-point AGND/DGND join: net tie NT1 below the ADS1115, on the GND_ANA/GND pour boundary
- Separate 3V3_ANA from the AP2112K LDO (fed from VSYS)
- Reference designators: `docs/schematic.md` → "Reference Designators (master list)" is authoritative

### Relay zone / MAINS zone (right column, 230 VAC)
- Relay contacts are rated for 230 VAC, 5 A per channel (covers ≤ 48 V DC too)
- Relays: Omron G2RL-1-E DC5 — reinforced coil–contact insulation; never substitute a basic-insulation relay (e.g. Songle SRD)
- Relays turned 90°: coil pads at x = KX (SELV), contact columns NC / COM / NO at KX+15 / +20 / +25. J7 (W6) above K1, wire entry top edge; J10 (W7) below K2, wire entry bottom edge. Every mains track is a straight 3 mm vertical run.
- **8 mm creepage and clearance** between any mains net and any SELV net, both layers; enforced by the `MAINS` netclass DRC rules in `kicad/sensor_hub.kicad_dru`. SELV copper ends at x ≤ KX + 5.5 (51.57 mm).
- 2 mm routed isolation slot under both relay bodies between coil and contact pins, continued through the K1/K2 gap along the MAINS/SELV boundary (x 54.1–56.1, y 13–46)
- No pour, vias or SELV traces in the MAINS zone (either side); mains traces 3.0 mm
- Snubbers: X2 caps C19/C20 (top, right of the relays) and 1206 R19/R20 (bottom, between relay and terminal)
- Terminal pin order: W6 (J7) 1 = NO, 2 = COM, 3 = NC; W7 (J10) 1 = NC, 2 = COM, 3 = NO
- 1N4148 flyback diode directly at each relay's coil pads; relay coils driven from VSYS (5V), not 3V3
- No M3 mounting hole within 8 mm + screw head of MAINS copper (H1–H4 are all on the SELV side)

### BNC connector
- Vertical Radiall R141.426.168 on the project footprint `sensor_hub:BNC_Radiall_R141426168_Vertical` (holes of the old TE 1-1478035-0 pattern, 12 × 12 mm body). Check availability of any connector before putting it in the design.
- 10 MΩ input resistor + BAV99 ESD protection before op-amp
- BNC shield connects to VREF (1.65V virtual mid-rail), NOT to GND

### Terminals, light sensor, EC
- W1–W3 (DS18B20, DHT22, PIR): Wago 2601-1103 push-in on the left edge, above the Pico. J8 (NTC): Wago 2601-1102 (1 = NTC+, 2 = NTC−) at the top edge. W4/W5 (J5/J6) and J9 (5 V in): JST XH vertical (crimped leads). W6/W7: Wago 236-403. No screw terminals.
- U6 (VEML7700) sits under a light pipe at (41.2, 24.5) mm, rotated 90°, with two M2 holder holes H5/H6 7 mm above/below it. Keep that column free of tall parts.
- EC: off-board Atlas EZO-EC on its isolated carrier, on I2C0 via the J11 holes (1 = GP4 SDA, 2 = GP5 SCL, 14 = 3V3, 15 = GND). GP13/GP14 unused.

### General
- 2-layer FR4, 1.6 mm, ENIG finish
- 100 nF decoupling at every IC VCC pin; 10 µF bulk at VSYS entry, AP2112K output, ADS1115 VDD
- **Every new part must be active and in stock** (JLCPCB/LCSC or Mouser.ch) before it goes into the design; record LCSC number + distributor in `docs/bom.csv`

## KiCad Note

The `kicad/` files are KiCad 10 format and are generated/maintained by the scripts in `tools/`, with `docs/schematic.md` as the source of truth for connections. Change the scripts and rerun them rather than hand-editing; close the board in KiCad first, the scripts overwrite the file.

## Scripts (`tools/`, run from the repo root)

- `wire_sch.py` — net labels / no-connects on every schematic pin, connector footprints/values (J1, J5, J6, J8 → 2-pole, J9). Idempotent (one-line wires/labels are removed before the multi-line pattern runs; the v1 copy swallowed everything up to `sheet_instances` on a rerun).
- `place_pcb.py` — outline (W × H at the top of the file), holes H1–H6, isolation slot, rule areas, footprint swaps, two-sided placement (`ctr(..., bottom=True)` is the default for SMD), Pico courtyard = socket strips, silkscreen, 3D model links. Idempotent; recreates all zones, leaves tracks alone.
- `route_pcb.py` + `autoroute.sh` — hand-routed MAINS (straight 3 mm columns), snubbers, NODE_A (B.Cu), 3V3_ANA at U2, guard via, UART_TX (top edge → x 51.2 → HDR1); Freerouting for the rest (tries pass counts 100/120/80/150/60; if a signal net stays open it falls back to the checked-in `kicad/sensor_hub_routed.ses`, valid only for the current placement — set `NO_SES_FALLBACK=1` after moving parts); dangling-via cleanup, `fixclear`, GND / GND_ANA / guard pours, exposed-guard mask opening on B.Mask. Java 25 + Freerouting 2.4.1 are cached in `~/.cache/sensor-hub-tools`.
- `jlc_export.py` — JLCPCB order files in `fab/`. SMD parts on both sides (Layer Top/Bottom, bottom rotation mirrored as in kicad-jlcpcb-tools: 180 − angle + package offset) → JLC double-sided assembly. `--full` adds the THT parts (`LCSC_THT`, keyed by footprint). Bottom-side and THT rotations are NOT verified — check every part in JLC's placement preview.
- pcbnew (KiCad 10.0.x) Python quirks: iterate `b.Tracks()` / `b.Drawings()` by index and test items with `GetClass()`; use `b.Delete()`, not `b.Remove()`; give a `SHAPE_POLY_SET` to `ZONE.SetOutline()` with `thisown = False`; do nothing but save after `ImportSpecctraSES`; deleting a footprint's own graphic items crashes (re-layer them instead); a flipped footprint's `SetOrientationDegrees` is mirrored (the Pico uses 180° on the bottom to keep pin 1 at the USB end).
