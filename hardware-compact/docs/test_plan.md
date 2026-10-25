# Board Test & Quality Control Plan — Compact Board

Same tests as v1; changed for the compact board: the pH front-end and most SMD parts are on the **bottom**, the Pico WH plugs in from below, J8 is 2-pole (NTC on pins 1–2), W4/W5/J9 are JST XH.

Every board goes through this plan before it is used, and it is repeated after any rework.
Order matters: **never connect 230 VAC before steps 1–4 have passed**, and never power the
board before the unpowered checks (step 2) have passed.

Electrical reference: `schematic.md`. Layout and mains rules: `pcb_guidelines.md`.

---

## 0. Equipment

| Item | Used for | Required |
|------|----------|----------|
| Multimeter (resistance, DC V, DC mA) | Steps 2, 5, 6 | yes |
| Bench power supply 5 V with current limit (or USB power meter on a USB-C → J9 lead) | Step 5 first power-up | yes |
| Magnifier / loupe (≥ 5×) or USB microscope | Steps 1, 3, 4 | yes |
| Isopropyl alcohol (IPA ≥ 99 %) + brush | Cleaning, guard area | yes |
| Insulation tester 500 V DC (Megger type) | Step 4.3 | yes — borrow one or have the electrician do 4.3 |
| Hipot tester 3 kV AC | Step 4.4 | optional, electrician / lab only |
| Test sensors: DS18B20, DHT22, PIR, float switch, 10 kΩ resistor, 10 kΩ NTC, pH buffers 4 / 7 / 10 | Step 6 | yes |
| Laptop with `mpremote`, Pico WH with MicroPython 1.28+ | Step 6 | yes |

Write the board serial number (marker on the silkscreen) on the record sheet (section 9) before starting.

---

## 1. Incoming inspection (bare board from JLCPCB)

Under the magnifier, both sides:

- [ ] No scratches through solder mask, no exposed copper outside the intended openings
- [ ] Guard area around R1 / D1 / U4 (**bottom side**, below the BNC): the exposed guard copper is clean ENIG, no flux residue, no solder splash
- [ ] Isolation slots between relay coil and contact pins and along the MAINS/SELV boundary are fully routed (light passes through), no copper or burrs in the slot
- [ ] SMD parts present and oriented on **both** sides: bottom U2 (MSOP-10), U4, U5, D1, Q1, Q2, Q3, D2, D3, R19, R20; top U6, C9 — pin 1 matches the silkscreen dot
- [ ] Bottom side, MAINS third (right of the slot): nothing but R19/R20, the mains tracks and THT pads; no solder balls
- [ ] No solder bridges on U2 (0.5 mm pitch) — check every pin pair
- [ ] VEML7700 (U6) window clean, not covered with flux
- [ ] No tombstoned or missing passives (compare against `fab/cpl_jlc.csv`)

Fail → reject or rework before going on.

---

## 2. Unpowered resistance checks (no Pico fitted)

Multimeter on resistance. Values with capacitors on the net creep up while you measure; read after ~2 s.

| # | Between | Expect | Fail if |
|---|---------|--------|---------|
| 2.1 | J9 pin 1 (VSYS) – J9 pin 2 (GND) | > 1 kΩ, rising | < 100 Ω (short) |
| 2.2 | 3V3_ANA (U5 out / C15) – GND_ANA | > 1 kΩ, rising | < 100 Ω |
| 2.3 | 3V3_DIG (Pico pin 36 socket) – GND | > 1 kΩ | < 100 Ω |
| 2.4 | GND – GND_ANA (across NT1) | < 1 Ω | open |
| 2.5 | BNC shield (J1 shell) – GND_ANA | 50–100 kΩ (R3 100k ∥ R2 100k + unpowered 3V3_ANA) | < 1 kΩ or open |
| 2.6 | Each W6/W7 pin (J7, J10 all 6 pins) – GND | open (OL) | any reading |
| 2.7 | Each W6/W7 pin – VSYS | open (OL) | any reading |
| 2.8 | K1 COM – K1 NC (J7 pin 2 – pin 3) | < 1 Ω (relay at rest) | open |
| 2.9 | K1 COM – K1 NO (J7 pin 2 – pin 1) | open on DC (snubber R + X2 cap) | < 1 MΩ steady |
| 2.10 | K2 COM – NC (J10 pin 2 – pin 1) / COM – NO (pin 2 – pin 3) | as 2.8 / 2.9 | |

---

## 3. THT assembly check (hand-soldered or JLC full assembly)

