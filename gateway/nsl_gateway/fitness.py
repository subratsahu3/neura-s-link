"""Fitness, daily activity rings, recovery, sleep, and workout engine for Neura S Link.

Computes metrics off-ring (on the companion host) from compact 16-byte NSL v1 fitness frames
to keep ring power inside the microwatt ambient-light budget.
"""

from __future__ import annotations

from enum import IntEnum
import struct
from typing import Any


class ActivityState(IntEnum):
    REST = 0
    WALK = 1
    RUN = 2
    WORKOUT = 3
    SLEEP = 4


FITNESS_PAYLOAD_FMT = ">HHHBBBBhBBB"  # 15 bytes + 1 reserved = 16 bytes
FITNESS_PAYLOAD_SIZE = 16

FITNESS_PRESETS: dict[str, dict[str, Any]] = {
    "desk_day": {
        "steps": 6420,
        "active_kcal": 310,
        "exercise_min": 22,
        "stand_hours": 9,
        "hr_bpm": 70,
        "resting_hr_bpm": 58,
        "hrv_ms": 58,
        "spo2_pct": 98,
        "temp_delta_c": 0.05,
        "sleep_hours": 7.2,
        "deep_sleep_pct": 21,
        "rem_sleep_pct": 23,
        "activity_state": "walk",
        "workout_active": False,
        "lux": 500,
    },
    "morning_run": {
        "steps": 11250,
        "active_kcal": 580,
        "exercise_min": 42,
        "stand_hours": 11,
        "hr_bpm": 148,
        "resting_hr_bpm": 56,
        "hrv_ms": 66,
        "spo2_pct": 98,
        "temp_delta_c": 0.25,
        "sleep_hours": 7.8,
        "deep_sleep_pct": 23,
        "rem_sleep_pct": 24,
        "activity_state": "run",
        "workout_active": True,
        "lux": 10000,
    },
    "hiit_outdoor": {
        "steps": 9840,
        "active_kcal": 710,
        "exercise_min": 48,
        "stand_hours": 12,
        "hr_bpm": 172,
        "resting_hr_bpm": 55,
        "hrv_ms": 48,
        "spo2_pct": 97,
        "temp_delta_c": 0.40,
        "sleep_hours": 7.0,
        "deep_sleep_pct": 19,
        "rem_sleep_pct": 22,
        "activity_state": "workout",
        "workout_active": True,
        "lux": 25000,
    },
    "recovery_sleep": {
        "steps": 2100,
        "active_kcal": 110,
        "exercise_min": 5,
        "stand_hours": 5,
        "hr_bpm": 56,
        "resting_hr_bpm": 56,
        "hrv_ms": 74,
        "spo2_pct": 99,
        "temp_delta_c": -0.10,
        "sleep_hours": 8.3,
        "deep_sleep_pct": 25,
        "rem_sleep_pct": 25,
        "activity_state": "sleep",
        "workout_active": False,
        "lux": 40,
    },
}

ACTIVITY_MAP = {
    "rest": ActivityState.REST,
    "walk": ActivityState.WALK,
    "run": ActivityState.RUN,
    "workout": ActivityState.WORKOUT,
    "sleep": ActivityState.SLEEP,
}


def compute_hr_zone(hr_bpm: int, age: int = 30) -> dict[str, Any]:
    """5-zone heart rate model based on estimated HRmax = 220 - age."""
    safe_age = max(12, min(95, int(age)))
    hr_max = 220 - safe_age
    pct = (hr_bpm / hr_max) * 100.0
    if pct < 50:
        zone, label, cue = 0, "Rest / Recovery", "none"
    elif pct < 60:
        zone, label, cue = 1, "Zone 1 • Warm-Up", "tap"
    elif pct < 70:
        zone, label, cue = 2, "Zone 2 • Fat Burn", "pulse_wave"
    elif pct < 80:
        zone, label, cue = 3, "Zone 3 • Aerobic", "double_tap"
    elif pct < 90:
        zone, label, cue = 4, "Zone 4 • Threshold", "triple_alert"
    else:
        zone, label, cue = 5, "Zone 5 • Peak", "triple_alert"
    return {
        "zone": zone,
        "label": label,
        "pct_max": round(pct, 1),
        "hr_max": hr_max,
        "haptic_cue": cue,
    }


