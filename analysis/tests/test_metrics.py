import json
from pathlib import Path

import pandas as pd
import pytest

from casablanca_eval.metrics import (
    compare_scenarios,
    evaluate_scenario,
    parse_sequence,
    summarize_transit_occupancy,
)


def test_parse_sequence_handles_json_delimited_underscore_empty_and_nan() -> None:
    assert parse_sequence(None) == []
    assert parse_sequence(float("nan")) == []
    assert parse_sequence("") == []
    assert parse_sequence("['Walking', 'Train', 'Walking']") == ["Walking", "Train", "Walking"]
    assert parse_sequence("Walking>Bus>Walking") == ["Walking", "Bus", "Walking"]
    assert parse_sequence("Walking_Bus_Walking") == ["Walking", "Bus", "Walking"]
    assert parse_sequence("Walking_CyclingRentalBike_Walking") == [
        "Walking",
        "CyclingRentalBike",
        "Walking",
    ]
    assert parse_sequence("Walking;CyclingRentalBike") == ["Walking", "CyclingRentalBike"]


def test_evaluate_preserves_unknown_modalities_in_total_and_computes_transfers(tmp_path: Path) -> None:
    (tmp_path / "Citizen_trips.csv").write_text(
        "StableId,RouteMainModality,RouteModalities,RouteLength\n"
        "1,Walking,Walking,300\n"
        "2,Bus,Walking_Bus_Walking,2000\n"
        "3,Train,Walking_Train_Walking,3500\n"
        "4,Ferry,Walking_Ferry_Walking,1200\n",
        encoding="utf-8",
    )

    result = evaluate_scenario(tmp_path, name="test_mixed")

    assert result.total_trips == 4
    assert result.mode_counts["Walking"] == 1
    assert result.mode_counts["Bus"] == 1
    assert result.mode_counts["Train"] == 1
    assert result.mode_counts["CyclingRentalBike"] == 0
    assert result.unknown_modality_trips == 1
    assert pytest.approx(result.multimodal_share_pct, abs=0.01) == 75.0
    assert pytest.approx(result.mean_route_length_m, abs=0.01) == 1750.0


def test_summarize_transit_occupancy_computes_dispatches_peak_mean_and_utilization() -> None:
    bus_df = pd.DataFrame(
        [
            {"stableid": 1, "line": "L300", "passengeramount": 0},
            {"stableid": 1, "line": "L300", "passengeramount": 10},
            {"stableid": 2, "line": "L300", "passengeramount": 5},
        ]
    )
    bus_summary = summarize_transit_occupancy(bus_df, mode="Bus", line_default="L300", capacity=105)
    assert bus_summary["vehicles_dispatched"] == 2
    assert bus_summary["peak_passengers"] == 10
    assert pytest.approx(bus_summary["mean_vehicle_peak_passengers"], abs=0.01) == 7.5
    assert pytest.approx(bus_summary["peak_utilization_pct"], abs=0.01) == (10 / 105) * 100

    empty_summary = summarize_transit_occupancy(
        pd.DataFrame(), mode="Tram (T1)", line_default="T1", capacity=256
    )
    assert empty_summary["vehicles_dispatched"] == 0
    assert empty_summary["peak_passengers"] == 0
    assert empty_summary["peak_utilization_pct"] is None


def test_compare_scenarios_handles_single_and_multiseed_runs(tmp_path: Path) -> None:
    # Single-run disruption scenario (no TramDriver file)
    s1 = tmp_path / "tram_disruption"
    s1.mkdir()
    (s1 / "Citizen_trips.csv").write_text(
        "StableId,RouteMainModality,RouteModalities,RouteLength\n"
        "1,Walking,Walking,400\n"
        "2,Bus,Walking_Bus_Walking,1800\n",
        encoding="utf-8",
    )
    (s1 / "BusDriver_trips.csv").write_text(
        "StableId,Line,PassengerAmount\n"
        "1,L300,6\n",
        encoding="utf-8",
    )

    # Multi-seed baseline scenario
    for seed_idx, train_count in [(1, 2), (2, 4)]:
        sd = tmp_path / "baseline" / f"seed_{seed_idx}"
        sd.mkdir(parents=True)
        rows = ["StableId,RouteMainModality,RouteModalities,RouteLength", "1,Walking,Walking,300"]
        for k in range(train_count):
            rows.append(f"{k+2},Train,Walking_Train_Walking,2500")
        (sd / "Citizen_trips.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        (sd / "TramDriver_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[0, 0]]},
                            "properties": {"StableId": 1, "Line": "T1", "PassengerAmount": train_count},
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

    comparison = compare_scenarios(tmp_path)
    df = comparison.table
    assert set(df["scenario"]) == {"baseline", "tram_disruption"}

    disruption_row = df[df["scenario"] == "tram_disruption"].iloc[0]
    assert disruption_row["tram_vehicles_dispatched"] == 0
    assert pd.isna(disruption_row["tram_peak_utilization_pct"])

    baseline_row = df[df["scenario"] == "baseline"].iloc[0]
    assert baseline_row["replications"] == 2
    assert baseline_row["total_trips"] == pytest.approx(4.0)
    assert "baseline" in comparison.markdown
    assert "tram_disruption" in comparison.markdown
