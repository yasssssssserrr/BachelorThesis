"""CO2e and operational energy accounting for CasablancaBox multimodal scenarios.

Emission factors reflect Morocco's ONEE electricity grid (~577 g CO2e/kWh, Ember 2024)
for electrified Tramway T1-T4, ONCF's renewable-blended rail traction (~420 g CO2e/kWh),
and DEFRA/UITP urban diesel bus and private car passenger-km intensities.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from casablanca_eval.metrics import MODALITIES, ComparisonResult, ScenarioResult

# Operational well-to-wheel g CO2e per passenger-km (pkm) — 2024 ONEE grid (577 g CO2e/kWh)
EMISSION_FACTORS_G_PER_PKM: Dict[str, float] = {
    "Walking": 0.0,
    "CyclingRentalBike": 0.0,
    "CarDriving": 171.0,  # Urban passenger car (~1.25 avg occupancy, DEFRA/EEA)
    "PetitTaxi": 135.0,   # Red Petit Taxi (Dacia Logan diesel, ~1.3 avg pax incl. cruising)
    "GrandTaxi": 48.0,    # White Grand Taxi (6-seat Dacia Lodgy collective diesel, ~4.5 avg pax)
    "Bus": 82.0,          # Urban diesel bus / articulated BRT (DEFRA/UITP)
    "Tram": 41.0,         # Alstom Citadis on Morocco ONEE grid (71 Wh/pkm * 577 g/kWh)
    "Train": 28.0,        # ONCF Z2M-TNR electric rail (66 Wh/pkm * ~420 g/kWh renewable-blended)
}

# 2030 Morocco 52% Renewables Grid Sensitivity (~300 g CO2e/kWh)
EMISSION_FACTORS_2030_G_PER_PKM: Dict[str, float] = {
    "Walking": 0.0,
    "CyclingRentalBike": 0.0,
    "CarDriving": 171.0,
    "PetitTaxi": 135.0,
    "GrandTaxi": 48.0,
    "Bus": 82.0,
    "Tram": 21.3,         # 71 Wh/pkm * 300 g/kWh (2030 Morocco 52% renewables target)
    "Train": 19.8,        # 66 Wh/pkm * 300 g/kWh
}

# Operational traction energy in Wh per passenger-km (pkm)
ENERGY_WH_PER_PKM: Dict[str, float] = {
    "Walking": 0.0,
    "CyclingRentalBike": 0.0,
    "CarDriving": 680.0,
    "PetitTaxi": 530.0,
    "GrandTaxi": 185.0,
    "Bus": 310.0,
    "Tram": 71.0,
    "Train": 66.0,
}

# Default fallback mean distances (m) if mode_mean_length_m is missing
_FALLBACK_LENGTH_M: Dict[str, float] = {
    "Walking": 600.0,
    "CyclingRentalBike": 2500.0,
    "CarDriving": 3200.0,
    "PetitTaxi": 3000.0,
    "GrandTaxi": 4200.0,
    "Bus": 3800.0,
    "Tram": 3200.0,
    "Train": 5200.0,
}


def compute_scenario_emissions(result: ScenarioResult) -> Dict[str, Any]:
    """Compute passenger-km, CO2e (kg), and operational energy (kWh) for one ScenarioResult."""
    by_mode: Dict[str, Dict[str, float]] = {}
    total_pkm = 0.0
    total_co2_g = 0.0
    total_co2_2030_g = 0.0
    total_energy_wh = 0.0
    electrified_pkm = 0.0

    for m in MODALITIES:
        count = int(result.mode_counts.get(m, 0))
        mean_m = result.mode_mean_length_m.get(m)
        if mean_m is None or pd.isna(mean_m):
            mean_m = _FALLBACK_LENGTH_M[m] if count > 0 else 0.0
        pkm = (count * float(mean_m)) / 1000.0
        co2_g = pkm * EMISSION_FACTORS_G_PER_PKM[m]
        co2_2030_g = pkm * EMISSION_FACTORS_2030_G_PER_PKM[m]
        energy_wh = pkm * ENERGY_WH_PER_PKM[m]

        total_pkm += pkm
        total_co2_g += co2_g
        total_co2_2030_g += co2_2030_g
        total_energy_wh += energy_wh
        if m in ("Tram", "Train"):
            electrified_pkm += pkm

        by_mode[m] = {
            "pkm": round(pkm, 2),
            "co2_kg": round(co2_g / 1000.0, 3),
            "co2_2030_kg": round(co2_2030_g / 1000.0, 3),
            "energy_kwh": round(energy_wh / 1000.0, 3),
        }

    total_co2_kg = total_co2_g / 1000.0
    total_co2_2030_kg = total_co2_2030_g / 1000.0
    total_energy_kwh = total_energy_wh / 1000.0
    co2_g_per_trip = (total_co2_g / result.total_trips) if result.total_trips > 0 else 0.0
    co2_g_per_pkm = (total_co2_g / total_pkm) if total_pkm > 0 else 0.0
    co2_2030_g_per_pkm = (total_co2_2030_g / total_pkm) if total_pkm > 0 else 0.0
    elec_share = (electrified_pkm / total_pkm * 100.0) if total_pkm > 0 else 0.0

    return {
        "scenario": result.name,
        "total_pkm": round(total_pkm, 2),
        "total_co2_kg": round(total_co2_kg, 2),
        "total_co2_2030_kg": round(total_co2_2030_kg, 2),
        "co2_g_per_trip": round(co2_g_per_trip, 1),
        "co2_g_per_pkm": round(co2_g_per_pkm, 1),
        "co2_2030_g_per_pkm": round(co2_2030_g_per_pkm, 1),
        "total_energy_kwh": round(total_energy_kwh, 2),
        "electrified_transit_pkm_share_pct": round(elec_share, 2),
        "by_mode": by_mode,
    }


def compare_emissions(comparison: ComparisonResult) -> Tuple[pd.DataFrame, str]:
    """Aggregate CO2e and energy metrics across scenarios and replications."""
    rows: List[Dict[str, Any]] = []
    for scenario_name, runs in comparison.scenario_results.items():
        if not runs:
            continue
        ems = [compute_scenario_emissions(r) for r in runs]
        n = len(ems)
        co2_vals = [e["total_co2_kg"] for e in ems]
        co2_2030_vals = [e["total_co2_2030_kg"] for e in ems]
        pkm_vals = [e["total_pkm"] for e in ems]
        g_pkm_vals = [e["co2_g_per_pkm"] for e in ems]
        g_pkm_2030_vals = [e["co2_2030_g_per_pkm"] for e in ems]
        g_trip_vals = [e["co2_g_per_trip"] for e in ems]
        en_vals = [e["total_energy_kwh"] for e in ems]
        car_co2 = [e["by_mode"]["CarDriving"]["co2_kg"] for e in ems]
        taxi_co2 = [e["by_mode"]["PetitTaxi"]["co2_kg"] + e["by_mode"]["GrandTaxi"]["co2_kg"] for e in ems]
        bus_co2 = [e["by_mode"]["Bus"]["co2_kg"] for e in ems]
        rail_co2 = [e["by_mode"]["Tram"]["co2_kg"] + e["by_mode"]["Train"]["co2_kg"] for e in ems]

        row: Dict[str, Any] = {
            "scenario": scenario_name,
            "replications": n,
            "total_pkm": round(float(np.mean(pkm_vals)), 1),
            "total_co2_kg": round(float(np.mean(co2_vals)), 2),
            "total_co2_kg_sd": round(float(np.std(co2_vals, ddof=1)), 2) if n > 1 else None,
            "total_co2_2030_kg": round(float(np.mean(co2_2030_vals)), 2),
            "co2_g_per_trip": round(float(np.mean(g_trip_vals)), 1),
            "co2_g_per_pkm": round(float(np.mean(g_pkm_vals)), 1),
            "co2_2030_g_per_pkm": round(float(np.mean(g_pkm_2030_vals)), 1),
            "total_energy_kwh": round(float(np.mean(en_vals)), 2),
            "car_co2_kg": round(float(np.mean(car_co2)), 2),
            "taxi_co2_kg": round(float(np.mean(taxi_co2)), 2),
            "bus_co2_kg": round(float(np.mean(bus_co2)), 2),
            "rail_co2_kg": round(float(np.mean(rail_co2)), 2),
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    if df.empty:
        return df, "# Emissions Comparison\n\nNo scenario outputs found.\n"

    ref_scen = "legacy_s1_minimal" if "legacy_s1_minimal" in set(df["scenario"]) else df["scenario"].iloc[0]
    ref_co2 = float(df[df["scenario"] == ref_scen]["total_co2_kg"].iloc[0])
    ref_gpkm = float(df[df["scenario"] == ref_scen]["co2_g_per_pkm"].iloc[0])

    df["co2_saved_vs_legacy_kg"] = (ref_co2 - df["total_co2_kg"]).round(2)
    df["co2_intensity_delta_pct"] = (
        ((df["co2_g_per_pkm"] - ref_gpkm) / ref_gpkm * 100.0).round(2) if ref_gpkm > 0 else 0.0
    )

    lines = [
        "# CasablancaBox — Operational CO₂e & Energy Accounting (07:00–10:00)",
        "",
        "| Scenario | Total pkm | CO₂e 2024 (kg) | g CO₂e/pkm (2024) | g CO₂e/pkm (2030 52% RE) | Energy (kWh) | Car / Taxi / Bus / Rail CO₂e (kg) | Intensity vs. Legacy |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for _, r in df.iterrows():
        sd = f" ± {r['total_co2_kg_sd']:.1f}" if pd.notna(r.get("total_co2_kg_sd")) else ""
        delta = f"{r['co2_intensity_delta_pct']:+.1f}%"
        lines.append(
            f"| `{r['scenario']}` | {r['total_pkm']:.0f} | {r['total_co2_kg']:.1f}{sd} | "
            f"{r['co2_g_per_pkm']:.1f} | {r['co2_2030_g_per_pkm']:.1f} | {r['total_energy_kwh']:.1f} | "
            f"{r['car_co2_kg']:.1f} / {r['taxi_co2_kg']:.1f} / {r['bus_co2_kg']:.1f} / {r['rail_co2_kg']:.1f} | {delta} |"
        )
    lines.extend(
        [
            "",
            "*Emission factors: Private Car 171 g/pkm, Red Petit Taxi 135 g/pkm (Dacia Logan), White Grand Taxi 48 g/pkm (6-seat Dacia Lodgy), "
            "Diesel Bus/BW 82 g/pkm, Electrified Tram T1–T4 41 → 21.3 g/pkm (2024 ONEE 577 → 2030 52% RE 300 g/kWh), "
            "ONCF TNR 28 → 19.8 g/pkm, Walk/Bike 0 g/pkm operational.*",
            "",
        ]
    )
    return df, "\n".join(lines)