def compute_sleep_summary(
    sleep_hours: float,
    deep_pct: float = 21.0,
    rem_pct: float = 23.0,
    hrv_ms: float = 58.0,
) -> dict[str, Any]:
    """Estimate sleep stages and 0-100 sleep score."""
    hours = max(0.0, min(14.0, float(sleep_hours)))
    deep = max(5.0, min(40.0, float(deep_pct)))
    rem = max(5.0, min(40.0, float(rem_pct)))
    awake = 6.0 if hours >= 6.5 else 11.0
    light = max(10.0, 100.0 - deep - rem - awake)

    dur_score = min(45.0, (hours / 8.0) * 45.0)
    stage_score = min(35.0, ((deep / 20.0) * 18.0) + ((rem / 22.0) * 17.0))
    hrv_bonus = min(20.0, (max(20.0, min(100.0, hrv_ms)) / 75.0) * 20.0)
    score = round(max(0.0, min(100.0, dur_score + stage_score + hrv_bonus)))

    return {
        "score": int(score),
        "duration_hours": round(hours, 1),
        "stages_pct": {
            "deep": round(deep, 1),
            "rem": round(rem, 1),
            "light": round(light, 1),
            "awake": round(awake, 1),
        },
        "deep_min": round(hours * 60 * deep / 100.0),
        "rem_min": round(hours * 60 * rem / 100.0),
    }


def compute_readiness_score(
    hrv_ms: float,
    resting_hr_bpm: int,
    spo2_pct: int,
    temp_delta_c: float,
    sleep_score: int,
) -> dict[str, Any]:
    """Composite recovery/readiness score (0-100) from HRV, RHR, SpO2, skin temp, and sleep."""
    hrv_component = max(0.0, min(30.0, (hrv_ms / 70.0) * 30.0))
    rhr_penalty = max(0.0, (resting_hr_bpm - 58) * 0.7)
    rhr_component = max(0.0, 20.0 - rhr_penalty)
    spo2_component = 15.0 if spo2_pct >= 96 else max(0.0, 15.0 - (96 - spo2_pct) * 3.0)
    temp_penalty = max(0.0, abs(temp_delta_c) - 0.3) * 10.0
    temp_component = max(0.0, 10.0 - temp_penalty)
    sleep_component = (sleep_score / 100.0) * 25.0

    score = int(
        round(
            max(
                0.0,
                min(100.0, hrv_component + rhr_component + spo2_component + temp_component + sleep_component),
            )
        )
    )
    if score >= 82:
        status = "Peak Ready"
    elif score >= 65:
        status = "Good to Train"
    elif score >= 45:
        status = "Light Activity"
    else:
        status = "Prioritize Rest"

    return {"score": score, "status": status}


def pack_fitness_snapshot(
    *,
    steps: int,
    active_kcal: int,
    exercise_min: int,
    stand_hours: int,
    hr_bpm: int,
    hrv_ms: int,
    spo2_pct: int,
    temp_delta_c: float,
    activity_state: ActivityState,
    sleep_score: int,
    workout_zone: int,
) -> bytes:
    """Pack a 16-byte binary FITNESS_SNAPSHOT payload for NSL v1 optical/BLE burst."""
    steps_u16 = max(0, min(65535, int(steps)))
    kcal_u16 = max(0, min(65535, int(active_kcal)))
    ex_u16 = max(0, min(65535, int(exercise_min)))
    stand_u8 = max(0, min(24, int(stand_hours)))
    hr_u8 = max(30, min(230, int(hr_bpm)))
    hrv_u8 = max(5, min(250, int(hrv_ms)))
    spo2_u8 = max(70, min(100, int(spo2_pct)))
    temp_i16 = max(-500, min(500, int(round(temp_delta_c * 100.0))))
    state_u8 = int(activity_state) & 0xFF
    sleep_u8 = max(0, min(100, int(sleep_score)))
    zone_u8 = max(0, min(5, int(workout_zone)))

    core = struct.pack(
        FITNESS_PAYLOAD_FMT,
        steps_u16,
        kcal_u16,
        ex_u16,
        stand_u8,
        hr_u8,
        hrv_u8,
        spo2_u8,
        temp_i16,
        state_u8,
        sleep_u8,
        zone_u8,
    )
    return core + b"\x00"  # 1 reserved byte -> 16 bytes total


