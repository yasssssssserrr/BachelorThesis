import json
from pathlib import Path

import pandas as pd
import pytest

from casablanca_eval.metrics import (
    MODALITIES,
    compare_scenarios,
    evaluate_scenario,
    parse_sequence,
    summarize_transit_by_line,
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


def test_evaluate_eight_modes_disambiguates_taxis_tram_and_oncf_train_with_v1_fallback(tmp_path: Path) -> None:
    assert MODALITIES == [
        "Walking",
        "CarDriving",
        "PetitTaxi",
        "GrandTaxi",
        "Bus",
        "CyclingRentalBike",
        "Tram",
        "Train",
    ]

    (tmp_path / "Citizen_trips.csv").write_text(
        "StableId,RouteMainModality,ActiveRailKind,ActiveBusKind,RouteModalities,RouteLength\n"
        "1,Walking,,,Walking,300\n"
        "2,CarDriving,,,Walking_CarDriving_Walking,4200\n"
        "3,CarRentalDriving,,,Walking_CarRentalDriving_Walking,3100\n"
        "4,Bus,,GrandTaxi,Walking_Bus_Walking,4500\n"
        "5,Bus,,Bus,Walking_Bus_Walking,2000\n"
        "6,CyclingRentalBike,,,Walking_CyclingRentalBike_Walking,1400\n"
        "7,Train,Tram,,Walking_Train_Walking,3500\n"
        "8,Train,Train,,Walking_Train_Walking,6500\n"
        "9,Train,,,Walking_Train_Walking,3100\n"
        "10,Ferry,,,Walking_Ferry_Walking,1200\n",
        encoding="utf-8",
    )

    result = evaluate_scenario(tmp_path, name="test_eight_modes")

    assert result.total_trips == 10
    assert result.mode_counts["Walking"] == 1
    assert result.mode_counts["CarDriving"] == 1
    assert result.mode_counts["PetitTaxi"] == 1
    assert result.mode_counts["GrandTaxi"] == 1
    assert result.mode_counts["Bus"] == 1
    assert result.mode_counts["CyclingRentalBike"] == 1
    # Row 7 (ActiveRailKind=Tram) + Row 9 (v1 fallback when ActiveRailKind is blank) -> Tram = 2
    assert result.mode_counts["Tram"] == 2
    # Row 8 (ActiveRailKind=Train) -> ONCF Train = 1
    assert result.mode_counts["Train"] == 1
    assert result.unknown_modality_trips == 1
    assert pytest.approx(result.multimodal_share_pct, abs=0.01) == 90.0
    assert pytest.approx(result.mode_mean_length_m["PetitTaxi"], abs=0.01) == 3100.0
    assert pytest.approx(result.mode_mean_length_m["GrandTaxi"], abs=0.01) == 4500.0
    assert result.leg_depth_counts == {"1_leg": 1, "2_legs": 0, "3plus_legs": 9}


def test_summarize_transit_by_line_uses_line_specific_capacities() -> None:
    bus_df = pd.DataFrame(
        [
            {"stableid": 1, "line": "BW1", "passengeramount": 28},
            {"stableid": 2, "line": "L300", "passengeramount": 10},
            {"stableid": 2, "line": "L300", "passengeramount": 21},
        ]
    )
    rows = summarize_transit_by_line(bus_df, mode="Bus", default_line="Bus", default_capacity=105)
    by_line = {r["line"]: r for r in rows}
    assert set(by_line.keys()) == {"BW1", "L300"}
    assert by_line["BW1"]["capacity"] == 140
    assert pytest.approx(by_line["BW1"]["peak_utilization_pct"], abs=0.01) == 20.0
    assert by_line["L300"]["capacity"] == 105
    assert pytest.approx(by_line["L300"]["peak_utilization_pct"], abs=0.01) == 20.0

    empty_summary = summarize_transit_occupancy(
        pd.DataFrame(), mode="Tram", line_default="T1/T2", capacity=256
    )
    assert empty_summary["vehicles_dispatched"] == 0
    assert empty_summary["peak_utilization_pct"] is None


def test_compare_scenarios_computes_multiseed_mean_and_sd_across_six_modes(tmp_path: Path) -> None:
    # Single-run disruption scenario (no TramDriver file)
    s1 = tmp_path / "tram_disruption"
    s1.mkdir()
    (s1 / "Citizen_trips.csv").write_text(
        "StableId,RouteMainModality,ActiveRailKind,RouteModalities,RouteLength\n"
        "1,Walking,,Walking,400\n"
        "2,Bus,,Walking_Bus_Walking,1800\n"
        "3,CarDriving,,Walking_CarDriving_Walking,3500\n"
        "4,Train,Train,Walking_Train_Walking,5200\n",
        encoding="utf-8",
    )
    (s1 / "BusDriver_trips.csv").write_text(
        "StableId,Line,PassengerAmount\n"
        "1,BW1,14\n"
        "2,L300,6\n",
        encoding="utf-8",
    )
    (s1 / "TrainDriver_trips.csv").write_text(
        "StableId,Line,PassengerAmount\n"
        "10,TNR,12\n",
        encoding="utf-8",
    )

    # Multi-seed baseline scenario (3 seeds)
    for seed_idx, tram_count in [(1, 2), (2, 4), (3, 6)]:
        sd = tmp_path / "baseline" / f"seed_{seed_idx}"
        sd.mkdir(parents=True)
        rows = [
            "StableId,RouteMainModality,ActiveRailKind,RouteModalities,RouteLength",
            "1,Walking,,Walking,300",
            "2,CarDriving,,Walking_CarDriving_Walking,3000",
        ]
        for k in range(tram_count):
            rows.append(f"{k+3},Train,Tram,Walking_Train_Walking,2500")
        (sd / "Citizen_trips.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        (sd / "TramDriver_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[0, 0]]},
                            "properties": {"StableId": 1, "Line": "T1", "PassengerAmount": tram_count},
                        },
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[0, 0]]},
                            "properties": {"StableId": 2, "Line": "T2", "PassengerAmount": 2},
                        },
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
    assert disruption_row["train_vehicles_dispatched"] == 1
    assert disruption_row["car_pct"] == pytest.approx(25.0)
    assert disruption_row["train_pct"] == pytest.approx(25.0)

    baseline_row = df[df["scenario"] == "baseline"].iloc[0]
    assert baseline_row["replications"] == 3
    assert baseline_row["total_trips"] == pytest.approx(6.0)
    assert baseline_row["total_trips_sd"] == pytest.approx(2.0)
    assert baseline_row["total_trips_ci95"] == pytest.approx(4.303 * 2.0 / (3 ** 0.5), abs=0.05)
    assert baseline_row["tram_vehicles_dispatched"] == 2
    assert "±" in comparison.markdown
    assert "baseline" in comparison.markdown
    assert "tram_disruption" in comparison.markdown
