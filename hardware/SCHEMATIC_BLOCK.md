# Neura S Link — Schematic Block & Power Domain Spec

Machine-readable netlist mirror: [ring_flex_netlist.json](ring_flex_netlist.json).

---

## 1. Power Rail Domains

```text
  [PV1..PV4 Array]
        |  (V_PV: 0.38 V - 3.6 V, MPPT fractional Voc)
        v
  [U1: AEM10941 PMIC] ---> [C_BUF 100 mF / BAT1 3 mAh] (V_STOR: 1.0 V - 2.5 V / 3.8 V)
        |
        +---> VDD_CORE (1.8 V always-on LDO) --------> U2 (nRF54L15), U7 (BMA400 IMU)
        |
        +---> VDD_SENS (1.8 V load-switched GPIO) ---> U5 (PPG), U6 (TMP117), MK1 (Mic)
        |
        +---> VDD_OPT  (3.0 V load-switched LDO) ----> U3 (IR/VLC TX), U4 (RX TIA), M1 (LRA)
```

> **Leakage Rule:** Only `U1` (AEM10941), `U2` (deep sleep), and `U7` (wake-on-tap IRQ) stay powered during `DEEP_SLEEP`. High-draw subsystems (`U3`, `U4`, `U5`, `MK1`, `M1`) sit behind ultra-low-`Rds(on)` load switches or PMIC EN pins with `<5 nA` off-state leakage.

---

## 2. Bus & Pin Assignment (nRF54L15 Target)

| Bus / Signal | MCU Pin (Logical) | Connected Part(s) | Notes |
| :--- | :--- | :--- | :--- |
| `I2C0_SDA / SCL` | `P1.04 / P1.05` | `U5` PPG, `U6` TMP117, `U7` BMA400 | 400 kHz Fast-Mode, 10 kΩ pull-ups gated by `VDD_SENS` |
| `IMU_INT1` | `P0.02` (wake IRQ) | `U7` BMA400 | Single/double/triple tap + wrist-tilt wake from sleep |
| `OPT_TX_PWM` | `P1.10` | `Q1` N-MOS gate → `U3` 850 nm IR LED | Hardware PWM/TIMER for jitter-free Manchester-OOK |
| `OPT_RX_IN` | `P1.11` (COMP/GPIOTE) | `U4` PD + micropower TIA comparator | Hardware edge-capture timestamps Manchester transitions |
| `LED_STATUS` | `P1.12` | Micro-RGB LED (`APG0603` common cathode) | Brief 20–50 ms pulse cues (cyan/green/amber/violet/red) |
| `HAPTIC_DRV` | `P1.13` | `M1` Micro-LRA driver enable/PWM | Gated through `VDD_OPT` rail |
| `PDM_CLK / DATA` | `P2.00 / P2.01` | `MK1` MEMS Mic | Powered strictly during `PTT_VOICE` burst (SoC ≥ 60%) |
| `NFC1 / NFC2` | Dedicated pads | `ANT_NFC` loop coil | Passive 13.56 MHz Type 2 tag + dead-cap recovery wake |
| `ANT_BLE` | RF pad (50 Ω) | Pi-match network → `ANT1` flex dipole | Tuned against finger tissue model |
| `PMIC_STAT0/1` | `P0.05 / P0.06` | `U1` AEM10941 status outputs | `STATUS[0]` = storage ready, `STATUS[1]` = harvest active |
| `VSENSE_ADC` | `P0.04` (SAADC) | Resistor divider (`2×10 MΩ`, switched) | Measures `V_STOR` on demand to calculate SoC % |

---

## 3. Protection & EMC Notes

- **ESD Protection:** Ultra-low-capacitance TVS diodes on exposed optical/sensor flex pads (`<0.5 pF`).
- **Reverse Current Blocking:** Built into `AEM10941`; series Schottky diodes isolate the 4 segmented PV strips so shading one side of the ring does **not** drain the illuminated side!
- **Optical Crosstalk Barrier:** Opaque black silicone baffle wall between `U3` (IR TX) and `U4` (PD RX) prevents self-blindness during full-duplex/turnaround bursts.
- **Brownout Guard:** Hardware `COMP` + `AEM10941` `V_OVDIS` threshold cleanly disconnects peripheral rails below 15% SoC to prevent capacitor collapse or flash corruption.
