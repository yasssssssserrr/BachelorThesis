from pathlib import Path
import pandas as pd
import pytest

from casablanca_eval.emissions import (
    EMISSION_FACTORS_G_PER_PKM,
    compare_emissions,
    compute_scenario_emissions,
)
from casablanca_eval.metrics import ComparisonResult, ScenarioResult
from casablanca_eval.validation import EMPIRICAL_BENCHMARKS, validate_against_benchmarks


def _make_result(name: str, counts: dict, lengths: dict) -> ScenarioResult:
    total = sum(counts.values())
    shares = {k: (v / total * 100.0) if total > 0 else 0.0 for k, v in counts.items()}
    return ScenarioResult(
        name=name,
        input_dir=Path("."),
        total_trips=total,
        mode_counts=counts,
        mode_share_pct=shares,
        unknown_modality_trips=0,
        multimodal_trips=total - counts["Walking"],
        multimodal_share_pct=100.0 - shares["Walking"],
        mean_route_length_m=3000.0,
        median_route_length_m=2800.0,
        top_sequences=pd.Series(dtype=int),
        transit_occupancy=pd.DataFrame(),
        mode_mean_length_m=lengths,
    )


def test_compute_scenario_emissions_calculates_exact_pkm_co2_and_energy() -> None:
    res = _make_result(
        "baseline",
        {
            "Walking": 400,
            "CarDriving": 150,
            "PetitTaxi": 100,
            "GrandTaxi": 50,
            "Bus": 150,
            "CyclingRentalBike": 50,
            "Tram": 80,
            "Train": 20,
        },
        {
            "Walking": 500.0,
            "CarDriving": 3000.0,
            "PetitTaxi": 3000.0,
            "GrandTaxi": 4000.0,
            "Bus": 4000.0,
            "CyclingRentalBike": 2000.0,
            "Tram": 3500.0,
            "Train": 5000.0,
        },
    )
    em = compute_scenario_emissions(res)
    expected_co2_kg = (
        450 * 171 + 300 * 135 + 200 * 48 + 600 * 82 + 280 * 41 + 100 * 28
    ) / 1000.0
    assert em["total_co2_kg"] == pytest.approx(expected_co2_kg, abs=0.05)
    assert em["by_mode"]["PetitTaxi"]["co2_kg"] == pytest.approx(40.5, abs=0.05)
    assert em["by_mode"]["GrandTaxi"]["co2_kg"] == pytest.approx(9.6, abs=0.05)
    assert em["by_mode"]["Walking"]["co2_kg"] == 0.0
    assert em["total_energy_kwh"] > 0.0
    assert em["total_co2_2030_kg"] < em["total_co2_kg"]
    assert em["co2_2030_g_per_pkm"] < em["co2_g_per_pkm"]
    assert EMISSION_FACTORS_G_PER_PKM["GrandTaxi"] < EMISSION_FACTORS_G_PER_PKM["Bus"] < EMISSION_FACTORS_G_PER_PKM["PetitTaxi"] < EMISSION_FACTORS_G_PER_PKM["CarDriving"]


def test_compare_emissions_and_empirical_validation() -> None:
    lengths = {
        "Walking": 500.0,
        "CarDriving": 3000.0,
        "PetitTaxi": 3000.0,
        "GrandTaxi": 4000.0,
        "Bus": 4000.0,
        "CyclingRentalBike": 2000.0,
        "Tram": 3500.0,
        "Train": 5000.0,
    }
    legacy = _make_result(
        "legacy_s1_minimal",
        {"Walking": 450, "CarDriving": 200, "PetitTaxi": 130, "GrandTaxi": 50, "Bus": 100, "CyclingRentalBike": 30, "Tram": 40, "Train": 0},
        lengths,
    )
    baseline = _make_result(
        "baseline",
        {"Walking": 450, "CarDriving": 145, "PetitTaxi": 103, "GrandTaxi": 52, "Bus": 140, "CyclingRentalBike": 30, "Tram": 70, "Train": 10},
        lengths,
    )
    cmp_df = pd.DataFrame(
        [
            {"scenario": "legacy_s1_minimal", "replications": 1, "walking_pct": 45.0, "car_pct": 20.0, "petit_taxi_pct": 13.0, "grand_taxi_pct": 5.0, "bus_pct": 10.0, "shared_bike_pct": 3.0, "tram_pct": 4.0, "train_pct": 0.0},
            {"scenario": "baseline", "replications": 1, "walking_pct": 45.0, "car_pct": 14.5, "petit_taxi_pct": 10.3, "grand_taxi_pct": 5.2, "bus_pct": 14.0, "shared_bike_pct": 3.0, "tram_pct": 7.0, "train_pct": 1.0},
        ]
    )
    cmp_res = ComparisonResult(
        table=cmp_df,
        markdown="",
        scenario_results={"legacy_s1_minimal": [legacy], "baseline": [baseline]},
    )

    em_df, em_md = compare_emissions(cmp_res)
    assert len(em_df) == 2
    base_em = em_df[em_df["scenario"] == "baseline"].iloc[0]
    assert base_em["co2_saved_vs_legacy_kg"] > 0
    assert "CO2" in em_md or "CO₂" in em_md

    val = validate_against_benchmarks(cmp_res, baseline_id="baseline")
    assert val["scenario"] == "baseline"
    assert len(val["modes"]) == len(EMPIRICAL_BENCHMARKS)
    assert all(m["within_range"] for m in val["modes"])
    assert val["mae_pp"] < 3.0
    assert "Casa Transports" in val["markdown"]
