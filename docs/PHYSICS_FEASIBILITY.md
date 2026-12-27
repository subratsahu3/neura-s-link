# Neura S Link — Physics & Energy Feasibility Analysis

This document grounds the "no charging ever" claim in real numbers so there are no surprises during prototyping.

---

## 1. Ring Geometry & Usable Photovoltaic Area

Assume a standard US Size 9–10 smart ring:
- **Outer diameter:** ~23.5 mm (circumference ≈ 73.8 mm)
- **Width:** 7.5 mm (band area ≈ 5.53 cm²)
- **Usable PV bezel area** (excluding inner edges, seams, optical window, NFC slot, potting margins): **~2.2 cm²** (segmented into 4 curved strips of ~0.55 cm² each)
- **Effective orientation factor:** Because a finger faces varying angles relative to ceiling/desk lights, assume a time-averaged cosine factor of **0.45–0.65** (typical indoor value: **0.55**).

---

## 2. Realistic Harvested Power by Lighting Condition

Indoor-optimized **halide perovskite** cells achieve ~28–32% PCE under 300–1000 lux white LED spectra, versus ~18–22% for **amorphous silicon (a-Si)** and ~25–30% for **GaAs** (more expensive).

| Environment | Illuminance (lux) | Approx. Irradiance (mW/cm²) | Raw Electrical (Perovskite, 2.2 cm², f=0.55) | Net After MPPT + Buck (~82%) |
| :--- | :---: | :---: | :---: | :---: |
| Dim Bedroom / Night | 20 | 0.006 | ~2.1 µW | ~1.7 µW |
| Living Room / Hall | 150 | 0.045 | ~16 µW | ~13 µW |
| **Typical Office / Desk** | **500** | **0.15** | **~52 µW** | **~43 µW** |
| Bright Retail / Studio | 1,000 | 0.30 | ~105 µW | ~86 µW |
| Window Shade (Day) | 5,000 | 2.5 | ~870 µW | ~710 µW |
| Outdoor Overcast | 10,000 | 5.0 | ~1.74 mW | ~1.43 mW |
| Direct Sunlight | 50,000 | 45.0 | ~15.7 mW* | ~12.8 mW* |

*\*Thermal/MPPT clamping typically caps safe ring charging at ~10 mW to prevent overheating on skin.*

> **Key Takeaway:** One hour outdoors in daylight harvests as much energy as **~30–200 hours indoors**. Daily life with normal indoor desk lighting + 20–30 minutes near a window or outdoors makes Neura S Link strongly **energy-positive**.

---

## 3. Energy Storage Options

| Spec | Micro-Supercapacitor (EDLC, 100 mF @ 2.5 V) | Thin-Film Solid-State Li-Ion (3 mAh @ 3.8 V) |
| :--- | :---: | :---: |
| **Usable Energy** (2.5V→1.0V / 90% DoD) | ~0.26 J (**73 µWh**) | ~37 J (**10.3 mWh**) |
| **Cycle Life** | >500,000 cycles (~20+ yrs) | >4,000 cycles (~10+ yrs) |
| **Dark Standby (@ 5 µW sleep)** | **~14.6 hours** | **~85 days** |
| **Dark Balanced Use (@ 35 µW avg)** | **~2.1 hours** | **~12 days** |
| **Self-Discharge / Leakage** | ~0.5–1.5 µA | <0.1 µA |
| **Charge Time @ 500 lux (43 µW net)** | ~1.7 hours | ~240 hours (10 days) |
| **Charge Time @ 10k lux (1.4 mW net)** | ~3.1 minutes | ~7.4 hours |
| **Best For** | True forever-life desk/light use | Multi-day travel & voice-PTT bursts |

**Recommended Production Hybrid:** Pair a **3 mAh thin-film solid-state cell** (or dual-anode micro-supercap bank for prototype v1) so short outdoor moments store days of dark reserve while the supercap rail absorbs high-current optical/BLE/LRA peaks without starving the battery.

---

## 4. Power Budget by Operating Mode (3.3 V / 1.8 V System)

