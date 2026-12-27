"""Heartbeat (PPG) and Breath (Respiration via RSA) measurement engine for Neura S Link.

Produces physically grounded pulse waveforms (systolic peak + dicrotic notch) and
respiratory cycles derived from Respiratory Sinus Arrhythmia (RSA) — zero extra
dedicated breath sensor power required on the ring.
"""

from __future__ import annotations

import math
import struct
from typing import Any

VITALS_PAYLOAD_FMT = ">BHHBBBhBB"  # 1+2+2+1+1+1+2+1+1 = 12 bytes
VITALS_PAYLOAD_SIZE = 12

VITALS_PRESETS: dict[str, dict[str, Any]] = {
    "calm": {
        "hr_bpm": 64,
        "resp_rate_brpm": 11.5,
        "hrv_ms": 68,
        "spo2_pct": 99,
        "temp_c": 36.4,
        "sqi_pct": 96,
        "label": "Calm Baseline",
    },
    "focus": {
        "hr_bpm": 74,
        "resp_rate_brpm": 14.5,
        "hrv_ms": 52,
        "spo2_pct": 98,
        "temp_c": 36.5,
        "sqi_pct": 94,
        "label": "Focused Desk",
    },
    "post_run": {
        "hr_bpm": 122,
        "resp_rate_brpm": 22.0,
        "hrv_ms": 34,
        "spo2_pct": 97,
        "temp_c": 37.1,
        "sqi_pct": 84,
        "label": "Post-Run Recovery",
    },
    "stress": {
        "hr_bpm": 96,
        "resp_rate_brpm": 19.5,
        "hrv_ms": 28,
        "spo2_pct": 98,
        "temp_c": 36.2,
        "sqi_pct": 91,
        "label": "Elevated Stress",
    },
    "sleep": {
        "hr_bpm": 54,
        "resp_rate_brpm": 10.0,
        "hrv_ms": 78,
        "spo2_pct": 98,
        "temp_c": 36.1,
        "sqi_pct": 97,
        "label": "Deep Sleep",
    },
}

BREATH_PACERS: dict[str, dict[str, Any]] = {
    "off": {"label": "Free Breathing", "pattern": None, "target_brpm": None},
    "box": {"label": "Box 4-4-4-4", "pattern": [4, 4, 4, 4], "target_brpm": 3.75},
    "relax_478": {"label": "4-7-8 Relax", "pattern": [4, 7, 8, 0], "target_brpm": 3.16},
    "resonant": {"label": "Resonant 5-5 (6/min)", "pattern": [5, 0, 5, 0], "target_brpm": 6.0},
}


def classify_heartbeat(hr_bpm: float) -> dict[str, str]:
    if hr_bpm < 50:
        return {"status": "Low / Brady", "level": "warn"}
    if hr_bpm <= 69:
        return {"status": "Resting Optimal", "level": "ok"}
    if hr_bpm <= 95:
        return {"status": "Normal", "level": "ok"}
    if hr_bpm <= 115:
        return {"status": "Elevated", "level": "warn"}
    return {"status": "High / Exertion", "level": "alert"}


def classify_breath(resp_rate_brpm: float) -> dict[str, str]:
    if resp_rate_brpm < 8.0:
        return {"status": "Deep Slow", "level": "info"}
    if resp_rate_brpm <= 16.0:
        return {"status": "Calm Optimal", "level": "ok"}
    if resp_rate_brpm <= 20.0:
        return {"status": "Normal", "level": "ok"}
    return {"status": "Rapid / Elevated", "level": "warn"}


def compute_coherence_score(hrv_ms: float, resp_rate_brpm: float, sqi_pct: int) -> int:
    """Estimate cardiorespiratory coherence (0-100) from HRV & slow steady breathing."""
    hrv_pts = max(0.0, min(50.0, (hrv_ms / 75.0) * 50.0))
    # Peak RSA resonance occurs near 5.5 - 12 breaths/min
    if 5.0 <= resp_rate_brpm <= 13.0:
        breath_pts = 35.0
    else:
        breath_pts = max(5.0, 35.0 - abs(resp_rate_brpm - 10.0) * 2.2)
    sqi_pts = max(0.0, min(15.0, (sqi_pct / 100.0) * 15.0))
    return int(round(max(0.0, min(100.0, hrv_pts + breath_pts + sqi_pts))))


