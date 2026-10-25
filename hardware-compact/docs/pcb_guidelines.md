# PCB Layout Guidelines — Compact Board

Board: **82.0 × 60.0 mm** (4 920 mm² = 49 % of the 100 × 100 mm v1 in `../../hardware/`), 2-layer FR4 1.6 mm, ENIG finish, 1 oz copper both layers, **parts on both sides**. Floorplan reasoning and part changes: `compact_plan.md`.

**Design rules live in the project:** net classes in `kicad/sensor_hub.kicad_pro` (Default 0.25/0.15, Power 0.5, VSYS 0.8, MAINS 3.0 mm tracks) and custom rules in `kicad/sensor_hub.kicad_dru` (MAINS ↔ SELV 8 mm clearance + creepage + hole clearance, MAINS K1 ↔ K2 4 mm, same channel 1.5 mm) — unchanged from v1. Rule areas on the board: `MAINS_keepout` (x ≥ 57.07, no pour, no vias, both layers), `PicoW_antenna_keepout` (no pour, no tracks, no vias; x 4.7–20.5, y 44.0–60.0 between the Pico pin rows). Pours: `GND` (SELV side, both layers, x ≤ 51.47), `GND_ANA` (analog block, bottom x 22.3–44.0 / top x 22.3–37.4, y 16.3–43.2), `GUARD_PH` (PH_BUF, x 27.4–37.2, y 30.75–36.9, both layers), stitching vias on GND/GND_ANA where both layers are poured.

**Design decision (Sep 2026): relay contacts are rated for 230 VAC mains.** The board is split into a **SELV side** (everything low-voltage, including the pH and NTC probes that sit in water) and a **MAINS zone** (relay contacts, snubbers, W6/W7). The two are separated by **reinforced insulation** — on both layers, which matters more now that the bottom side is populated.

**Hard requirements:**
- Two on-board relays (K1 + K2) with reinforced coil-to-contact insulation (Omron G2RL-1-E)
- **8 mm creepage and clearance** between any mains copper and any SELV copper, on both layers
- Routed isolation slot between the MAINS zone and the SELV side
- Guard pour on the pH high-Z node (NODE_A), driven by the AD8603 output
- RC snubbers on both relay contact sets (COM–NO), X2 capacitors
- Both relay contacts use mains-rated Wago connectors in the MAINS zone (W6 = RELAY1, W7 = RELAY2), physically separated from the sensor ports
- No SELV part, track, pour or via in the MAINS zone on **either** side

---

## Zone Map

```
  x=0          22                         51.6 |54-56| 57                     82
  ┌────────────┬──(H1)──────────────(H2)──┬────┬─────┬──[ J7 W6 ⇑ ]──────────┐ y=0
  │ J2 W1 ⇐    │ J9  │ J8 NTC ⇑ │ J5 W4  │    │     │ NC   COM   NO         │
  │            │ 5V  │ (LDO, b) │        │ K1 coil  │═══ K1 contacts ═══ C19│
  │ J3 W2 ⇐    │ ┌────────┐ U6◎ │ D2 Q1  │  ●  │slot │  ●     ●     ●       │
  │            │ │ BNC J1 │ C9  │ (b)    │  ●  │  ║  │  ●     ●     ●       │ 230 VAC
  │ J4 W3 ⇐    │ └────────┘ (H5,H6)      │ K2 coil  │═══ K2 contacts ═══ C20│
  │  over the  │ R1 D1 U4 guard (b)      │  ●  │  ║  │  ●     ●     ●       │
  │  Pico (b)  │ U2 ADC, NTC (b)  D3 Q3  │  ●  │     │  ●     ●     ●       │
  │ antenna    │ [ J11 2×8 spare GPIO ]  │HDR1│     │                       │
  │ keep-out   │ (H4)  [J6 W5]   (H3)    │    │     │  [ J10 W7 ⇓ ]         │
  └────────────┴─────────────────────────┴────┴─────┴───────────────────────┘ y=60
   (b) = bottom side            SELV ≤ x 51.57 │ slot │ MAINS copper ≥ x 59.57
```

