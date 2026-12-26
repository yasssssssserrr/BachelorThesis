import json
from pathlib import Path

from casablanca_eval.cli import main


def test_cli_evaluate_and_compare_end_to_end(tmp_path: Path) -> None:
    scenarios_root = tmp_path / "sim_results"
    for name, bus_pax, include_tram in [("baseline", 8, True), ("tram_disruption", 12, False)]:
        d = scenarios_root / name
        d.mkdir(parents=True)
        rows = [
            "StableId,RouteMainModality,ActiveRailKind,RouteModalities,RouteLength",
            "1,Walking,,Walking,320",
            "2,CarDriving,,Walking_CarDriving_Walking,3400",
            "3,Bus,,Walking_Bus_Walking,2100",
            "4,CyclingRentalBike,,Walking_CyclingRentalBike_Walking,1400",
            "5,Train,Train,Walking_Train_Walking,5100",
        ]
        if include_tram:
            rows.append("6,Train,Tram,Walking_Train_Walking,3200")
        (d / "Citizen_trips.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        (d / "BusDriver_trips.csv").write_text(
            f"StableId,Line,PassengerAmount\n1,L300,{bus_pax}\n", encoding="utf-8"
        )
        (d / "TrainDriver_trips.csv").write_text(
            "StableId,Line,PassengerAmount\n1,TNR,5\n", encoding="utf-8"
        )
        if include_tram:
            (d / "TramDriver_trips.csv").write_text(
                "StableId,Line,PassengerAmount\n1,T1,3\n", encoding="utf-8"
            )

    eval_out = tmp_path / "eval_baseline"
    assert main(["evaluate", "--input-dir", str(scenarios_root / "baseline"), "--output-dir", str(eval_out), "--name", "baseline"]) == 0
    for expected in [
        "summary.json",
        "summary.txt",
        "main_mode_counts.csv",
        "main_mode_share_pct.csv",
        "top_sequences.csv",
        "transit_occupancy.csv",
        "main_mode_share.png",
        "top_sequences.png",
        "transit_occupancy.png",
    ]:
        assert (eval_out / expected).exists(), f"Missing {expected}"
        assert (eval_out / expected).stat().st_size > 0

    cmp_out = tmp_path / "comparison"
    assert main(["compare", "--scenarios-dir", str(scenarios_root), "--output-dir", str(cmp_out)]) == 0
    for expected in [
        "scenario_comparison.csv",
        "scenario_comparison.md",
        "scenario_comparison.tex",
        "mode_share_comparison.png",
        "transit_load_comparison.png",
    ]:
        assert (cmp_out / expected).exists(), f"Missing {expected}"
        assert (cmp_out / expected).stat().st_size > 0

    eval_disruption = tmp_path / "eval_disruption"
    assert main(["evaluate", "--input-dir", str(scenarios_root / "tram_disruption"), "--output-dir", str(eval_disruption), "--name", "tram_disruption"]) == 0

    def _reject_nan(token: str):
        raise ValueError(f"Non-standard JSON constant: {token}")

    parsed = json.loads((eval_disruption / "summary.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    tram_row = next(r for r in parsed["transit_occupancy"] if r["mode"] == "Tram")
    assert tram_row["peak_utilization_pct"] is None
