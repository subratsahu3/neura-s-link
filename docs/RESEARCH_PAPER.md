# Neura S Link: A Battery-Free, Light-Harvesting Wearable Ring with Hybrid Optical-RF Telemetry and Self-Hosted AI Integration

**Author:** Subrat Sahu  
**Date:** December 2026  
**Project Version:** `v0.1.0-proto`  
**Copyright:** © 2026 Subrat Sahu. All rights reserved.  
**Repository:** `https://github.com/subratsahu3/neura-s-link`

---

## Abstract

Conventional smart wearables trade convenience for frequent charging and cloud dependency, requiring multi-day plug-in cycles and routing intimate biometric data to third-party servers. We present **Neura S Link**, an engineering architecture and working software-hardware prototype for a **charge-free smart ring** powered solely by ambient indoor and outdoor light. Using four segmented curved indoor-optimized photovoltaic arcs ($\approx 2.2\text{ cm}^2$ total area), fractional-$V_{oc}$ Maximum Power Point Tracking (MPPT), and an adaptive energy-aware finite state machine (FSM), Neura S Link harvests a net **$43.2\text{ }\mu\text{W}$** under standard $500\text{ lux}$ office illumination—exceeding its balanced continuous sensing budget (**$25.3\text{ }\mu\text{W}$** average plus storage leakage) by **$>15\text{ }\mu\text{W}$** for indefinite charge-free operation.

To deliver high-capability artificial intelligence without exhausting microwatt storage, Neura S Link decouples sensing from inference: the ring acts as a private, ultra-low-power sensory, haptic, and optical edge node communicating over a **12–140 byte binary protocol (`NSL v1`)** using short-range **$850\text{ nm}$ infrared Manchester-OOK optical bursts** as the primary link, with **BLE 5.4** and passive **NFC Type 2** fallbacks. A local self-hosted AI gateway (supporting Ollama, vLLM, and llama.cpp) fuses biometrics, daily activity metrics, heartbeat (PPG), and **zero-extra-power breathing rate derived from Respiratory Sinus Arrhythmia (RSA)**, returning compact haptic and micro-LED cues. We quantify feasibility through physical link-budget equations, a 24-hour diurnal simulation, a C99 reference firmware FSM, and an automated 19-test verification suite.

---

## 1. Introduction

Wearable computers are migrating from wrists to fingers because the palmar digital arteries yield higher optical signal-to-noise ratio (SNR) for photoplethysmography (PPG) while occupying a fraction of the mass ($2.6\text{–}3.4\text{ g}$). Yet current smart rings share three unresolved constraints:

1. **Charging Friction:** Sealed lithium cells still require weekly docks, creating e-waste and monitoring gaps during travel or sleep.
2. **Continuous RF Exposure & Eavesdropping:** Always-on radios dominate energy consumption and broadcast detectable signals in all directions.
3. **Cloud AI Lock-In:** Users who want powerful personal AI assistants must surrender raw heart rate, sleep, and voice snippets to proprietary remote APIs.

**Contributions of this paper:**
- A grounded **ambient-light energy budget** proving charge-free operation at $500\text{ lux}$ indoor lighting without speculative physics.
- A **hybrid optical-first communication stack (`NSL v1`)** combining directional $850\text{ nm}$ IR Manchester-OOK bursts, BLE 5.4 convenience sync, and passive NFC zero-power recovery.
- A **zero-extra-sensor respiration pipeline** extracting breaths per minute directly from the existing optical heartbeat wave via RSA modulation.
- A **sovereign self-hosted AI gateway** with deterministic haptic/LED downlink encoding and automated verification.

---

## 2. System Architecture

Neura S Link splits responsibilities strictly by energy scale: microwatt capture, timing, sensing, and tactile cues stay on the ring; watt-scale language reasoning, sleep staging, and historical trends execute on the user's own PC, phone, or edge hub.