Schematic only, not to scale — `kicad/sensor_hub.kicad_pcb` is the reference (placement comes from `tools/place_pcb.py`). Coordinates are board mm from the top-left corner, y pointing down.

The relays are turned 90°: coil pads at x = KX = 46.07 on the SELV side, the contact columns NC / COM / NO at x 61.07 / 66.07 / 71.07 in the MAINS zone, with the 2 mm slot (x 54.07–56.07, y 13–46) under both relay bodies. J7 sits above K1 and J10 below K2 with the same 5 mm column pitch, so every mains track is one straight 3 mm vertical run.

### Which side

| Side | Parts |
|------|-------|
| Top | K1, K2, J7, J10, C19, C20 (MAINS); J1 BNC, J2–J4 Wago, J5/J6/J9 JST, J8 Wago, J11 holes, HDR1; **U6 + C9** (light sensor, must face the lid) |
| Bottom | U1 Pico WH on two 1×20 sockets; all other SMD: pH front-end, ADS1115, LDO, NTC divider, relay drivers, pull-ups, Q2/R17, decoupling, NT1; **R19/R20** (MAINS snubber resistors, inside the MAINS zone) |

The bottom-side Pico module hangs ≈ 11 mm below the board. SMD parts under it and THT parts above it are allowed; its courtyard is only the two socket strips. The top-side Wagos J2–J4 stand between the socket rows (front face 4.6 mm in from the edge; Pico rows at x 3.7 / 21.48) because the socket tails poke through the top.

---

## Analog Zone Rules + Guard Ring

1. **No GND pour under the pH front-end**: under AD8603, R1 (10 MΩ), D1 (BAV99) and the NODE_A trace there is no GND/GND_ANA pour on either layer — the guard pour below takes its place. No digital signal routing in this area.

2. **Guard pour on NODE_A (mandatory)** — zone `GUARD_PH`, net PH_BUF, both layers, x 27.4–37.2 / y 30.75–36.9, priority above GND_ANA. The front-end (R1, D1, U4, C2) is on the **bottom**; the top side above it carries no parts:
   - NODE_A (R1 → AD8603 IN+ and D1) is hand-routed short on B.Cu and sits inside the guard with 0.3 mm clearance.
   - The guard is driven **only** by AD8603 OUT (PH_BUF, unity-gain buffered). The top-layer guard is stitched to PH_BUF with one via 1.3 mm from U4 pin 4.
   - Do **not** connect the guard to GND or any other net.
   - **Bottom-side** guard copper (the NODE_A side) is **exposed** (B.Mask opening = guard fill shrunk 0.1 mm, minus footprint silkscreen, generated by `route_pcb.py`): solder mask absorbs moisture, bare ENIG does not. NODE_A and all other copper stay masked. Clean flux off this area after assembly (IPA).
   - Purpose: potential difference ≈ 0 → surface leakage from nearby 3V3_ANA/GND_ANA copper ends on the guard, not on NODE_A. Outdoors an unguarded 10 GΩ surface path to 3V3 would already mean ≈ 1 pH of drift.

3. **VREF filter**: place C1 (100 nF on VREF_MID) directly at the divider midpoint node, not at the op-amp pin.

4. **Ground plane**: GND_ANA pour on both layers over the analog block under/below the BNC (see Zone Map), GND pour on the rest of the SELV side. The two meet at a single point: net tie NT1 (bottom, below the ADS1115, on the pour boundary at y 43.2). Stitching vias tie top and bottom of each pour together (the top GND_ANA has no pads of its own).

5. **BNC connector**: vertical Radiall R141.426.168 on the project footprint `sensor_hub:BNC_Radiall_R141426168_Vertical` (holes of the TE 1-1478035-0 pattern), centre (29.9, 23.4), 12 × 12 mm body, ~22 mm tall, opening points up. It no longer needs a board edge (pigtail to the panel BNC). Courtyard 14.3 × 14.3 mm.