- [ ] Every THT joint: full fillet, wetted on both pad and pin, no cold/grainy joints, no bridges
- [ ] Relays K1/K2 seated flat, all 8 pins soldered, part number G2RL-1-E **DC5** (not DC12/DC24, not a look-alike)
- [ ] X2 caps C19/C20: marking says **X2** and **275 VAC** (or higher)
- [ ] Wago 236-403 (W6/W7) seated, all 6 pins soldered each
- [ ] Wago 2601 J2–J4 (left edge) and J8 (top edge): wire entry faces the board edge; J2–J4 sit flat between the Pico socket rows (no contact with the socket solder tails)
- [ ] JST XH J5, J6, J9: latch side as on the silkscreen, seated flat
- [ ] BNC J1 (Radiall R141.426.168, vertical): all 4 posts and the centre pin soldered; body sits flat
- [ ] Pico sockets U1 (**bottom side**, soldered on top): straight, all 40 pins soldered; solder J2–J4 first, then the sockets
- [ ] **Mains side:** pin ends trimmed to ≤ 2 mm on the bottom, no wire clippings or solder balls anywhere on the board (shake and blow off), slots clear
- [ ] Board cleaned with IPA, especially the guard area and the MAINS zone; let dry ≥ 30 min

Repeat step 2 after THT assembly (rows 2.1–2.10).

---

## 4. Mains safety (before any 230 VAC connection)

### 4.1 Visual creepage check
- [ ] Nothing (solder, flux, debris, strands) bridges the 8 mm gap between the MAINS zone and any SELV copper, on both sides
- [ ] Isolation slots empty

### 4.2 Relay contact function at low voltage
Done in step 6.3 with the multimeter only — **no mains yet**.

### 4.3 Insulation resistance (500 V DC)
Short all 6 W6/W7 pins together (MAINS side). Short J9 pin 1 + pin 2 + BNC shell together (SELV side). Pico **removed**, nothing else connected.

| Test | Expect | Fail if |
|------|--------|---------|
| MAINS (all W6/W7 pins) ↔ SELV, 500 V DC, 60 s | ≥ 100 MΩ (new board is typically > 1 GΩ) | < 10 MΩ |

If a reading is low: clean with IPA, dry, retest. Still low → board is not used on mains.

### 4.4 Dielectric strength (hipot) — optional
Reinforced insulation MAINS ↔ SELV, 3 kV AC for 60 s, no breakdown. Only with proper equipment and training (electrician / test lab). Recommended for at least one board per batch.

### 4.5 Who connects mains
Work on fixed 230 V installations must be done by a qualified, authorised installer (in Switzerland: NIV). The load side needs an upstream fuse/MCB **≤ 6 A per channel** and an RCD (FI 30 mA). The enclosure must keep the 230 V cables on the MAINS side (see `enclosure.md`).

---

## 5. First power-up (current-limited)

### 5.1 Without Pico
Bench supply **5.0 V, current limit 50 mA**, into J9 (pin 1 +, pin 2 –).

| # | Measure | Expect | Fail if |
|---|---------|--------|---------|
| 5.1.1 | Supply current | < 5 mA (LDO + ADS1115 + AD8603 + divider) | > 20 mA or current limit hit |
| 5.1.2 | 3V3_ANA (C15) – GND_ANA | 3.25–3.35 V | outside |
| 5.1.3 | VREF_MID (C1 / BNC shell) – GND_ANA | 1.60–1.70 V | outside |
| 5.1.4 | Nothing gets warm (finger test after 1 min: U5, U2, U4) | cold | warm |

### 5.2 With Pico WH
Unplug, fit the Pico from **below** (USB connector toward the top edge, Pico components facing away from the board), current limit **300 mA**.

| # | Measure | Expect | Fail if |
|---|---------|--------|---------|
| 5.2.1 | Supply current, Pico idle at REPL | 20–50 mA | > 150 mA |
| 5.2.2 | 3V3_DIG – GND | 3.25–3.35 V | outside |
| 5.2.3 | W1–W5 pin 1 – pin 2 (except W3) | 3.3 V | |
| 5.2.4 | W3 pin 1 (PIR_VCC) with GP12 floating (fresh boot) | ≈ 0 V (Q2 off via R17) | 3.3 V |

---

## 6. Functional tests (MicroPython REPL)