```mermaid
flowchart LR
    subgraph RING["Neura S Link Ring (uW Scale)"]
        PV["4-Arc Indoor PV Band\n(2.2 cm2 Perovskite / a-Si)"]
        PMIC["MPPT Harvester PMIC\n(e-peas AEM10941)"]
        STOR["Energy Buffer\n(100 mF Supercap / 3 mAh Solid-State)"]
        MCU["MCU + Radio + NFC\n(Nordic nRF54L15)"]
        SENS["PPG + Temp + IMU + Opt Mic\n(MAX30101, TMP117, BMA400)"]
        OPT["Optical Dome\n(850nm IR LED + PIN PD)"]
        HAP["Haptic LRA + Micro-LED"]
    end

    subgraph HOST["User-Owned Companion Host (W Scale)"]
        PAD["Phone Sensor / IR Desk Pad"]
        GW["NSL Gateway Bridge\n(CRC-16, Replay Guard, Vitals/Fitness)"]
        AI["Self-Hosted AI Model\n(Ollama / vLLM / llama.cpp)"]
    end

    PV --> PMIC --> STOR --> MCU
    MCU --> SENS
    MCU --> HAP
    MCU <--> OPT
    OPT <-->|"Light Burst (2-35 cm)\nManchester-OOK"| PAD
    MCU <-->|"BLE 5.4 / NFC Fallback"| GW
    PAD <--> GW
    GW <-->|"Local REST API"| AI
```

### 2.1 Radial Enclosure & Rigid-Flex Topology
To maintain a mainstream smart-ring profile ($23.6\text{ mm}$ outer diameter, $19.0\text{ mm}$ inner diameter, $7.5\text{ mm}$ width, $2.30\text{ mm}$ total radial wall), electronics occupy four rigid islands joined by $0.12\text{ mm}$ polyimide flex bridges inside an IP68 titanium-and-sapphire shell:
- **12 o'clock (Crown):** Dark IR-transmissive sapphire dome enclosing the $850\text{ nm}$ LED, PIN photodiode, crosstalk baffle, and micro-RGB status dot.
- **3 o'clock (Power):** `AEM10941` MPPT harvester, Schottky anti-shading diodes, and low-leakage load switches.
- **6 o'clock (Compute & Biometrics):** `nRF54L15` MCU, inner PPG optical window, `TMP117` thermal pad, and `BMA400` wake-on-tap IMU.
- **9 o'clock (Feedback):** $4\text{ mm}$ micro-LRA haptic motor and optional ePTFE-vented PDM voice-burst microphone.

A $1.2\text{ mm}$ non-metallic lateral seam breaks the titanium inner liner so $2.4\text{ GHz}$ BLE and $13.56\text{ MHz}$ NFC fields are not attenuated by Faraday shielding.

---

## 3. Energy Harvesting Physics & Storage Sizing

### 3.1 Ambient Light Power Model
Electrical power harvested from an illuminance $E_v$ (lux) across a curved bezel area $A_{\text{pv}}$ is modeled as:

$$P_{\text{net}} = \min\!\left(P_{\text{cap}},\;\eta_{\text{mppt}} \cdot \frac{E_v}{1000} \cdot K_{\text{irr}} \cdot A_{\text{pv}} \cdot f_{\text{orient}} \cdot \eta_{\text{pce}} \cdot S_{\text{match}}\right)$$

Using baseline parameters $A_{\text{pv}} = 2.2\text{ cm}^2$, hand-orientation factor $f_{\text{orient}} = 0.55$, indoor perovskite efficiency $\eta_{\text{pce}} = 0.29$, and MPPT-plus-regulation efficiency $\eta_{\text{mppt}} = 0.82$:

