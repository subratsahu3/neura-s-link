# Neura S Link — System Architecture

## 1. High-Level Block Diagram

```mermaid
flowchart LR
    subgraph RING["Neura S Link Ring (uW Edge Node)"]
        PV["Ambient PV Band\n(Perovskite / a-Si, ~2.2 cm2)"]
        PMIC["MPPT Harvester PMIC\n(e-peas AEM10941)"]
        STOR["Energy Buffer\n(Supercap / Solid-State Cell)"]
        MCU["Ultra-Low-Power MCU\n(Nordic nRF54L15)"]
        SENS["Sensors\n(PPG HR/SpO2, Temp, IMU, Mic)"]
        OPT["Optical Transceiver\n(850nm IR LED + PD / VLC)"]
        BLE["BLE 5.4 / NFC Coil\n(Convenience + Tap Wake)"]
        HAP["Feedback\n(LRA Haptic + Micro LED)"]
    end

    subgraph HUB["Companion Host (Phone / PC / Dock)"]
        RX["Optical Receiver / Phone Flash\nor USB-IR Desk Pad"]
        GW["NSL Gateway Bridge\n(Python / Mobile App)"]
        AI["Self-Hosted AI Model\n(Ollama / vLLM / llama.cpp)"]
    end

    PV --> PMIC --> STOR --> MCU
    MCU --> SENS
    MCU --> HAP
    MCU <--> OPT
    MCU <--> BLE
    OPT <-->|"Light (Manchester-OOK)\n2-30 cm, Private Burst"| RX
    BLE <-->|"BLE 5.4 / NFC\nHands-Free Sync"| GW
    RX <--> GW
    GW <-->|"REST API (Local LAN/Loopback)"| AI
```

---

## 2. Four Core Subsystems

### A. Zero-Charge Energy Harvesting & Power Management
- **Capture:** Multi-junction or indoor-tuned perovskite/amorphous-silicon flexible solar strips wrapped along the outer ring bezel (~2.2 cm² total effective area, segmented in 4 arc panels to guarantee illumination regardless of hand rotation).
- **Extraction:** `AEM10941` cold-starts at **380 mV / 3 µW** and runs fractional-Voc MPPT across a regulated 1.8 V core rail (`VDD_CORE`) and switched 3.0 V peripheral rail (`VDD_OPT`) so idle sensors draw zero leakage current.
- **Storage:** Dual-option architecture:
  - *Option 1 (True Forever Life):* 100 mF–220 mF ultra-thin micro-supercapacitor (500k+ cycles, zero degradation, ~6–12 h dark standby).
  - *Option 2 (Long Dark Autonomy):* 3.0 mAh thin-film solid-state Li-ion cell (Cymbet / Murata / TDK, ~48–96 h dark standby, >10-year calendar life).
- **Energy-Aware Power FSM** ([firmware/src/nsl_power_fsm.c](../firmware/src/nsl_power_fsm.c)):
  - `CRITICAL` (<15% SoC): Harvesting only + NFC emergency passive tag.
  - `DEEP_SLEEP` (15–35% SoC): RTC + accelerometer wake-on-tap + periodic beacon.
  - `SENSE` (35–65% SoC): PPG/temp/IMU sampling at adaptive intervals.
  - `BURST_TX_OPT` (≥25% SoC & optical hub detected): Preferred lowest-energy burst transfer.
  - `BURST_TX_BLE` (≥40% SoC & no line-of-sight): Hands-free wireless sync fallback.
  - `PTT_VOICE` (≥60% SoC & active harvest or tap-hold): Burst-captured compressed speech intent (ADPCM / Opus-low-bitrate) to AI gateway.

### B. Hybrid Light + Convenience Transmission
| Channel | Physical Layer | Range | Typical Rate | Energy / Bit | Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Optical Primary** | 850 nm IR + Visible µLED, Manchester-OOK | 2–30 cm (tap/beam) | 10–100 kbps | ~8–40 nJ/bit | Private AI prompt/response sync, desk pad charging+sync, zero RF footprint |
| **BLE 5.4 Fallback** | 2.4 GHz GFSK (1M/2M PHY, extended adv) | 1–10 m | 250–1400 kbps | ~15–60 nJ/bit (burst avg) | Hands-free walking/pocket notifications & ambient context |
| **NFC Type 2** | 13.56 MHz passive inductive coupling | <3 cm | 106 kbps | 0 nJ (host-powered) | Instant pairing, cryptographic key bootstrap, dead-capacitor recovery |

### C. Interaction & AI Context Fusion
1. **Micro-Gesture / Tap Input:** Ultra-low-power IMU detects single/double/triple taps and wrist-tilt intent confirmation.
2. **Burst Push-to-Talk (PTT):** Double-tap-hold activates the PDM MEMS mic strictly while energy ≥60% SoC, transmitting 4–8 kHz ADPCM snippets (or on-phone wake-word detection).
3. **Biometric Context:** Periodic HR, SpO₂, skin temperature, and motion state are packaged into compact TLV records so your AI model can adapt replies (e.g., quiet double-pulse during deep focus/sleep, urgent triple-pulse for alerts).
4. **Haptic + Micro-LED Output:** Instead of a power-hungry display, the AI gateway compiles every answer into:
   - A short text log (visible on companion phone/PC).
   - A **compact haptic vocabulary** (`tap`, `double_tap`, `triple_alert`, `pulse_wave`, `long_confirm`, `sos_pattern`).
   - A subtle **micro-LED color/blink cue** (cyan=info, green=ok, amber=warn, violet=ai_thinking, red=critical).

### D. Self-Hosted AI Gateway (`gateway/`)
- **Provider-agnostic adapter** supporting:
  - **Ollama** (`POST /api/chat`)
  - **OpenAI-compatible** local servers (`POST /v1/chat/completions` — vLLM, llama.cpp, LM Studio)
  - **Offline Deterministic Simulator** (safe local fallback when no LLM server is running)
- Every uplink packet passes **CRC-16 verification + replay nonce check** before reaching the AI prompt builder.
- Prompt injection & output bounds: ring sensor telemetry is strictly typed numeric fields, and downlink AI instructions are clamped to the ring's allowlisted haptic/LED enum + bounded payload length (≤128 B).

---

## 3. Security & Trust Boundaries

1. **Physical Layer Privacy:** Optical tap/beam links require close line-of-sight (<30 cm), defeating passive RF eavesdropping.
2. **Frame Integrity & Replay Guard:** Every NSL v1 frame carries a 16-bit sequence number, 16-bit nonce, and CRC-16-CCITT trailer. Gateways reject duplicate/stale `(seq, nonce)` pairs within the sliding window.
3. **Transport Encryption (Production Target):** Hardware AES-128-CCM (native on nRF54L15) with session keys provisioned via NFC tap (OOB pairing) — eliminating BLE MITM risk.
4. **No Cloud Secret Exposure:** API keys (if any) are read solely from environment variables (`NSL_AI_API_KEY`) and never logged, serialized, or echoed to the UI.
5. **Gateway Isolation:** Local HTTP server binds to `127.0.0.1` by default and validates static file paths against traversal attacks.
