# Neura S Link — Mechanical Enclosure & Rigid-Flex Spec

## 1. Dimensions (US Size 9 Baseline)

| Dimension | Value | Engineering Note |
| :--- | :---: | :--- |
| Inner Diameter | `19.0 mm` | US Size 9 (scales 16.5–22.2 mm for sizes 6–13) |
| Outer Diameter | `23.6 mm` | Total radial wall thickness: **2.3 mm** |
| Ring Width | `7.5 mm` | Fits comfortably between knuckles, maximizes PV strip area |
| Target Mass | `2.6 – 3.4 g` | Titanium inner shell + optical resin potting |
| Ingress Rating | **IP68** | Hermetic UV-cured optical potting, 5 ATM swim-safe |

---

## 2. Radial Cross-Section (Inside → Outside)

```text
  [Finger Skin]
   │  0.30 mm  Inner liner (biocompatible Grade 5 Ti + black sapphire PPG window)
   │  0.55 mm  Component cavity (nRF54L15, AEM10941, IMU, TMP117, PPG, micro-LRA)
   │  0.35 mm  Energy buffer cavity (curved solid-state cell / supercap + 4-layer rigid-flex)
   │  0.25 mm  Flexible PV array strips (PV1-PV4, isolated 4-arc layout, anti-shade diodes)
   │  0.35 mm  Optical window & encapsulation (sapphire glass or high-T UV epoxy, IR-transparent)
   │  0.50 mm  Bevel/edge chamfer & anti-scratch DLC/Ti micro-ribs
  [Ambient Light & Air]
```

*Total radial build: `2.30 mm` (comparable to mainstream smart rings, e.g., 2.5–2.9 mm).*

---

## 3. Window Placement

- **Outer Top (12 o'clock):** Primary optical transceiver aperture (`U3` 850 nm IR LED + `U4` photodiode + micro-RGB status dot) recessed beneath a dark-IR-transmissive sapphire lens so it looks like a sleek obsidian gemstone rather than exposed electronics.
- **Outer Circumference (4 × ~75° arcs):** Segmented curved PV cells separated by 1 mm titanium/resin flex relief ribs so at least 2 strips face overhead or side lighting at any hand posture.
- **Inner Bottom (6 o'clock):** Slightly raised biocompatible optical window for `U5` (PPG) and thermal contact pad for `U6` (skin temp) ensuring reliable pulse tracking without pressing hard.
- **Lateral Slot (non-metallic seam):** RF gap (≥1.2 mm) in the titanium inner ring liner prevents Faraday-cage shielding of both **BLE 2.4 GHz** and **NFC 13.56 MHz** coils.

---

## 4. Rigid-Flex PCB Island Layout

4 rigid islands linked by 0.12 mm polyimide flex bridges:
1. **Island A (12 o'clock — Optical + RF):** `U3`, `U4`, micro-RGB LED, optical baffle, `ANT1` matching network.
2. **Island B (3 o'clock — Power):** `U1` (AEM10941), MPPT caps, reverse-blocking Schottky diodes, load switches.
3. **Island C (6 o'clock — Compute + Biometrics):** `U2` (nRF54L15), `U5` (PPG), `U6` (TMP117), `U7` (BMA400).
4. **Island D (9 o'clock — Feedback + Mic):** `M1` (Micro-LRA) + optional `MK1` (PDM mic acoustic port with ePTFE hydrophobic membrane).