def synthesize_ppg_waveform(
    hr_bpm: float,
    resp_rate_brpm: float,
    duration_s: float = 8.0,
    sample_rate_hz: int = 25,
) -> dict[str, list[float]]:
    """Synthesize realistic finger-artery PPG + RSA respiratory envelope samples."""
    total = max(25, min(400, int(round(duration_s * sample_rate_hz))))
    beat_period = 60.0 / max(35.0, min(210.0, hr_bpm))
    resp_period = 60.0 / max(3.0, min(40.0, resp_rate_brpm))

    t_list: list[float] = []
    ppg_list: list[float] = []
    breath_list: list[float] = []

    for i in range(total):
        t = i / sample_rate_hz
        resp_phase = (2.0 * math.pi * t) / resp_period
        breath_val = 0.5 + 0.5 * math.sin(resp_phase - math.pi / 2.0)  # 0=exhale, 1=inhale

        # RSA modulates instantaneous beat period slightly with breathing
        local_period = beat_period * (1.0 - 0.045 * math.sin(resp_phase))
        phi = (t % local_period) / local_period  # 0..1 within cardiac cycle

        # Systolic upstroke + main peak (phi~0.18) + dicrotic notch dip (phi~0.36) + diastolic wave (phi~0.46)
        systolic = 0.92 * math.exp(-(((phi - 0.19) / 0.065) ** 2))
        diastolic = 0.34 * math.exp(-(((phi - 0.44) / 0.11) ** 2))
        baseline_mod = 0.09 * math.sin(resp_phase)
        ppg_val = systolic + diastolic + baseline_mod

        t_list.append(round(t, 3))
        ppg_list.append(round(ppg_val, 3))
        breath_list.append(round(breath_val, 3))

    return {"t_s": t_list, "ppg": ppg_list, "breath": breath_list}


def pack_vitals_stream(
    *,
    hr_bpm: int,
    ibi_ms: int,
    resp_rate_brpm: float,
    hrv_ms: int,
    spo2_pct: int,
    sqi_pct: int,
    temp_c: float,
    breath_phase_pct: int,
    flags: int = 0,
) -> bytes:
    """Pack a compact 12-byte VITALS_STREAM payload for NSL v1 optical/BLE transfer."""
    hr_u8 = max(30, min(230, int(hr_bpm)))
    ibi_u16 = max(250, min(2000, int(ibi_ms)))
    resp_x10_u16 = max(30, min(450, int(round(resp_rate_brpm * 10.0))))
    hrv_u8 = max(5, min(250, int(hrv_ms)))
    spo2_u8 = max(70, min(100, int(spo2_pct)))
    sqi_u8 = max(0, min(100, int(sqi_pct)))
    temp_x100_i16 = max(2500, min(4500, int(round(temp_c * 100.0))))
    phase_u8 = max(0, min(100, int(breath_phase_pct)))
    flags_u8 = int(flags) & 0xFF
    return struct.pack(
        VITALS_PAYLOAD_FMT,
        hr_u8,
        ibi_u16,
        resp_x10_u16,
        hrv_u8,
        spo2_u8,
        sqi_u8,
        temp_x100_i16,
        phase_u8,
        flags_u8,
    )


def unpack_vitals_stream(payload: bytes) -> dict[str, Any]:
    if len(payload) != VITALS_PAYLOAD_SIZE:
        raise ValueError(f"VITALS_STREAM must be {VITALS_PAYLOAD_SIZE} bytes, got {len(payload)}")
    (
        hr_bpm,
        ibi_ms,
        resp_x10,
        hrv_ms,
        spo2_pct,
        sqi_pct,
        temp_x100,
        phase_pct,
        flags,
    ) = struct.unpack(VITALS_PAYLOAD_FMT, payload)
    return {
        "hr_bpm": hr_bpm,
        "ibi_ms": ibi_ms,
        "resp_rate_brpm": round(resp_x10 / 10.0, 1),
        "hrv_ms": hrv_ms,
        "spo2_pct": spo2_pct,
        "sqi_pct": sqi_pct,
        "temp_c": round(temp_x100 / 100.0, 2),
        "breath_phase_pct": phase_pct,
        "flags": flags,
    }