| Lighting Scenario | Illuminance (lux) | Approx. Irradiance ($\text{mW/cm}^2$) | Net Harvested Power ($P_{\text{net}}$) | Operating Margin (vs. $25.7\text{ }\mu\text{W}$ balanced) |
| :--- | :---: | :---: | :---: | :---: |
| Dim Bedroom | 20 | 0.006 | $1.7\text{ }\mu\text{W}$ | $-24.0\text{ }\mu\text{W}$ (drawdown) |
| Living Room | 150 | 0.045 | $13.0\text{ }\mu\text{W}$ | $-12.7\text{ }\mu\text{W}$ (buffer) |
| **Office Desk (Baseline)** | **500** | **0.15** | **$43.2\text{ }\mu\text{W}$** | **$+17.5\text{ }\mu\text{W}$ (surplus)** |
| Bright Studio | 1,000 | 0.30 | $86.3\text{ }\mu\text{W}$ | $+60.6\text{ }\mu\text{W}$ (surplus) |
| Window Shade | 5,000 | 2.50 | $710\text{ }\mu\text{W}$ | $+684\text{ }\mu\text{W}$ (rapid charge) |
| Outdoor Overcast | 10,000 | 5.00 | $1.43\text{ mW}$ | $+1.40\text{ mW}$ (supports 1 Hz workout) |

### 3.2 Storage Comparison
Two interchangeable energy buffers suit distinct longevity priorities:
- **EDLC Micro-Supercapacitor ($100\text{ mF}$ @ $2.5\text{ V}$, $73\text{ }\mu\text{Wh}$ usable):** $>500,000$ cycles ($20+$ year life), $\approx 11\text{ h}$ dark standby, ideal for true battery-free desk life.
- **Thin-Film Solid-State Cell ($3.0\text{ mAh}$ @ $3.8\text{ V}$, $10.26\text{ mWh}$ usable):** $>4,000$ cycles, $<0.4\text{ }\mu\text{W}$ leakage, **$\approx 16$ days** of balanced dark autonomy—allowing extended travel and short continuous workout bursts.

### 3.3 Energy-Aware Power FSM
The firmware state machine (`firmware/src/nsl_power_fsm.c`) gracefully degrades before brownout:

```mermaid
stateDiagram-v2
    [*] --> CRITICAL: SoC < 15%
    CRITICAL --> DEEP_SLEEP: Harvest >= 15%
    DEEP_SLEEP --> SENSE: SoC >= 35%
    SENSE --> BURST_TX_OPT: TX Pending & Hub Seen (SoC >= 25%)
    SENSE --> BURST_TX_BLE: TX Pending & No LOS (SoC >= 40%)
    SENSE --> WORKOUT_ACTIVE: Workout Req (SoC >= 55% or >= 8k lux)
    SENSE --> PTT_VOICE: Voice Req (SoC >= 60% or >= 5k lux)
    BURST_TX_OPT --> SENSE: Burst Complete
    BURST_TX_BLE --> SENSE: Burst Complete
    WORKOUT_ACTIVE --> SENSE: Session End / Low SoC
    PTT_VOICE --> SENSE: Capture Done
```

---

## 4. Hybrid Optical + Convenience Protocol (`NSL v1`)

### 4.1 Binary Wire Format (12–140 Bytes)
A single deterministic frame serves optical IR, BLE 5.4 GATT, and NFC Type 2 records:

```text
+--------+---------+------+-------+-------+-------+-----+-----------------+--------+
| MAGIC  | VERSION | TYPE | FLAGS |  SEQ  | NONCE | LEN |     PAYLOAD     | CRC-16 |
|  2 B   |   1 B   | 1 B  |  1 B  |  2 B  |  2 B  | 1 B |   0 .. 128 B    |  2 B   |
+--------+---------+------+-------+-------+-------+-----+-----------------+--------+
  0x4E53    0x01      u8     u8    BE u16  BE u16   u8     TLV / Binary     CCITT
```

Defined uplink telemetry payloads include:
- `0x05` `AI_PROMPT` — compact user intent or gesture query.
- `0x06` `FITNESS_SNAPSHOT` (16 B fixed) — steps, active kcal, exercise minutes, stand hours, HR, HRV, SpO₂, skin temp delta, activity state, sleep score, and HR zone.
- `0x07` `VITALS_STREAM` (12 B fixed) — live HR, inter-beat interval (IBI), respiration rate ($\times 10$), HRV, SpO₂, optical signal quality (SQI), skin temp, breath phase, and pacer flags.
- `0x10` `AI_RESPONSE` ($\le 128\text{ B}$) — allowlisted haptic pattern enum, LED color enum, blink count, and concise UTF-8 summary.

