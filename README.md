# 48 V Multi-Rail Buck Power Distribution Board (KiCad 9)

A 2-layer power distribution board that steps a shared **48 V** input bus down to five independently regulated output rails.

| Rail | Output | Load | Regulator | Switching freq. | Output terminal |
|---|---|---|---|---|---|
| 1 | **28.0 V** | 5 A | TI **TPS54560B** (60 V, 5 A, current mode) | 400 kHz | J2 |
| 2 | **12.0 V** | 4 A | TI **TPS54560B** | 400 kHz | J3 |
| 3 | **24.1 V** | 0.82 A | TI **LM5164** (100 V, 1 A, synchronous COT) | 300 kHz | J4 |
| 4 | **5.0 V** | 1 A | TI **TPS54360** (60 V, 3.5 A, current mode) | 400 kHz | J5 |
| 5 | **5.0 V** (independent) | 2.5 A | TI **TPS54360** | 400 kHz | J6 |

Total output power is about 225 W, so input current is about 5.2 A at 48 V and roughly 90 % efficiency.

**Verification (KiCad 9.0):**
- **ERC: 0 errors, 0 warnings.** See `docs/erc_report.txt`.
- **DRC: 0 violations, 0 unconnected pads, 0 footprint errors**, with schematic parity checked. See `docs/drc_report.txt`.
- All regulators and passives use **SMD** footprints. Only the screw terminals and mounting holes are through-hole.

---

## Renders

| 3D top | 3D bottom |
|---|---|
| ![top](images/pcb_3d_top.png) | ![bottom](images/pcb_3d_bottom.png) |

![iso](images/pcb_3d_iso.png)

Copper layers: [top](images/layout_top.png) · [bottom (solid GND plane)](images/layout_bottom.png)

## Schematic

Everything is on **one flat schematic sheet**, `PDB_48V_5Rail.kicad_sch`. The sheet is laid out as six framed blocks: the 48 V input (with bulk capacitors, PWR_FLAGs and mounting holes) and the five rails. Each block includes its own design-equation notes.

![full schematic](images/sch_full.png)

| Block | Close-up |
|---|---|
| 48 V input | ![](images/sch_input.png) |
| Rail 1: 28 V / 5 A | ![](images/sch_rail1_28v.png) |
| Rail 2: 12 V / 4 A | ![](images/sch_rail2_12v.png) |
| Rail 3: 24 V / 0.82 A | ![](images/sch_rail3_24v.png) |
| Rail 4: 5 V / 1 A | ![](images/sch_rail4_5v.png) |
| Rail 5: 5 V / 2.5 A (independent) | ![](images/sch_rail5_5v.png) |

A full PDF of the schematic is in `docs/schematic.pdf`, and the BOM is in `docs/bom.csv`.

---|---|
| Root: 48 V input | ![](images/sch_root.png) |
| Rail 1: 28 V / 5 A | ![](images/sch_rail1_28v.png) |
| Rail 2: 12 V / 4 A | ![](images/sch_rail2_12v.png) |
| Rail 3: 24 V / 0.82 A | ![](images/sch_rail3_24v.png) |
| Rail 4: 5 V / 1 A | ![](images/sch_rail4_5v.png) |
| Rail 5: 5 V / 2.5 A (independent) | ![](images/sch_rail5_5v.png) |

A full PDF of the schematic is in `docs/schematic.pdf`, and the BOM is in `docs/bom.csv`.

---

## IC selection

The input is 48 V nominal, and a 48 V bus can sit anywhere from about 36 V to 60 V. Every regulator therefore needs at least a 60 V input rating plus some headroom for the rated current.