def measure_vitals(params: dict[str, Any]) -> dict[str, Any]:
    """Run a heartbeat + breath measurement burst and compute derived cardiorespiratory metrics."""
    preset_name = str(params.get("preset", "")).strip().lower()
    base = dict(VITALS_PRESETS.get(preset_name, VITALS_PRESETS["calm"]))
    for key in ("hr_bpm", "resp_rate_brpm", "hrv_ms", "spo2_pct", "temp_c", "sqi_pct"):
        if key in params and params[key] is not None:
            base[key] = params[key]

    hr_bpm = max(35.0, min(200.0, float(base["hr_bpm"])))
    resp_rate_brpm = max(3.0, min(40.0, float(base["resp_rate_brpm"])))
    hrv_ms = max(10, min(200, int(base["hrv_ms"])))
    spo2_pct = max(75, min(100, int(base["spo2_pct"])))
    temp_c = max(30.0, min(42.0, float(base["temp_c"])))
    sqi_pct = max(0, min(100, int(base["sqi_pct"])))
    pacer_id = str(params.get("pacer", "off")).strip().lower()
    pacer = BREATH_PACERS.get(pacer_id, BREATH_PACERS["off"])

    ibi_ms = int(round(60000.0 / hr_bpm))
    hr_info = classify_heartbeat(hr_bpm)
    breath_info = classify_breath(resp_rate_brpm)
    coherence = compute_coherence_score(hrv_ms=hrv_ms, resp_rate_brpm=resp_rate_brpm, sqi_pct=sqi_pct)
    waveforms = synthesize_ppg_waveform(hr_bpm=hr_bpm, resp_rate_brpm=resp_rate_brpm, duration_s=8.0, sample_rate_hz=25)

    # Energy cost for one 10-second optical PPG heartbeat + breath capture burst
    burst_energy_mj = round(1.8 * 10.0, 1)  # 1.8 mW * 10 s = 18 mJ (5 uWh)
    burst_energy_uwh = round(burst_energy_mj / 3.6, 2)

    payload = pack_vitals_stream(
        hr_bpm=int(round(hr_bpm)),
        ibi_ms=ibi_ms,
        resp_rate_brpm=resp_rate_brpm,
        hrv_ms=hrv_ms,
        spo2_pct=spo2_pct,
        sqi_pct=sqi_pct,
        temp_c=temp_c,
        breath_phase_pct=50,
        flags=1 if pacer_id != "off" else 0,
    )

    return {
        "preset": preset_name or "custom",
        "heartbeat": {
            "hr_bpm": round(hr_bpm, 1),
            "ibi_ms": ibi_ms,
            "hrv_ms": hrv_ms,
            "spo2_pct": spo2_pct,
            "sqi_pct": sqi_pct,
            "status": hr_info["status"],
            "level": hr_info["level"],
        },
        "breath": {
            "resp_rate_brpm": round(resp_rate_brpm, 1),
            "cycle_seconds": round(60.0 / resp_rate_brpm, 2),
            "status": breath_info["status"],
            "level": breath_info["level"],
            "extraction_method": "PPG Respiratory Sinus Arrhythmia (0 µW extra sensor)",
            "pacer_id": pacer_id,
            "pacer": pacer,
        },
        "coherence_score": coherence,
        "temp_c": round(temp_c, 2),
        "power_cost": {
            "burst_duration_s": 10,
            "burst_energy_uwh": burst_energy_uwh,
            "extra_breath_sensor_uw": 0.0,
            "note": "Breath rate is derived from the same optical PPG pulse wave.",
        },
        "waveforms": waveforms,
        "packet_payload_hex": payload.hex(),
        "packet_payload_bytes": len(payload),
    }
