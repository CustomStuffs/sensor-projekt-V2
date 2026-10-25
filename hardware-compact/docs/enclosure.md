# Enclosure & Weatherproofing

---

## Primary Recommendation: Hammond 1554T2GYCL

| Attribute | Value |
|-----------|-------|
| Part number | 1554T2GYCL |
| External dimensions | 115 × 65 × 40 mm |
| Material | Polycarbonate (PC) |
| IP rating | **IP67** (1 m submersion) |
| Lid | Clear polycarbonate |
| Color | Light grey body |
| PCB standoffs | 4× M3 brass inserts, 3 mm height |
| Approx. CHF | 8–12 (Distrelec / Conrad) |
| Screws | 4× M3 × 10 mm stainless |

The clear lid lets you see the status LED without drilling.

**Alternative**: Bopla Euromas II EM 220 F (IP65, 122 × 72 × 55 mm, ABS, more depth for wiring).

---

## Cable Entries

| Entry | Part | IP rating | Cable dia. | Qty | Notes |
|-------|------|-----------|-----------|-----|-------|
| Sensor cables | Wiska ClikPlug M16 | IP68 | 4–8 mm | 5 | One per sensor port W1–W5 (J2–J4 Wago, J5/J6 JST) |
| NTC probe cable (J8) | Wiska ClikPlug M16 | IP68 | 4–8 mm | 1 | 2 wires (NTC) |
| EC probe cable | Wiska ClikPlug M16 | IP68 | 4–8 mm | 1 | To the EZO-EC isolated carrier inside the box; pass the cable through the gland before fitting the SMA plug, or use a panel-mount SMA bulkhead |
| USB-C power | Bulgin PX0441/B/4M00 | IP68 | Panel mount | 1 | 5V input feedthrough |
| pH BNC external | Amphenol 31-221-RFX | IP67 | Panel mount | 1 | External probe connector |
| Relay mains cables (W6, W7) | Wiska ClikPlug M20 | IP68 | 8–14 mm | 2 | 230 VAC load cables; compact board: W6 through the top wall, W7 through the bottom wall, both in the right-hand third, away from sensor glands |

**Mains wiring inside the enclosure**: keep 230 VAC load cables on the MAINS side of the box, tied down so a loose conductor cannot reach the SELV side of the PCB. Double-insulated cable (sheath stripped only as far as needed at W6/W7). If the enclosure has any metal parts (e.g. mounting plate), they must be earthed by the electrician.

**Enclosure size (compact board)**: the PCB is **82 × 60 mm**, populated on both sides. A box needs ≈ 90 × 68 mm inside, ≥ 25 mm clear above the board (BNC 22 mm, relays 15.7 mm) and ≥ 16 mm below it (Pico WH on sockets + USB plug). The Hammond 1554T2GYCL (115 × 65 × 40 mm outside) is too narrow inside on the 68 mm side — check its inner width before buying, otherwise use a 3D-printed enclosure (planned).

**Mains / SELV glands**: the mains cables now enter through the **top and bottom walls at the right-hand third** (J7 wire entry up, J10 wire entry down, x 57–75 mm). SELV cables enter through the left wall (W1–W3), the top wall at x 29–39 (J8 NTC) and from above (JST W4/W5, J9). Keep ≥ 15 mm between a mains gland and any SELV gland on the same wall and add an internal rib at x ≈ 52 mm (over the slot) so a loose mains conductor cannot reach the SELV side.

---

## PCB Envelope (for the enclosure design)

Coordinates: board mm from the top-left corner (top view), y pointing down. Heights from the vendor 3D models (`kicad/3d/`) or datasheets.

### Above the board (top side)

| Part | Where | Height |
|------|-------|--------|
| BNC J1 (pH) | centre (29.9, 23.4), 12 × 12 mm body, opening points **up** (Radiall R141.426.168) | ≈ 22 mm (tallest) |
| Relays K1/K2 | x 39.5–68.9, y 15.1–42.2 (lying across the board) | 15.7 mm |
| Wago 2601-1103 J2–J4 | left edge, x 4.6–20.2, y 0–39.3, wire entry ⇐ left wall | ≈ 15.1 mm |
| Wago 2601-1102 J8 (NTC) | top edge, x 29.8–39.4, wire entry ⇑ top wall | ≈ 15.1 mm |
| Wago 236-403 J7 / J10 (W6 / W7) | x 57–75, J7 at the top edge (entry ⇑), J10 2.7 mm from the bottom edge (entry ⇓) | 12.7 mm |
| X2 caps C19/C20 | right edge, x 75.4–82, y 12–45 | ≈ 12 mm (box 13 × 6 × 12, check the fitted part) |
| JST XH J5 (W4), J6 (W5), J9 (5 V) | J5 (42.5–47.5, 11), J6 (32.8–37.8, 55.8), J9 (25.3, 10.4–12.9); top entry | ≈ 9.8 mm + mating housing ≈ 3 mm |
| J11 holes, HDR1 | J11 y 46.0–52.2, x 23–44.4; HDR1 x 50.5, y 47.0–54.6 | HDR1 pins 8.5 mm |
| U6 + light pipe | U6 at (41.2, 24.5) | sensor 2.35 mm; rod to the lid |