- **TPS54560B, used for Rails 1 and 2 (28 V/5 A, 12 V/4 A).** It has a 4.5–60 V input range (65 V absolute maximum), a 5 A integrated 92 mΩ high-side FET, and peak-current-mode control, which allows simple Type-II compensation and works with all-ceramic output capacitors. Its slope compensation keeps it stable above 50 % duty, which matters for Rail 1 (28/48 gives D ≈ 0.58). It comes in an HSOIC-8 PowerPAD package that is easy to hand-solder. It is non-synchronous, so it uses an external 100 V / 5 A Schottky diode (SS510, SMC).
- **LM5164, used for Rail 3 (24 V/0.82 A).** It has a 6–100 V input and 1 A synchronous output. The 100 V rating gives a lot of margin on a 48 V bus. Its constant-on-time control needs no loop compensation, and because it is synchronous there is no catch diode. A 1 A part fits a 0.82 A load with about 20 % headroom.
- **TPS54360, used for Rails 4 and 5 (5 V/1 A and 5 V/2.5 A).** It is the same family as the TPS54560B (60 V, current mode, same equations) but rated 3.5 A, so it gives enough headroom for 2.5 A. Rail 5 is an **independent** rail: it has its own regulator, enable/UVLO divider, output terminal and indicator LED, and shares only the 48 V bus and ground with the other rails.
- **Frequency choice.** 400 kHz keeps the minimum on-time well above the 135 ns limit. For 5 V from 60 V, t_on = 5/(60 × 400 kHz) ≈ 208 ns. It also keeps switching losses low at 48 V.

Each rail has an EN/UVLO divider so that it starts at about 36 V and stops at about 32 to 34 V. Each rail also has a green "rail OK" LED with a series resistor sized for about 2 mA.

---

## Feedback resistor calculations

### TPS54560B / TPS54360 (Vref = 0.8 V)

`Vout = Vref × (1 + R_HS / R_LS)`, which rearranges to `R_HS = R_LS × (Vout − 0.8) / 0.8`

| Rail | Target | R_LS (bottom) | R_HS ideal | R_HS chosen (E96) | Resulting Vout |
|---|---|---|---|---|---|
| 1 | 28 V | R106 = 10 kΩ | 340 kΩ | R105 = **340 kΩ** | **28.00 V** |
| 2 | 12 V | R206 = 10 kΩ | 140 kΩ | R205 = **140 kΩ** | **12.00 V** |
| 4 | 5 V | R406 = 10.2 kΩ | 53.55 kΩ | R405 = **53.6 kΩ** | **5.004 V** |
| 5 | 5 V | R506 = 10.2 kΩ | 53.55 kΩ | R505 = **53.6 kΩ** | **5.004 V** |

The divider current is above 1 µA in every case, as the datasheet requires (R_LS < 800 kΩ).

### LM5164 (Vref = 1.2 V)

`Vout = 1.2 × (1 + RFB1 / RFB2)`, which rearranges to `RFB2 = 1.2 × RFB1 / (Vout − 1.2)`

With RFB1 = R305 = 475 kΩ (TI recommends 100 kΩ–1 MΩ), RFB2 = 1.2 × 475k / 22.8 = 25.0 kΩ, and the nearest E96 value is **R306 = 24.9 kΩ**. That gives **Vout = 24.09 V**.
*For a 22.2 V version, change R306 to 27.4 kΩ, which gives 22.0 V.*

---

## Other design calculations

**Switching frequency (TPS545x0/TPS54360):** `R_T(kΩ) = 101756 / f_sw(kHz)^1.008`. For 400 kHz this gives 242.5 kΩ, so R_T = **243 kΩ**.
**LM5164 on-time:** `R_ON(kΩ) = Vout × 2500 / f_sw(kHz)`. This gives **200 kΩ**, which means 301 kHz and t_on = 1.67 µs at 48 V.

**Inductors:** `ΔI_L = (Vin − Vout) × Vout / (Vin × L × f_sw)` at Vin = 48 V.

| Rail | L | ΔI_L (p-p) | I_peak | Part |
|---|---|---|---|---|
| 1 | 22 µH | 1.33 A (27 %) | 5.66 A | Coilcraft XAL1510-223 |
| 2 | 22 µH | 1.02 A (26 %) | 4.51 A | Coilcraft XAL1510-223 |
| 3 | 100 µH | 0.40 A | 1.02 A | Coilcraft MSS1246T-104 |
| 4 | 33 µH | 0.34 A | 1.17 A | Coilcraft XAL7070-333 |
| 5 | 15 µH | 0.75 A (30 %) | 2.87 A | Coilcraft XAL7070-153 |

