"""Empirical validation of CasablancaBox outputs against published Casa Transports / PDU / ONCF benchmarks."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

from casablanca_eval.metrics import ComparisonResult

# Published corridor-level reference ranges (Official PDU Grand Casablanca EMD & Casa Transports 2024-2025)
EMPIRICAL_BENCHMARKS: List[Dict[str, Any]] = [
    {
        "mode": "Walking",
        "cmp_key": "walking_pct",
        "label": "Walking",
        "low_pct": 38.0,
        "high_pct": 53.0,
        "midpoint_pct": 45.5,
        "source": "PDU Grand Casablanca EMD household survey (~53% citywide, ~42–50% transit corridor)",
    },
    {
        "mode": "CarDriving",
        "cmp_key": "car_pct",
        "label": "Private Car",
        "low_pct": 11.0,
        "high_pct": 18.0,
        "midpoint_pct": 14.5,
        "source": "PDU Grand Casablanca EMD official private-car share (~14.5%)",
    },
    {
        "mode": "PetitTaxi",
        "cmp_key": "petit_taxi_pct",
        "label": "Petit Taxi (Red)",
        "low_pct": 7.0,
        "high_pct": 14.0,
        "midpoint_pct": 10.3,
        "source": "PDU Grand Casablanca EMD (~10.3% urban red metered taxi share, ~8,500 cabs)",
    },
    {
        "mode": "GrandTaxi",
        "cmp_key": "grand_taxi_pct",
        "label": "Grand Taxi (White)",
        "low_pct": 3.0,
        "high_pct": 8.0,
        "midpoint_pct": 5.2,
        "source": "PDU Grand Casablanca EMD (~5.2% collective white taxi share, 6-seat Dacia Lodgy)",
    },
    {
        "mode": "Bus",
        "cmp_key": "bus_pct",
        "label": "Bus & Casabusway (BW1/BW2)",
        "low_pct": 11.0,
        "high_pct": 21.0,
        "midpoint_pct": 16.0,
        "source": "Alsa Casabus + Casa Transports Casabusway BW1/BW2 corridor share",
    },
    {
        "mode": "CyclingRentalBike",
        "cmp_key": "shared_bike_pct",
        "label": "Shared Bike (Pilot)",
        "low_pct": 0.0,
        "high_pct": 8.0,
        "midpoint_pct": 3.5,
        "source": "Casablanca two-wheeler / bike-share pilot sensitivity",
    },
    {
        "mode": "Tram",
        "cmp_key": "tram_pct",
        "label": "Casa Tramway (T1–T4)",
        "low_pct": 4.0,
        "high_pct": 12.0,
        "midpoint_pct": 8.0,
        "source": "Casa Transports / RATP Dev 2024–2025 (T1/T2 ~250k+/day + T3/T4 >20M/yr target)",
    },
    {
        "mode": "Train",
        "cmp_key": "train_pct",
        "label": "ONCF TNR (Al Bidaoui)",
        "low_pct": 0.4,
        "high_pct": 3.5,
        "midpoint_pct": 1.5,
        "source": "ONCF suburban commuter rail share across South-Central Casablanca stations",
    },
]


def validate_against_benchmarks(
    comparison: ComparisonResult,
    baseline_id: str = "baseline",
) -> Dict[str, Any]:
    """Compare simulated baseline modal split against published Casablanca PDU / Casa Transports ranges."""
    df = comparison.table
    if df.empty:
        return {"scenario": baseline_id, "modes": [], "within_range_count": 0, "mae_pp": None, "markdown": ""}

    match = df[df["scenario"] == baseline_id]
    row = match.iloc[0] if not match.empty else df.iloc[0]
    scen_name = str(row["scenario"])

    mode_reports: List[Dict[str, Any]] = []
    errors: List[float] = []
    within_count = 0

    for spec in EMPIRICAL_BENCHMARKS:
        sim_val = float(row.get(spec["cmp_key"], 0.0))
        lo, hi, mid = float(spec["low_pct"]), float(spec["high_pct"]), float(spec["midpoint_pct"])
        in_range = lo <= sim_val <= hi
        if in_range:
            within_count += 1
        err = abs(sim_val - mid)
        errors.append(err)
        mode_reports.append(
            {
                "mode": spec["mode"],
                "label": spec["label"],
                "simulated_pct": round(sim_val, 2),
                "benchmark_low_pct": lo,
                "benchmark_high_pct": hi,
                "benchmark_midpoint_pct": mid,
                "abs_error_pp": round(err, 2),
                "within_range": in_range,
                "source": spec["source"],
            }
        )

    mae = round(float(np.mean(errors)), 2) if errors else 0.0

    lines = [
        f"# Empirical Validation — `{scen_name}` vs. Casa Transports / PDU / ONCF Benchmarks",
        "",
        f"- **Modes within published corridor range:** {within_count} / {len(mode_reports)}",
        f"- **Mean Absolute Error (MAE vs. midpoint):** {mae:.2f} percentage points",
        "",
        "| Mode | Simulated (%) | Empirical Range (%) | Midpoint (%) | |Error| (pp) | Status | Benchmark Source |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in mode_reports:
        status = "PASS (in range)" if m["within_range"] else "OUTSIDE"
        lines.append(
            f"| {m['label']} | {m['simulated_pct']:.1f}% | {m['benchmark_low_pct']:.1f}–{m['benchmark_high_pct']:.1f}% | "
            f"{m['benchmark_midpoint_pct']:.1f}% | {m['abs_error_pp']:.1f} | {status} | {m['source']} |"
        )
    lines.append("")

    return {
        "scenario": scen_name,
        "within_range_count": within_count,
        "total_modes": len(mode_reports),
        "mae_pp": mae,
        "modes": mode_reports,
        "markdown": "\n".join(lines),
    }