### Below the board (bottom side)

| Part | Where | Depth below the board |
|------|-------|-----------------------|
| Pico WH on 2 × 1×20 sockets | x 2.1–23.1, y ≈ 4.6–55.6; micro-USB at the **top edge** (x ≈ 12.6, ≈ 3 mm inside the edge, the plug enters below the board) | 8.5 mm socket + 2.5 mm header spacer + 1 mm PCB + ≈ 2 mm parts ≈ **14 mm**; USB plug body below that line |
| SMD parts | everywhere on the SELV side | ≤ 2 mm |
| THT pin tails | everywhere | ≤ 2.5 mm (trim mains pins to ≤ 2 mm, see test_plan.md) |
| R19/R20 (MAINS snubber resistors) | x 66–71, y 14 / 43 | 0.6 mm — MAINS potential on the bottom: no metal standoff or SELV wiring under the right-hand third |

- **Board mounting**: 4× M3 holes H1–H4 at (26.2, 3.6), (48.5, 3.6), (44.5, 56.4), (26.2, 56.4) — all on the SELV side, between the Pico and the MAINS column. Standoffs on the bottom must be **≥ 15 mm** (Pico WH stack). Neither the left (Wago) edge nor the MAINS column has a hole: give the enclosure a **ledge under the left 3 mm and the right 3 mm of the board** (plastic, it touches only bare FR4 there) so pushing a wire into W1–W3 or W6/W7 does not lever the board on the standoffs. A plastic ledge under the MAINS column is fine; no metal there.
- **Wire entries**: W1–W3 left wall; J8 (NTC) top wall at x ≈ 34; W6 (J7) top wall at x ≈ 66, W7 (J10) bottom wall at x ≈ 66; W4, W5 and 5 V are JST plugs from above.
- **Light sensor window**: U6 (VEML7700) at (41.2, 24.5), rotated 90°. A light pipe (acrylic/PMMA rod, ≈ 5–6 mm) runs from just above U6 (≤ 0.5 mm gap) straight up to a window/hole in the lid. Its 3D-printed holder screws to the board through 2× M2 holes H5 (40.9, 17.5) and H6 (40.9, 31.5); the holder base needs a recess for U6 (2.35 mm high) and C9 (left of U6). Relays K1/K2 (15.7 mm) start 2.3 mm to the right of the holder — keep the holder ≤ 5 mm wide toward them or let it overhang above the relay tops. Seal the rod in the lid and keep it opaque around the sides.
- **Pico access**: the Pico is removable from below; BOOTSEL and the USB plug are on the bottom side — plan a removable bottom or leave the USB plug reachable through the top-wall gland area.

---

## BNC Panel Mount

The PCB uses a vertical PCB-mount BNC (Radiall R141.426.168, on a project footprint with the holes of the obsolete TE 1-1478035-0) in the middle of the SELV side for internal connection; it points up toward the lid. The external BNC on the enclosure wall is a separate panel-mount connector connected via a short RG174 coaxial pigtail (50–100 mm).

1. Drill a 10 mm hole in the enclosure wall at the BNC position
2. Insert panel-mount BNC (Amphenol 31-221-RFX), secure with lock nut and washer
3. Make a 75–100 mm RG174 pigtail with a BNC plug that mates with the PCB BNC J1. Alternative without J1: leave J1 unfitted and solder the pigtail into its holes (center conductor → square pad 1, braid → one of the four shield holes = VREF_MID)
4. Apply silicone sealant around the BNC nut on the outside

---

## Gore-Tex Vent Plug (mandatory for outdoor use)

**Part**: Wiska VMK 16 or equivalent IP67-rated vent plug.

**Why**: a fully sealed IP67 enclosure experiences pressure/temperature cycling outdoors. Without a vent, warm air inside the enclosure during the day creates condensation when it cools at night. The Gore-Tex membrane passes water vapor but not liquid water — preventing internal condensation without compromising weather protection.

Install one vent plug in the bottom face of the enclosure (lowest point for drainage if any moisture enters).

---

## Assembly Notes

1. Drill all holes using a step drill bit in polycarbonate — avoid twist drills (crack risk)
2. Install cable glands hand-tight, then 1/4 turn with pliers — do not overtighten
3. Apply silicone sealant (neutral cure, not acetic acid cure) around:
   - PCB standoff mounting screws
   - BNC lock nut
   - USB-C panel connector
4. Route sensor cables with a drip loop before entering cable glands (prevents water tracking)
5. Lid torque: finger-tight + 1/4 turn — overtightening cracks polycarbonate lid
6. Supplied gasket is replaceable; check condition annually if unit is in direct rain exposure
7. Label cable glands with UV-stable vinyl labels or permanent marker (sensor type)

---

## Mounting

Mount on a stake, post, or bracket using M3/M4 stainless bolts through the enclosure wall or base. Avoid mounting flat against a wall — leave at least 10 mm air gap behind for heat dissipation.

Orientation: BNC connector side toward the nearest sheltered location (garden wall, planter edge) to protect the pH probe connection from direct rain impact.
