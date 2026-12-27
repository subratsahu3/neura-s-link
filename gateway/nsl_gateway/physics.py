"""Realistic ambient light harvesting, energy storage, and optical link simulator."""

from __future__ import annotations

import math
from typing import Any

# Luminous efficacy conversion approximations (mW/cm^2 per 1000 lux)
# Indoor LED/fluorescent has much less IR than sunlight, so lower irradiance/lux.
LIGHT_SOURCES: dict[str, dict[str, float]] = {
    "led_indoor": {"mw_cm2_per_klux": 0.30, "spectrum_match": 1.00},
    "fluorescent": {"mw_cm2_per_klux": 0.32, "spectrum_match": 0.96},
    "shade": {"mw_cm2_per_klux": 0.50, "spectrum_match": 0.88},
    "sunlight": {"mw_cm2_per_klux": 0.90, "spectrum_match": 0.78},
}

PV_TECH_EFFICIENCY: dict[str, float] = {
    "perovskite_indoor": 0.29,
    "asi_indoor": 0.20,
    "gaas_multi": 0.27,
}

STORAGE_MODELS: dict[str, dict[str, float]] = {
    "supercap_100mf": {
        "capacity_uwh": 73.0,  # 100 mF, 2.5V -> 1.0V usable
        "leakage_uw": 1.8,
        "charge_cap_uw": 10000.0,
    },
    "solid_state_thin_film_3mah": {
        "capacity_uwh": 10260.0,  # 3.0 mAh @ 3.8V, 90% DoD
        "leakage_uw": 0.4,
        "charge_cap_uw": 10000.0,
    },
}

PROFILES_AVG_UW: dict[str, float] = {
    "idle": 6.5,
    "balanced": 25.3,
    "active_ai": 58.0,
    "optical_burst": 42.0,
}

MPPT_EFFICIENCY = 0.82
ORIENTATION_FACTOR = 0.55


def compute_harvest_uw(
    lux: float,
    light_source: str = "led_indoor",
    pv_area_cm2: float = 2.2,
    pv_tech: str = "perovskite_indoor",
    orientation_factor: float = ORIENTATION_FACTOR,
    charge_cap_uw: float = 10000.0,
) -> tuple[float, float]:
    """Returns (raw_electrical_uw, net_stored_uw)."""
    lux_clamped = max(0.0, min(120000.0, float(lux)))
    area_clamped = max(0.2, min(8.0, float(pv_area_cm2)))
    orient = max(0.05, min(1.0, float(orientation_factor)))

    src = LIGHT_SOURCES.get(light_source, LIGHT_SOURCES["led_indoor"])
    pce = PV_TECH_EFFICIENCY.get(pv_tech, PV_TECH_EFFICIENCY["perovskite_indoor"])

    irradiance_mw_cm2 = (lux_clamped / 1000.0) * src["mw_cm2_per_klux"]
    raw_mw = irradiance_mw_cm2 * area_clamped * orient * pce * src["spectrum_match"]
    raw_uw = raw_mw * 1000.0
    net_uw = min(charge_cap_uw, raw_uw * MPPT_EFFICIENCY)
    return round(raw_uw, 2), round(net_uw, 2)


def compute_optical_link(
    distance_cm: float = 10.0,
    angle_deg: float = 15.0,
    tx_peak_mw: float = 2.0,
    pd_area_mm2: float = 7.0,
    window_transmittance: float = 0.78,
) -> dict[str, Any]:
    """Lambertian m=1 IR 850 nm optical link budget."""
    d_cm = max(0.5, min(200.0, float(distance_cm)))
    d_m = d_cm / 100.0
    rad = math.radians(max(0.0, min(85.0, float(angle_deg))))
    cos_a = math.cos(rad)
    a_pd_m2 = max(0.5, float(pd_area_mm2)) * 1e-6

    # m=1 => (m+1)/(2*pi) = 1/pi
    p_tx_w = max(0.1, float(tx_peak_mw)) * 1e-3
    p_rx_w = p_tx_w * (a_pd_m2 / (math.pi * d_m * d_m)) * (cos_a**2) * window_transmittance
    p_rx_nw = p_rx_w * 1e9

    # Adaptive bitrate from received optical power
    if d_cm <= 8.0 and p_rx_nw >= 250.0:
        bitrate_kbps = 100.0
    elif d_cm <= 20.0 and p_rx_nw >= 50.0:
        bitrate_kbps = 50.0
    elif d_cm <= 35.0 and p_rx_nw >= 10.0:
        bitrate_kbps = 10.0
    else:
        bitrate_kbps = 0.0

    # Simple SNR proxy referenced to 1 nW optical noise floor at 10 kbps scaling with sqrt(BW)
    bw_factor = max(1.0, math.sqrt((bitrate_kbps if bitrate_kbps > 0 else 10.0) / 10.0))
    noise_nw = 1.0 * bw_factor
    snr_db = 10.0 * math.log10(max(p_rx_nw, 1e-6) / noise_nw)

    # Energy per bit during active TX pulse
    if bitrate_kbps > 0:
        energy_nj_per_bit = (p_tx_w * 1e9) / (bitrate_kbps * 1000.0)
        link_active = True
        recommended_transport = "optical"
    else:
        energy_nj_per_bit = 0.0
        link_active = False
        recommended_transport = "ble"

    return {
        "distance_cm": round(d_cm, 1),
        "angle_deg": round(float(angle_deg), 1),
        "rx_power_nw": round(p_rx_nw, 2),
        "snr_db": round(snr_db, 1),
        "bitrate_kbps": bitrate_kbps,
        "energy_nj_per_bit": round(energy_nj_per_bit, 1),
        "link_active": link_active,
        "recommended_transport": recommended_transport,
    }