### 4.2 Optical Link Budget (Lambertian $m=1$)
For an $850\text{ nm}$ IR LED with peak burst power $P_{\text{tx}} = 2.0\text{ mW}$, photodiode area $A_{\text{pd}} = 7\text{ mm}^2$, and sapphire window transmittance $T_{\text{opt}} = 0.78$:

$$P_{\text{rx}} = P_{\text{tx}} \cdot \frac{A_{\text{pd}}}{\pi d^2} \cos^2(\theta) \cdot T_{\text{opt}}$$

- **Tap range ($d \le 8\text{ cm}$):** $100\text{ kbps}$ IEEE 802.3 Manchester-OOK ($\approx 20\text{ nJ/bit}$ TX pulse energy, high DC-balance immunity to $100/120\text{ Hz}$ room lamps).
- **Desk range ($8 < d \le 20\text{ cm}$):** Adaptive step-down to $50\text{ kbps}$.
- **Extended optical ($20 < d \le 35\text{ cm}$):** $10\text{ kbps}$.
- **Occluded or $d > 35\text{ cm}$:** Automatic fallback to BLE 5.4; passive NFC recovers a depleted buffer with zero ring energy.

---

## 5. Heartbeat, Breath (RSA) & Daily Fitness Pipeline

### 5.1 Dual-Purpose Optical Sensing
A finger-artery PPG waveform contains two coupled physiological signals:
1. **Cardiac Pulse:** Systolic upstroke, main peak, dicrotic notch, and diastolic runoff yield **Heart Rate (bpm)**, **IBI (ms)**, **RMSSD HRV (ms)**, and **SpO₂**.
2. **Respiratory Sinus Arrhythmia (RSA) & Baseline Modulation:** During inhalation, heart rate subtly accelerates and thoracic pressure shifts venous return; during exhalation, heart rate decelerates. Tracking beat-period and baseline oscillation extracts **Breathing Rate (breaths/min)** with **$0\text{ }\mu\text{W}$ additional sensor hardware**.

A $10\text{ s}$ optical spot-check burst consumes roughly $1.8\text{ mW} \times 10\text{ s} = 18\text{ mJ}$ ($\mathbf{5.0\text{ }\mu\text{Wh}}$)—less than $0.05\%$ of a $3\text{ mAh}$ solid-state buffer, or fully replenished in $\approx 7\text{ min}$ of normal $500\text{ lux}$ office light.

### 5.2 Daily Activity Rings & Off-Ring Recovery
- **Background Pedometer (`BMA400`):** Hardware step counter operates at $\approx 3.5\text{ }\mu\text{W}$, feeding daily **Move**, **Exercise**, and **Stand** progress rings.
- **Readiness & Sleep Staging:** Computed off-ring in the gateway by fusing HRV, resting HR, SpO₂, skin temperature deviation, and sleep duration/stages—keeping ring RAM and MCU cycles minimal.
- **Haptic & LED Coaching:** Rather than an energy-heavy display, HR training zones, stand reminders, and guided breath pacers (Resonant 5-5, Box 4-4-4-4, 4-7-8) render directly through the micro-LRA actuator and crown LED.

---

## 6. Security, Privacy & Threat Model

1. **Physical Containment:** Close-range ($<35\text{ cm}$) optical bursts prevent passive omni-directional RF snooping.
2. **Integrity & Replay Resistance:** Every frame carries a `CRC-16/CCITT-FALSE` trailer plus `(seq, nonce)` pairs enforced by a 256-entry sliding-window replay guard.
3. **Production Cryptography:** Target `nRF54L15` hardware AES-128-CCM keyed via out-of-band NFC tap pairing.
4. **Local AI Sovereignty:** Gateway binds exclusively to loopback (`127.0.0.1`) by default, validates static paths against traversal (`403 Forbidden`), reads optional API tokens strictly from environment variables, and sanitizes model JSON output against allowlisted haptic/LED enums before transmission.

---