**Compensation (TPS parts, Type-II from COMP to GND):** gm_ea = 350 µA/V. gm_ps = 17 A/V for the TPS54560B and 12 A/V for the TPS54360. The effective output capacitance is used, after derating for DC bias.

- `f_p = Iout / (2π Vout Cout)`
- `f_co = √(f_p × f_sw / 2)`
- `Rc = 2π f_co Cout Vout / (gm_ps Vref gm_ea)`
- `Cc = 1 / (2π Rc f_p)`
- `Cp = 1 / (π Rc f_sw)`

| Rail | Cout (effective) | f_co | Rc | Cc | Cp |
|---|---|---|---|---|---|
| 1 | 4 × 10 µF 50 V (≈20 µF) | 16.8 kHz | 12.4 kΩ | 8.2 nF | 68 pF |
| 2 | 3 × 22 µF 25 V (≈40 µF) | 16.3 kHz | 10.2 kΩ | 12 nF | 82 pF |
| 4 | 2 × 47 µF 10 V (≈50 µF) | 11.3 kHz | 5.23 kΩ | 47 nF | 150 pF |
| 5 | 3 × 47 µF 10 V (≈75 µF) | 14.6 kHz | 10.2 kΩ | 15 nF | 82 pF |

**LM5164 ripple injection (Type 3):**
- C_A ≥ 10 / (f_sw × RFB1‖RFB2), which gives 1.4 nF. **3.3 nF** is used.
- R_A × C_A ≤ t_on (Vin − Vout) / 20 mV, which gives R_A ≤ 604 kΩ. **499 kΩ** is used, for about 24 mV of ripple at FB.
- C_B = 75 µs / (3 × RFB1), which gives **56 pF** (C0G).
- C_BST is the 2.2 nF the datasheet requires.

**UVLO (TPS parts):**
- `R_UV1 = (V_start − V_stop) / 3.4 µA` gives **1.18 MΩ**.
- `R_UV2 = 1.2 / ((V_start − 1.2)/R_UV1 + 1.2 µA)` gives **39.2 kΩ**.
- The result is start at 36 V and stop at 32 V.

**UVLO (LM5164):** 1 MΩ / 43.2 kΩ gives start at 36.2 V and stop at 33.8 V.

---

## PCB layout notes

- **Board:** 91 × 148 mm, 2 layers, 4 × M3 mounting holes.
- **Input:** a 48 V screw terminal (J1, 4 mm²) feeds 2 × 47 µF/100 V bulk capacitors and a 4 mm-wide 48 V "spine" trace that runs down the board. Each rail taps the spine with a 2.5 mm trace into its own pair of 2.2 µF/100 V X7R capacitors, placed right at the IC's VIN pin.
- **Rails:** each rail is a left-to-right strip in this order: input caps → IC → SW node (catch diode and inductor in a copper pour) → output capacitors in a VOUT pour → output terminal at the board edge. This keeps the high di/dt loop (input cap → high-side FET → diode) short.
- **Grounding:** the bottom layer is an almost unbroken **GND plane** (only two short signal jumps). The top layer has a GND pour, with stitching vias at every ground pad. The exposed pads use the footprints' thermal vias into the bottom plane.
- **Routing:** I hand-placed the power paths (2.5–4 mm traces and pours). I autorouted the small-signal nets (FB, COMP, EN, RT) with Freerouting and kept them on the quiet side of each IC.
- **Copper weight:** 2 oz copper is recommended for Rail 1 (5 A) if you want more thermal margin. At 1 oz, the 3 mm VOUT pours are adequate at about a 20 °C rise.

## Repository layout

```
PDB_48V_5Rail.kicad_pro / .kicad_sch / .kicad_pcb   KiCad 9 project (single flat schematic sheet)
images/                                            schematic screenshots, 3D renders, copper views
docs/                                              schematic PDF, BOM, ERC and DRC reports
scripts/                                           Python used to compute values and generate the design
```

Open `PDB_48V_5Rail.kicad_pro` in **KiCad 9.0 or newer**. The project uses only the stock KiCad libraries.