Connect with `mpremote` (USB). Powering from USB and J9 at the same time is fine (the Pico's VBUS diode blocks back-feed), but for current measurements use J9 only. Copy-paste into the REPL.

### 6.1 I2C bus
```python
from machine import I2C, Pin, ADC
import time
i2c = I2C(1, sda=Pin(2), scl=Pin(3), freq=100000)
print([hex(a) for a in i2c.scan()])          # expect ['0x10', '0x48']  (VEML7700, ADS1115)
```

### 6.2 ADS1115 helper (used below)
```python
def ain(ch):                                  # single-ended AINch, ±4.096 V, single-shot
    cfg = 0x8000 | ((4 + ch) << 12) | (1 << 9) | (1 << 8) | (4 << 5) | 3
    i2c.writeto_mem(0x48, 1, bytes([cfg >> 8, cfg & 0xFF])); time.sleep_ms(15)
    b = i2c.readfrom_mem(0x48, 0, 2); v = (b[0] << 8) | b[1]
    return (v - 0x10000 if v & 0x8000 else v) * 4.096 / 32768
```

### 6.3 Relays (no mains connected — multimeter on the terminals)
```python
k1, k2 = Pin(10, Pin.OUT, value=0), Pin(15, Pin.OUT, value=0)
k1.value(1)   # click; W6 (J7) pin 2–1 (COM–NO) now < 1 Ω, pin 2–3 open
k1.value(0)
k2.value(1)   # click; W7 (J10) pin 2–3 (COM–NO) now < 1 Ω, pin 2–1 open
k2.value(0)
```
- [ ] Each relay adds ≈ 80 mA supply current while on (62.5 Ω coil at 5 V)
- [ ] Both relays on together: supply still 5 V, Pico does not reset
- [ ] Relay drops out cleanly when the pin goes low (no chatter)

### 6.4 pH front-end
```python
print(ain(0))   # BNC centre shorted to shell (shorting plug or wire): ≈ VREF ≈ 1.65 V (= pH 7)
```
- [ ] Shorted input: 1.60–1.70 V, steady to ± 2 mV over 10 readings
- [ ] Open input (nothing on the BNC): drifts slowly, no jump to a rail within 10 s — fine for a high-Z input
- [ ] With the probe in pH 7 / 4 / 10 buffer: ≈ 0 / +0.18 / −0.18 V relative to VREF (≈ 59 mV/pH at 25 °C). Record the three readings → calibration values for this board

### 6.5 NTC input (J8 pin 1–2)
```python
print(ain(1))   # 10 kΩ resistor in J8 pin 1–2: ≈ 1.65 V; open: ≈ 3.3 V; short: ≈ 0 V
```

### 6.6 Light sensor
- [ ] Present at 0x10 (6.1); reading with the firmware driver changes when U6 is covered / lit with a torch

### 6.7 Digital ports
```python
import onewire, ds18x20, dht
ds = ds18x20.DS18X20(onewire.OneWire(Pin(8)))   # DS18B20 on W1 (J2)
r = ds.scan(); ds.convert_temp(); time.sleep_ms(750); print(r, [ds.read_temp(x) for x in r])
d = dht.DHT22(Pin(9)); d.measure(); print(d.temperature(), d.humidity())   # DHT22 on W2 (J3)
g12 = Pin(12, Pin.OUT, value=0)    # PIR power ON: W3 pin 1 = 3.3 V
print(Pin(11, Pin.IN).value())     # PIR output (wave a hand after ~30 s warm-up)
g12.value(1)                       # PIR power OFF: W3 pin 1 ≈ 0 V
print(Pin(16, Pin.IN, Pin.PULL_UP).value(), Pin(17, Pin.IN, Pin.PULL_UP).value())  # float switch on W4 / W5: toggles
```

### 6.8 Supply monitor
```python
print(ADC(29).read_u16() * 3 * 3.3 / 65535)   # VSYS, read before WiFi is started: ≈ 4.8–5.0 V
```

### 6.9 EC module (off-board, if fitted)
```python
i2c0 = I2C(0, sda=Pin(4), scl=Pin(5), freq=100000); print([hex(a) for a in i2c0.scan()])   # expect ['0x64']
```
- [ ] **Isolation:** EC probe side of the carrier ↔ board GND: open (> 10 MΩ). The EC and pH probes share the water; without isolation the pH reading is wrong
- [ ] pH reading (6.4) does not change when the EC probe is put into the same water

---

## 7. Burn-in (24 h, no mains)

- Full firmware, all test sensors connected, 5 V supply, upload interval shortened (e.g. 1 min)
- Relays switched every few minutes (schedule from the dashboard), no load or a SELV load (e.g. 12 V lamp through a separate supply)
- [ ] No resets / hangs (check device `last_seen` on the dashboard)
- [ ] pH (shorted input or buffer) drift < 0.05 pH over 24 h
- [ ] Nothing warm after 24 h

---

## 8. Final mains acceptance (installer, in the enclosure)

- [ ] Steps 1–7 passed and recorded
- [ ] Board mounted in the enclosure, mains cables on the MAINS side, strain relief, glands tight
- [ ] Upstream fuse ≤ 6 A per channel and RCD 30 mA in place
- [ ] Repeat 4.3 with the cables connected but the supply side isolated
- [ ] Switch the real load on/off from the dashboard 10×: load follows, no arcing noise, no reset of the Pico
- [ ] LED lamps / small contactors: if they glow or hum with the relay off, remove that channel's snubber (C19/R19 or C20/R20), see `schematic.md`

---

## 9. Record sheet (one row per board)

| Serial | Date | 1 Visual | 2 Ω checks | 3 THT | 4.3 Insulation (MΩ) | 4.4 Hipot | 5.1 I / 3V3_ANA / VREF | 5.2 I / 3V3_DIG | 6.3 Relays | 6.4 pH short / pH 4 / 7 / 10 (V) | 6.5–6.9 | 7 Burn-in | 8 Mains | Tester | Result |
|--------|------|----------|------------|-------|---------------------|-----------|------------------------|-----------------|------------|-----------------------------------|---------|-----------|---------|--------|--------|
| SH-01 | | | | | | | | | | | | | | | |
| SH-02 | | | | | | | | | | | | | | | |
| SH-03 | | | | | | | | | | | | | | | |
| SH-04 | | | | | | | | | | | | | | | |
| SH-05 | | | | | | | | | | | | | | | |

A board is **released for mains use** only when every column up to 8 is passed. Any rework → repeat from step 2.