def simulate_power_budget(params: dict[str, Any]) -> dict[str, Any]:
    """Run instantaneous power balance, optical link budget, and 24-hour SoC trajectory."""
    lux = float(params.get("lux", 500.0))
    light_source = str(params.get("light_source", "led_indoor"))
    pv_area_cm2 = float(params.get("pv_area_cm2", 2.2))
    pv_tech = str(params.get("pv_tech", "perovskite_indoor"))
    storage_type = str(params.get("storage_type", "solid_state_thin_film_3mah"))
    interaction_profile = str(params.get("interaction_profile", "balanced"))
    initial_soc_pct = max(0.0, min(100.0, float(params.get("initial_soc_pct", 68.0))))
    duration_hours = max(1, min(72, int(params.get("duration_hours", 24))))
    distance_cm = float(params.get("distance_cm", 10.0))
    angle_deg = float(params.get("angle_deg", 15.0))

    storage = STORAGE_MODELS.get(storage_type, STORAGE_MODELS["solid_state_thin_film_3mah"])
    load_uw = PROFILES_AVG_UW.get(interaction_profile, PROFILES_AVG_UW["balanced"])
    total_draw_uw = load_uw + storage["leakage_uw"]

    raw_uw, net_harvest_uw = compute_harvest_uw(
        lux=lux,
        light_source=light_source,
        pv_area_cm2=pv_area_cm2,
        pv_tech=pv_tech,
        charge_cap_uw=storage["charge_cap_uw"],
    )
    delta_uw = round(net_harvest_uw - total_draw_uw, 2)
    cap_uwh = storage["capacity_uwh"]
    energy_uwh = cap_uwh * (initial_soc_pct / 100.0)

    if delta_uw > 0.01:
        hours_to_full = round((cap_uwh - energy_uwh) / delta_uw, 2)
        hours_to_empty = None
        energy_positive = True
    elif delta_uw < -0.01:
        hours_to_full = None
        hours_to_empty = round(energy_uwh / abs(delta_uw), 2)
        energy_positive = False
    else:
        hours_to_full = None
        hours_to_empty = None
        energy_positive = True

    # Simulate realistic hourly cycle (diurnal variation when >= 100 lux)
    timeline: list[dict[str, Any]] = []
    cur_energy = energy_uwh
    for hour in range(duration_hours + 1):
        soc_pct = max(0.0, min(100.0, (cur_energy / cap_uwh) * 100.0))
        if hour < 8:
            # Evening / night dimming factor
            hour_factor = 0.15 if lux > 100 else 1.0
        elif 8 <= hour <= 18:
            hour_factor = 1.0
        else:
            hour_factor = 0.45
        eff_lux = lux * hour_factor
        _, eff_harvest = compute_harvest_uw(
            lux=eff_lux,
            light_source=light_source,
            pv_area_cm2=pv_area_cm2,
            pv_tech=pv_tech,
            charge_cap_uw=storage["charge_cap_uw"],
        )
        mode = (
            "CRITICAL"
            if soc_pct < 15.0
            else "DEEP_SLEEP"
            if soc_pct < 35.0
            else "SENSE"
            if soc_pct < 60.0
            else "ACTIVE_READY"
        )
        timeline.append(
            {
                "hour": hour,
                "lux": round(eff_lux, 1),
                "harvest_uw": eff_harvest,
                "draw_uw": round(total_draw_uw, 2),
                "soc_pct": round(soc_pct, 2),
                "mode": mode,
            }
        )
        cur_energy = max(0.0, min(cap_uwh, cur_energy + (eff_harvest - total_draw_uw)))

    optical = compute_optical_link(distance_cm=distance_cm, angle_deg=angle_deg)

    return {
        "inputs": {
            "lux": lux,
            "light_source": light_source,
            "pv_area_cm2": pv_area_cm2,
            "pv_tech": pv_tech,
            "storage_type": storage_type,
            "interaction_profile": interaction_profile,
            "initial_soc_pct": initial_soc_pct,
        },
        "harvest": {
            "raw_uw": raw_uw,
            "net_uw": net_harvest_uw,
            "mppt_efficiency": MPPT_EFFICIENCY,
        },
        "consumption": {
            "profile_uw": load_uw,
            "storage_leakage_uw": storage["leakage_uw"],
            "total_uw": round(total_draw_uw, 2),
        },
        "balance": {
            "delta_uw": delta_uw,
            "energy_positive": energy_positive,
            "capacity_uwh": cap_uwh,
            "hours_to_full": hours_to_full,
            "hours_to_empty": hours_to_empty,
            "dark_autonomy_hours": round(cap_uwh / total_draw_uw, 1),
        },
        "optical_link": optical,
        "timeline": timeline,
    }
