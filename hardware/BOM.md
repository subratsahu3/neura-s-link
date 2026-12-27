# Neura S Link — Bill of Materials (Prototype v1 → Pilot v2)

*Prices are indicative low-volume prototyping estimates (USD) excluding custom perovskite tooling/molding.*

| Ref | Subsystem | Part Number / Spec | Key Metric | Package | Est. Unit Cost |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `PV1–PV4` | Light Harvester | Flexible indoor perovskite or a-Si arc strips (4 × 0.55 cm², 2.2 cm² total) | ~25–30% PCE @ 500 lux white LED, Voc ≈ 2.4–3.2 V | Custom flex strip, 0.25 mm | $14.00 |
| `U1` | Energy Harvester PMIC | **e-peas AEM10941** (alt: TI BQ25570) | 380 mV / 3 µW cold-start, fractional-Voc MPPT, dual LDO (1.8 V / 3.0 V) | QFN-28 (5×5 mm) | $4.80 |
| `C_BUF` | Storage Option A (Forever Life) | Custom ultra-thin EDLC micro-supercapacitor (100 mF, 2.5 V) or AVX BestCap array | 500k+ cycles, ~73 µWh usable | Low-profile curved pouch | $8.50 |
| `BAT1` | Storage Option B (Long Dark Autonomy) | TDK CeraCharge / solid-state thin-film Li-ion (3.0 mAh, 3.8 V) | ~10.3 mWh usable, >4,000 cycles, zero runaway | SMD / micro-pouch | $12.00 |
| `U2` | Ultra-Low-Power MCU + Radio | **Nordic nRF54L15** (alt: nRF52840 / Ambiq Apollo4 Lite) | BLE 5.4, NFC-A Type 2 tag, Cortex-M33, AES-128-CCM, ~1.5 µA sleep | CSP / WLCSP (2.4×2.2 mm) | $4.20 |
| `U3` | Optical Transceiver TX | **OSRAM SFH 4059SR** 850 nm IR Chip LED (or dual IR + micro-RGB `APG0603`) | High efficiency @ 10–30 mA burst, 0402 footprint | 0402 / 0603 SMD | $0.65 |
| `U4` | Optical Transceiver RX | **Vishay VEMD1060X01** Silicon PIN Photodiode (peak 850 nm, daylight filter) | Low dark current, wide angle, fast ns rise | 0603 SMD | $0.55 |
| `U5` | Biometrics (PPG HR/SpO₂) | **Analog Devices MAX30101** / **ADPD144RI** (ultra-low-power optical PPG) | Burst HR/SpO₂, inner-ring contact window | OLGA-14 / compact | $3.90 |
| `U6` | Skin Temp Sensor | **TMP117** (high-accuracy digital I2C) | ±0.1 °C accuracy, ~3.5 µA @ 1 Hz, <1 µA standby | WSON-6 (2×2 mm) | $1.60 |
| `U7` | IMU / Tap Wake | **Bosch BMA400** (ultra-low-power accelerometer) | ~3.5 µA @ 25 Hz tap detect, 0.8 µA sleep IRQ | LGA-12 (2×2 mm) | $1.80 |
| `MK1` | Burst Voice Mic (Optional) | **Knowles SPH0641LU4H-1** PDM MEMS mic | Ultra-low-power sleep, burst wake capture | LGA (3.5×2.65 mm) | $1.90 |
| `M1` | Haptic Actuator | Micro Linear Resonant Actuator (LRA, 4–5 mm coin or flat bar) + DRV2605L / discrete H-bridge | Crisp tactile pulse vocabulary in 50–150 ms | Micro-LRA | $3.20 |
| `ANT1` | BLE + NFC Antennas | Laser-direct-structured (LDS) / flex dipole BLE 2.4 GHz + multi-turn NFC coil | Tuned for finger proximity (εr ≈ 30–40) | Embedded flex | $1.50 |
| `PCB1` | Substrate | 4-layer Rigid-Flex Polyimide PCB (0.12 mm flex sections + FR-4/rigid islands) | Curved inner ring spine | Custom flex-rigid | $11.00 |
| `ENC1` | Shell & Optical Windows | Grade 5 Titanium inner liner + optical-clear UV epoxy / sapphire outer bezel | IP68 waterproof, scratch-resistant | CNC + potting | $18.00 |

**Estimated Prototype BOM Total:**
- **Core Ring (Supercap + No Mic):** **~$62–$70**
- **Full Ring (Solid-State Cell + Mic + PPG):** **~$78–$88**

---

## Companion Optical Desk Pad (Optional Accessory)
For instant desk-side light charging + fast 100 kbps optical sync:
- **LED Array:** Warm/neutral high-CRI LED (5,000–15,000 lux at 5 cm ring rest)
- **Optical Bridge:** 850 nm IR photodiode + IR LED + TIA (`OPA380`) + USB-UART/HID bridge (`RP2040` / `CH340`)
- **Est. Accessory BOM:** **~$12–$18**