def unpack_fitness_snapshot(payload: bytes) -> dict[str, Any]:
    if len(payload) != FITNESS_PAYLOAD_SIZE:
        raise ValueError(f"FITNESS_SNAPSHOT must be {FITNESS_PAYLOAD_SIZE} bytes, got {len(payload)}")
    (
        steps,
        active_kcal,
        exercise_min,
        stand_hours,
        hr_bpm,
        hrv_ms,
        spo2_pct,
        temp_i16,
        state_u8,
        sleep_score,
        zone_u8,
    ) = struct.unpack(FITNESS_PAYLOAD_FMT, payload[:15])
    return {
        "steps": steps,
        "active_kcal": active_kcal,
        "exercise_min": exercise_min,
        "stand_hours": stand_hours,
        "hr_bpm": hr_bpm,
        "hrv_ms": hrv_ms,
        "spo2_pct": spo2_pct,
        "temp_delta_c": round(temp_i16 / 100.0, 2),
        "activity_state": ActivityState(state_u8).name.lower()
        if state_u8 in ActivityState._value2member_map_
        else "rest",
        "sleep_score": sleep_score,
        "workout_zone": zone_u8,
    }


def analyze_fitness(params: dict[str, Any]) -> dict[str, Any]:
    """Compute daily Activity Rings, HR Zone, Sleep, Readiness & Ring Power Impact."""
    preset_name = str(params.get("preset", "")).strip().lower()
    base = dict(FITNESS_PRESETS.get(preset_name, FITNESS_PRESETS["desk_day"]))
    for key in (
        "steps",
        "active_kcal",
        "exercise_min",
        "stand_hours",
        "hr_bpm",
        "resting_hr_bpm",
        "hrv_ms",
        "spo2_pct",
        "temp_delta_c",
        "sleep_hours",
        "deep_sleep_pct",
        "rem_sleep_pct",
        "activity_state",
        "workout_active",
        "lux",
    ):
        if key in params and params[key] is not None:
            base[key] = params[key]

    steps = max(0, min(100000, int(base["steps"])))
    active_kcal = max(0, min(10000, int(base["active_kcal"])))
    exercise_min = max(0, min(600, int(base["exercise_min"])))
    stand_hours = max(0, min(24, int(base["stand_hours"])))
    move_goal = max(100, min(3000, int(params.get("move_goal_kcal", 500))))
    exercise_goal = max(10, min(180, int(params.get("exercise_goal_min", 30))))
    stand_goal = max(4, min(18, int(params.get("stand_goal_hours", 12))))

    hr_bpm = max(35, min(220, int(base["hr_bpm"])))
    resting_hr = max(35, min(120, int(base["resting_hr_bpm"])))
    hrv_ms = max(10, min(200, int(base["hrv_ms"])))
    spo2_pct = max(75, min(100, int(base["spo2_pct"])))
    temp_delta_c = max(-3.0, min(3.0, float(base["temp_delta_c"])))
    age = max(12, min(95, int(params.get("age", 30))))
    workout_active = bool(base["workout_active"])
    lux = max(0.0, float(base["lux"]))

    state_str = str(base["activity_state"]).strip().lower()
    activity_state = ACTIVITY_MAP.get(state_str, ActivityState.WALK)

    # Approximate stride distance (0.76 m avg stride)
    distance_km = round((steps * 0.76) / 1000.0, 2)
    hr_zone = compute_hr_zone(hr_bpm=hr_bpm, age=age)
    sleep = compute_sleep_summary(
        sleep_hours=float(base["sleep_hours"]),
        deep_pct=float(base["deep_sleep_pct"]),
        rem_pct=float(base["rem_sleep_pct"]),
        hrv_ms=hrv_ms,
    )
    readiness = compute_readiness_score(
        hrv_ms=hrv_ms,
        resting_hr_bpm=resting_hr,
        spo2_pct=spo2_pct,
        temp_delta_c=temp_delta_c,
        sleep_score=sleep["score"],
    )

    # Activity rings percentages (can exceed 100% visually, ring wraps/glows)
    move_pct = round((active_kcal / move_goal) * 100.0, 1)
    exercise_pct = round((exercise_min / exercise_goal) * 100.0, 1)
    stand_pct = round((stand_hours / stand_goal) * 100.0, 1)
    rings_closed = sum(1 for p in (move_pct, exercise_pct, stand_pct) if p >= 100.0)

    # Power impact on the light-harvesting ring
    # Background step counter (BMA400 hardware pedometer) adds only ~3.5 uW!
    # Continuous workout PPG (1 Hz HR + zone haptics) adds ~1,850 uW (sustainable outdoors or on 3 mAh cell bursts).
    step_sensor_uw = 3.5
    periodic_ppg_uw = 12.0
    temp_sensor_uw = 0.4
    if workout_active:
        sensor_draw_uw = 1850.0
        power_note = (
            "Outdoor light covers workout PPG!"
            if lux >= 8000
            else "Burst workout draws from storage buffer (recharge in daylight)."
        )
        workout_mode_recommended = True
    else:
        sensor_draw_uw = round(step_sensor_uw + periodic_ppg_uw + temp_sensor_uw, 1)
        power_note = "Zero-charge sustainable indefinitely in normal 500 lux office light."
        workout_mode_recommended = False

    # Build 16-byte NSL v1 binary FITNESS_SNAPSHOT payload
    snapshot_bytes = pack_fitness_snapshot(
        steps=steps,
        active_kcal=active_kcal,
        exercise_min=exercise_min,
        stand_hours=stand_hours,
        hr_bpm=hr_bpm,
        hrv_ms=hrv_ms,
        spo2_pct=spo2_pct,
        temp_delta_c=temp_delta_c,
        activity_state=activity_state,
        sleep_score=sleep["score"],
        workout_zone=hr_zone["zone"],
    )

    return {
        "rings": {
            "move": {"value": active_kcal, "goal": move_goal, "unit": "kcal", "pct": move_pct},
            "exercise": {"value": exercise_min, "goal": exercise_goal, "unit": "min", "pct": exercise_pct},
            "stand": {"value": stand_hours, "goal": stand_goal, "unit": "hrs", "pct": stand_pct},
            "closed_count": rings_closed,
        },
        "metrics": {
            "steps": steps,
            "distance_km": distance_km,
            "hr_bpm": hr_bpm,
            "resting_hr_bpm": resting_hr,
            "hrv_ms": hrv_ms,
            "spo2_pct": spo2_pct,
            "temp_delta_c": round(temp_delta_c, 2),
            "activity_state": activity_state.name.lower(),
            "workout_active": workout_active,
        },
        "hr_zone": hr_zone,
        "sleep": sleep,
        "readiness": readiness,
        "power_impact": {
            "fitness_draw_uw": sensor_draw_uw,
            "hardware_pedometer_uw": step_sensor_uw,
            "workout_mode_active": workout_mode_recommended,
            "note": power_note,
        },
        "capabilities": {
            "supported_on_ring": [
                "Steps & distance (BMA400 hardware counter)",
                "HR, RHR & HRV (finger artery PPG)",
                "SpO2 blood oxygen & skin temp trend",
                "Move / Exercise / Stand rings",
                "Sleep stages & Readiness score (off-ring AI)",
                "HR Zone haptic + LED cues",
            ],
            "needs_companion_phone_or_v2": [
                "GPS route mapping (uses phone GPS)",
                "Single-lead ECG (requires v2 top conductive bezel)",
                "Continuous always-on display (no screen; haptic cues instead)",
            ],
        },
        "packet_payload_hex": snapshot_bytes.hex(),
        "packet_payload_bytes": len(snapshot_bytes),
    }
