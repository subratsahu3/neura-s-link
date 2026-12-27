# Neura S Link

> **Battery-free, light-harvesting AI smart ring** with hybrid optical (VLC/IR) + BLE/NFC data transmission, heartbeat & breath (RSA) sensing, daily activity rings, and a self-hosted AI gateway.

**Author:** Subrat Sahu  
**Copyright:** © 2026 Subrat Sahu. All rights reserved. See [LICENSE](LICENSE).  
**Research Paper:** [docs/RESEARCH_PAPER.md](docs/RESEARCH_PAPER.md) • [Printable Web Paper](web/paper.html)  
**Workspace location:** `D:\Subrat\neura-s-link`

---

## Core Engineering Reality

1. **Ambient light harvesting works — within a tight µW budget.** A ring band offers roughly **1.8–2.5 cm²** of usable photovoltaic surface. Under typical indoor lighting (300–500 lux), indoor-optimized perovskite or amorphous silicon cells harvest **~25–110 µW**; outdoors in sunlight, **10–40+ mW**. That powers deep sleep, periodic biometrics, micro-gestures, optical tap bursts, and short BLE syncs **with zero charging** when paired with an MPPT harvester and micro-supercapacitor or thin-film solid-state battery.
2. **Your powerful AI model runs on your host (PC/phone/edge hub), not inside the ring.** Running a multi-billion-parameter model requires watts, while a ring harvests microwatts. Neura S Link uses the ring as an ultra-low-power **sensory + intent + optical + haptic edge node** connected to your self-hosted AI model (Ollama, vLLM, llama.cpp, or any OpenAI-compatible local server).
3. **Hybrid light + convenience data link.** Short-range optical (850 nm IR / visible µLED, Manchester-OOK) handles ultra-low-energy tap/beam sync (line-of-sight, private, EMI-immune), while BLE 5.4 handles hands-free background connectivity and NFC Type 2 handles zero-power tap pairing and emergency wake.

---

## Repository Layout

| Directory / File | Purpose |
| :--- | :--- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | End-to-end system design, data flows, AI bridge & security model |
| [docs/PHYSICS_FEASIBILITY.md](docs/PHYSICS_FEASIBILITY.md) | Exact lux-to-µW calculations, storage sizing, optical link budget & duty-cycle math |
| [docs/PROTOCOL_SPEC.md](docs/PROTOCOL_SPEC.md) | NSL v1 binary frame format, CRC-16, replay protection, Manchester-OOK optical coding |
| [hardware/BOM.md](hardware/BOM.md) | Real component selections, power figures, packages & estimated unit cost |
| [hardware/SCHEMATIC_BLOCK.md](hardware/SCHEMATIC_BLOCK.md) | Power domains, bus mapping, pin assignments & schematic block diagram |
| [hardware/ENCLOSURE_SPEC.md](hardware/ENCLOSURE_SPEC.md) | Mechanical stackup, optical windows, flex-rigid PCB & IP68 potting |
| [hardware/ring_flex_netlist.json](hardware/ring_flex_netlist.json) | Machine-readable KiCad-ready component & net specification |
| [firmware/](firmware/) | C99 reference wire protocol codec + energy-aware power FSM + host test |
| [gateway/](gateway/) | Zero-dependency Python AI gateway, physics simulator, packet codec & local HTTP server |
| [web/](web/) | Interactive 3D Canvas ring concept dashboard, lux/storage simulator & live AI tester |

---

## Quickstart (Zero External Dependencies)

### 1. Run the Interactive 3D Ring Dashboard + AI Gateway

```powershell
cd D:\Subrat\neura-s-link
python -m gateway.nsl_gateway.server
```

Open **http://127.0.0.1:8787** in your browser.

### 2. Connect Your Own Local AI Model (Optional)

By default the gateway auto-probes `http://127.0.0.1:11434` (Ollama) and falls back cleanly to a deterministic offline ring-simulator if no model server is running. To configure explicitly:

```powershell
# Ollama (default)
$env:NSL_AI_PROVIDER = "ollama"
$env:NSL_AI_BASE_URL = "http://127.0.0.1:11434"
$env:NSL_AI_MODEL    = "llama3.2"

# OR vLLM / llama.cpp / LM Studio (OpenAI-compatible)
$env:NSL_AI_PROVIDER = "openai_compat"
$env:NSL_AI_BASE_URL = "http://127.0.0.1:8000"
$env:NSL_AI_MODEL    = "local-model"
# Optional if your local server requires bearer auth:
# $env:NSL_AI_API_KEY = "<your-local-key>"

python -m gateway.nsl_gateway.server
```

### 3. Run Automated Tests

```powershell
python -m unittest discover -s gateway/tests -v
```

---

## Design Principles

- **Zero Charging First:** Power FSM gracefully sheds non-essential sensors and defers optical/BLE bursts before brownout.
- **Privacy by Default:** Ring-to-host optical links are physically directional (~2–35 cm) and frames include sequence + nonce replay checks.
- **Self-Hosted AI Sovereignty:** Works with local Ollama, vLLM, or llama.cpp endpoints — no cloud lock-in required.
- **Author & Rights:** Designed and authored by **Subrat Sahu**. © 2026 Subrat Sahu. All rights reserved.