| Mode | Active Power | Duty Cycle (Balanced) | Average Contribution |
| :--- | :---: | :---: | :---: |
| **Deep Sleep** (RTC + tap IRQ + PMIC IQ) | 4.5 µW | 96.5% | 4.3 µW |
| **IMU Gesture Sampling** (25 Hz accel) | 18 µW | 1.5% | 0.27 µW |
| **PPG Biometric Burst** (every 10 min, 4 s) | 1.8 mW | 0.67% | 12.0 µW |
| **Optical Link Sync** (100 kbps IR, 20 ms/min) | 4.5 mW | 0.03% | 1.5 µW |
| **BLE 5.4 Fallback Sync** (1× every 5 min) | 8.5 mW | 0.05% | 4.2 µW |
| **Haptic + Micro-LED Cue** (1×/15 min, 150 ms) | 18 mW | 0.017% | 3.0 µW |
| **Balanced Total (No Voice PTT)** | — | **100%** | **~25.3 µW** |

> **Verdict:** At **500 lux office lighting (~43 µW net harvested)**, Balanced Mode (**~25.3 µW avg**) runs at a **+17.7 µW surplus** — completely charge-free indefinitely! Adding frequent continuous voice streaming (several mW) requires either outdoor light bursts or keeping PTT strictly short/bursty (e.g., 3–5 s commands).

---

## 5. Optical Link Budget (850 nm IR LED → Si Photodiode)

Using Lambertian radiation model:

$$P_{rx} = P_{tx} \cdot \frac{(m + 1) A_{pd}}{2\pi d^2} \cos^m(\phi) \cos(\psi) \cdot T_{opt}$$

- `P_tx` = 2.0 mW peak IR burst (2% duty during frame = 40 µW avg)
- `m` = 1.0 (half-angle ~60° for forgiving alignment)
- `A_pd` = 7 mm² (`7e-6 m²`) photodiode active area
- `T_opt` = 0.78 (curved sapphire/epoxy window transmittance)
- At **d = 5 cm (tap distance)**: `P_rx ≈ 350 nW`–`1.4 µW` → SNR > **28 dB** at 50 kbps → BER < `10⁻⁸` (virtually error-free).
- At **d = 25 cm (desk beam)**: `P_rx ≈ 14–55 nW` → SNR ≈ **14–20 dB** at 10 kbps (adaptive rate drop + FEC).
- Beyond **35–40 cm** or when occluded (hand in pocket): **FSM seamlessly switches to BLE 5.4**.

---

## 6. Why the AI Model Lives Off-Ring

Even a tiny quantized 1B-parameter LLM needs ~1–3 W of sustained compute — **~50,000× more power** than indoor ring harvesting provides. Keeping inference on your own PC/phone/edge GPU via the NSL Gateway gives you **flagship AI intelligence** with **microwatt ring endurance**.

---

## 7. Fitness, Recovery & Power Impact

| Feature | On Neura S Link Ring? | Ring Power Cost | Notes |
| :--- | :---: | :---: | :--- |
| **Steps, Distance & Active Calories** | **Yes** | **~3.5 µW** | Bosch `BMA400` hardware pedometer runs continuously |
| **Move / Exercise / Stand Rings** | **Yes** | 0 µW extra | Computed off-ring from `FITNESS_SNAPSHOT` (16 B) |
| **Heart Rate, RHR & HRV (RMSSD)** | **Yes** | ~12 µW avg (periodic) | Finger-artery PPG beats wrist SNR at rest |
| **SpO₂ & Skin Temp Deviation** | **Yes** | ~0.4 µW + PPG | `TMP117` ±0.1 °C trend + dual-λ PPG |
| **Sleep Staging & Readiness Score** | **Yes** | 0 µW extra | Inferred off-ring by gateway / self-hosted AI |
| **Continuous 1 Hz Workout Mode** | **Yes (adaptive)** | ~1.85 mW active | Sustainable outdoors (≥8k lux) or 30–90 min bursts from 3 mAh cell |
| **HR Zone Alerts & Stand Reminders** | **Yes** | ~3 µW avg | Haptic pulse vocabulary + micro-LED color cues |
| **GPS Route Mapping** | Companion phone | — | Uses paired phone GPS to avoid ~30 mW GPS chip |
| **Single-Lead ECG** | v2 target | — | Needs added outer conductive titanium electrode |