6. **AP2112K (U5)**: bottom, right of the BNC (under the U6 column) inside the GND_ANA pour, caps C14/C17/C8 (in) and C15/C18/C12 (out) above/below it. Input from VSYS (5 V) — a 3.3 V LDO cannot regulate from 3V3_DIG.

---

## Digital Zone Rules

7. **Pico WH on sockets, bottom side**: U1 uses `Module:RaspberryPi_Pico_Common_THT` (2 × 20 THT, 1 mm drill) flipped to the bottom, two 1×20 female headers (8.5 mm), so a Pico WH plugs in from below and can be swapped. USB at the top edge, antenna end (pin 20/21) toward the bottom edge, away from the MAINS column; no copper pour, tracks or vias under the antenna area on either layer. The Pico's own components face away from the board.

7a. **J11 spare-GPIO breakout**: 2×8 holes at 2.54 mm (no part fitted) in the bottom band, carrying GP4–GP7, GP18–GP22, GP26–GP28, RUN, 3V3_DIG and 2× GND. Keep traces short; GP26–28 are ADC-capable (0–3.3 V only). SELV side only.

8. **ADS1115**: place at the analog/digital boundary. AGND pad connects to GND_ANA; VDD connects to 3V3_ANA; SDA/SCL to GND_DIG. 100 nF decoupling within 0.5 mm of VDD pin.

9. **EC front-end**: removed from the board (LMP91200 EOL). EC comes from an off-board Atlas EZO-EC on its isolated carrier, on I2C0 via J11 holes 1/2 (GP4/GP5); keep them free.

10. **VEML7700 (U6) + light pipe**: U6 (top, rotated 90°) at (41.2, 24.5) between the BNC and K1, so a light pipe (acrylic rod) can run straight up to a window in the lid. Two M2 holes (H5 at y 17.5, H6 at y 31.5, x 40.9) take a 3D-printed light-pipe holder; M2 screws from below into the print (or M2 heat-set inserts) — the bottom LDO caps stay clear of the screw heads. Keep the column free of tall parts. C9 (100 nF) directly left of U6. I2C address fixed at 0x10.

11. **I2C pullups**: R10 and R11 (4.7 kΩ) sit on the bottom next to the Pico W GP2/GP3 pins, not at the sensor end.

---

## Relay Zone Rules (230 VAC mains, two relays + EMC snubbers)

The insulation between MAINS and SELV must be **reinforced** because the SELV side connects to probes immersed in water and to touchable sensor wiring. Figures below follow IEC 60664-1 for 250 V, pollution degree 3 (outdoor enclosure, condensation possible), FR4 material group IIIa, overvoltage category II/III.

12. **Relays (K1 + K2)**: Omron G2RL-1-E (5 V coil, 16 A, 5 kVAC coil–contact, reinforced), rotated 90° in the right column so each relay's **coil pins sit on the SELV side (x 46.07) and its contact pins sit in the MAINS zone (x 61–71)**. Do not substitute a relay with only basic coil–contact insulation (e.g. Songle SRD series).

13. **SELV ↔ MAINS separation (reinforced)**:
    - **≥ 8.0 mm creepage** (along the board surface) and **≥ 8.0 mm clearance** (through air) between any mains net (K1/K2 COM, NO, NC, snubber nodes, W6/W7 pins) and any SELV net (coil, VSYS, GND, logic, sensors) — on **both** layers.
    - Measure from pad/trace edge to pad/trace edge, including THT pads on the opposite layer.
    - Use a KiCad **netclass `MAINS`** with a custom DRC rule (8 mm clearance to all other netclasses) so the DRC enforces this automatically.

14. **Isolation slot**: one **2 mm wide slot** (Edge.Cuts, x 54.07–56.07, y 13.0–46.0) under both relay bodies between coil and contact pins and through the K1/K2 gap along the MAINS/SELV boundary. The board bridges above and below it (13 mm / 14 mm) carry the terminals. A slot ≥ 1.5 mm wide counts as an air gap for creepage at pollution degree 3. The slot does not replace the 8 mm — it adds margin.