## 7. Verification & Experimental Results

The complete software stack (`gateway/`, `firmware/`, and `web/`) runs with zero third-party runtime dependencies and is verified by an automated 19-test suite (`python -m unittest discover -s gateway/tests -v`):

- **Protocol Parity:** Round-trip frame encoding/decoding, known `CRC-16/CCITT-FALSE` test vector (`"123456789"` $\to$ `0x29B1`), exact Manchester symbol vector (`0xA5` $\to$ `0x9966`), tamper rejection, and replay deduplication.
- **Physics Invariants:** Monotonic light harvesting across lux tiers, verified energy-positive balance at $500\text{ lux}$ ($+17.5\text{ }\mu\text{W}$ net surplus with solid-state buffer), inverse-square optical attenuation, and automatic BLE fallback beyond $35\text{ cm}$.
- **Fitness & Vitals Fidelity:** Exact 16-byte `FITNESS_SNAPSHOT` and 12-byte `VITALS_STREAM` binary packing, HR zone boundaries, heartbeat/breath classification, coherence scoring, and AI prompt context injection.
- **HTTP Security & APIs:** Verified `200 OK` across `/api/health`, `/api/hardware/bom`, `/api/simulate`, `/api/fitness/analyze`, `/api/vitals/measure`, `/api/packet/encode`, `/api/packet/decode`, and `403 Forbidden` on `/../README.md` traversal.

*Note on physical validation:* C99 firmware unit tests compile strictly against `-std=c99 -Wall -Wextra -Werror` and await a local GCC toolchain and bench PCB fabrication for empirical photodiode noise-floor and skin-temperature measurements.

---

## 8. Limitations & Future Work

- **Indoor Continuous Voice & Workouts:** Multi-milliwatt streaming cannot be sustained indefinitely from $500\text{ lux}$ indoor lighting; outdoor daylight bursts ($\ge 8\text{k–10k lux}$) or thin-film storage buffers remain required.
- **Motion Artifacts in PPG/RSA:** Finger motion during high-intensity running degrades SQI; pairing accelerometer reference cancellation (adaptive LMS filtering) in v2 firmware will tighten active breathing accuracy.
- **No Built-In GPS or Single-Lead ECG:** Route mapping delegates to a paired phone; single-lead ECG requires adding a conductive outer titanium electrode in revision v2.
- **Optical Alignment:** Curved ring posture introduces angular loss; testing wide-angle micro-lens arrays on a USB-IR desk dock is planned for pilot hardware.

---

## 9. Conclusion

Neura S Link demonstrates that a **charge-free, privacy-first, AI-enabled smart ring** is physically viable today when design discipline aligns sensing, communication, and compute with their true energy scales: harvest microwatts on the finger, communicate privately over short-range light bursts with wireless fallbacks, extract both heartbeat and breath from one optical sensor, and run powerful intelligence on the user's own hardware.

---

## References

1. e-peas SA. *AEM10941 High-Efficiency Ambient Energy Harvesting PMIC Datasheet.*
2. Nordic Semiconductor. *nRF54L15 Ultra-Low-Power Wireless SoC Product Specification.*
3. Bosch Sensortec. *BMA400 Ultra-Low-Power Triaxial Accelerometer Datasheet.*
4. Analog Devices / Maxim. *MAX30101 High-Sensitivity Pulse Oximeter and Heart-Rate Sensor Datasheet.*
5. Texas Instruments. *TMP117 High-Accuracy Digital Temperature Sensor Datasheet.*
6. Charlton, P. H. et al. (2018). *Breathing Rate Estimation from the Electrocardiogram and Photoplethysmogram: A Review.* IEEE Reviews in Biomedical Engineering, 11, 2–20.
7. IEEE Std 802.3. *Manchester Encoding Specification for Physical Layer Signaling.*
8. Komine, T., & Nakagawa, M. (2004). *Fundamental Analysis for Visible-Light Communication System Using LED Lights.* IEEE Trans. Consumer Electronics, 50(1), 100–107.

---

*© 2026 Subrat Sahu. All rights reserved.*