15. **MAINS zone keepout**:
    - No GND pour, no copper pour of any kind, and no vias on either layer in the MAINS zone, except the mains traces themselves.
    - No SELV trace may enter or cross under the MAINS zone on any layer.
    - No mounting hole with a metal screw inside or within 8 mm of the MAINS zone. H1–H4 are all on the SELV side, ≥ 8 mm + screw-head radius from MAINS copper; the MAINS column is supported by an enclosure ledge, see `enclosure.md`.
    - Bottom side: only MAINS parts (R19/R20, the THT pins and the mains tracks' pads) in the MAINS zone.
    - Silkscreen a hatched border and a ⚠ 230 V warning symbol around the MAINS zone.

16. **Between the two mains channels**: ≥ 4 mm between K1 circuit copper and K2 circuit copper (they may be fed from different circuits or phases). Between COM, NO and NC of the same relay (functional insulation, 230 V across an open contact): ≥ 3 mm wherever the relay footprint allows.

17. **Flyback diodes**: D2 / D3 (1N4148W, bottom) directly beside the K1 / K2 coil pads, in the 5 mm SELV strip between the coil pads and the SELV limit. Cathode toward VSYS.

18. **Drivers**: Q1 / Q3 (BC817, bottom) next to the K1 / K2 coil pins; base resistors R8 / R18 (1 kΩ) beside them. G2RL coil draws ≈ 80 mA at 5 V — within BC817 rating.

19. **Contact EMC snubbers (mandatory)**:
    - R19 (100 Ω, 1206) + C19 (100 nF **X2** film, 275 VAC) in series across K1 COM–NO
    - R20 (100 Ω, 1206) + C20 (100 nF **X2** film, 275 VAC) in series across K2 COM–NO
    - C19/C20 stand at the right board edge next to the relays (top); R19/R20 sit on the **bottom** between relay and terminal (COM link 0.8 mm, SNUB link 0.8 mm on B.Cu, NO link 1.0 mm on F.Cu) — entirely inside the MAINS zone.
    - Purpose: suppress arcing and EMI when switching inductive loads (pumps, solenoids, valves).
    - Note: at 230 V / 50 Hz a 100 nF snubber passes ≈ 7 mA with the contact **open**. This can make LED lamps glow or small contactor coils hum, and the NO terminal is never truly dead while COM is live. For such loads, leave R19/C19 (or R20/C20) unpopulated. Always isolate the supply before working on the load.

20. **Contact connectors**: W6 (K1) and W7 (K2) are 3-pole, mains-rated, THT PCB terminals for up to 2.5 mm² wire (Wago 236-403, 24 A IEC / 300 V 15 A UL). J7 sits at the **top edge** above K1 (wire entry up), J10 at the **bottom edge** below K2 (wire entry down), both in the right-hand MAINS column (x 57–75). The nearest SELV terminal on the same wall is J8 (top edge, x 29–39) / J6 (bottom edge, x 29–40), ≥ 17 mm away. Pin order: **W6 (J7) 1 = NO, 2 = COM, 3 = NC; W7 (J10) 1 = NC, 2 = COM, 3 = NO** (same as v1).

21. **External protection**: each relay channel must be protected upstream by a fuse or MCB rated ≤ 6 A (installation side, done by the electrician). The board traces are sized for 5 A continuous.

---

## Power Entry

22. J9 (VSYS + GND, JST XH 2-pin, top entry) below H1, on the SELV side. VSYS is a 0.8 mm track (netclass VSYS) to the Pico VSYS pin, the LDO and both relay coils. 10 µF + 100 nF (C13/C11) on the bottom directly at J9.

23. AP2112K input/output both need 10 µF + 100 nF. Place caps within 2 mm of IC pads.

---

## Trace Widths

Widths as set in the project (netclass default width; board minimum 0.2 mm, clearance 0.15 mm):

| Net type | Netclass | Width |
|----------|----------|-------|
| Signal (logic, I2C, 1-Wire) | Default | 0.25 mm (0.24 mm where `fixclear` trimmed a Freerouting track) |
| Power (3V3_DIG, 3V3_ANA, GND) | Power | 0.5 mm (0.25 mm for the short hand-routed link U2 pin 8 → C7, 0.5 mm pitch) |
| VSYS | VSYS | 0.8 mm |
| Relay contacts / mains (COM, NO, NC → W6/W7) | MAINS | **3.0 mm** (5 A continuous, 1 oz, ≈ 10 °C rise) |
| Snubber branch (R19/C19, R20/C20) | MAINS | 0.8–1.0 mm (hand-routed). 5 A main path: 3 mm on 1 oz ≈ 10 °C rise (IPC-2221 needs ≈ 2 mm for 5 A / 10 °C) |
| pH analog (NODE_A) | Default | 0.25 mm inside the guard pour |

Mains traces: one straight 8–10 mm run per contact (relay pin column → Wago pin column, 5 mm pitch, 2 mm gap between adjacent 3 mm tracks). The link from the near to the far relay pin row stops 0.6 mm short of the far pad centre so K1 and K2 copper keep ≥ 4 mm.

---

## Silkscreen

All labels are generated by `tools/place_pcb.py`:

- Left-edge Wagos, rotated next to each terminal: `J2 W1 DS18B20`, `J3 W2 DHT22`, `J4 W3 PIR` (reference fields hidden). `J8 NTC` under J8. JST J5/J6/J9 keep their reference + value (`JST-XH-GP16`, `JST-XH-GP17`, `JST-XH-5V`).
- Mains: `W6 RELAY1` / `W7 RELAY2` next to the terminals, `! 230 VAC max 5 A` between the relays, `MAINS` between C19 and C20.
- BNC: `PH`. Board name: `Sensor Hub V2.0c  2026-10` (top), `Sensor Hub V2.0c compact  bottom` (bottom).
- Not done yet: hatched border + ⚠ symbol around the MAINS zone; NC/COM/NO labels on the tracks (no room beside the terminals — the pin order is in this document and in schematic.md).

---

## Manufacturing Checklist (before ordering)

- [ ] DRC passes with 0 errors (including the `MAINS` netclass 8 mm rule) — `hardware-compact/tools/autoroute.sh` prints the summary; expected warnings are listed in `compact_plan.md` → DRC
- [ ] Minimum trace/space ≥ 0.2 mm / 0.15 mm
- [ ] Minimum via drill ≥ 0.3 mm
- [ ] BNC, relay and Wago footprints match physical parts (print 1:1 and test-fit)
- [ ] ≥ 8 mm creepage and clearance between MAINS zone and SELV copper, both layers
- [ ] 2 mm isolation slot under each relay and along the MAINS/SELV boundary (in Edge.Cuts)
- [ ] No pour, vias or SELV traces inside the MAINS zone
- [ ] Mains traces ≥ 3.0 mm wide
- [ ] Guard pour present on both layers, connected only to AD8603 OUT (PH_BUF), top side exposed
- [ ] Snubbers (R19/C19 and R20/C20) placed close to relay contacts; C19/C20 are X2 rated
- [ ] Sensor ports W1–W5, J8, J9 on the SELV side; W6/W7 inside the MAINS zone
- [ ] 4× M3 mounting holes H1–H4 (3.2 mm, no copper) on the SELV side, none within 8 mm + screw head of MAINS copper
- [ ] 2× M2 light-pipe holder holes H5/H6 above/below U6 (2.2 mm, no copper)
- [ ] Nothing SELV on the bottom side inside the MAINS zone (only R19/R20 + mains THT pins)
- [ ] Order files regenerated: `python3 hardware-compact/tools/jlc_export.py` → `fab/gerbers.zip` (all layers incl. paste + drill), `fab/bom_jlc.csv`, `fab/cpl_jlc.csv`
- [ ] Part orientation checked in the JLCPCB placement preview for **both** sides (U2, U4, U5, U6, D1–D3, Q1–Q3, R19/R20) — bottom rotations are unverified
- [ ] Mains side reviewed by the electrician before first power-up
