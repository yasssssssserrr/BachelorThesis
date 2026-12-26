"""Command-line interface for evaluating and comparing CasablancaBox runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from casablanca_eval.emissions import compare_emissions
from casablanca_eval.metrics import MODALITIES, compare_scenarios, evaluate_scenario
from casablanca_eval.plots import (
    plot_emissions_comparison,
    plot_main_mode_share,
    plot_mode_share_comparison,
    plot_top_sequences,
    plot_transit_load_comparison,
    plot_transit_occupancy,
)
from casablanca_eval.validation import validate_against_benchmarks
from casablanca_eval.web_export import export_web_bundle


def _write_scenario_outputs(input_dir: Path, output_dir: Path, name: Optional[str]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    result = evaluate_scenario(input_dir, name=name)

    pd.Series(result.mode_counts, index=MODALITIES, name="count").to_csv(
        output_dir / "main_mode_counts.csv", header=["count"]
    )
    pd.Series(result.mode_share_pct, index=MODALITIES, name="pct").round(4).to_csv(
        output_dir / "main_mode_share_pct.csv", header=["pct"]
    )
    result.top_sequences.to_csv(output_dir / "top_sequences.csv", header=["count"])
    result.transit_occupancy.to_csv(output_dir / "transit_occupancy.csv", index=False)

    (output_dir / "summary.json").write_text(
        json.dumps(result.to_summary_dict(), indent=2, allow_nan=False), encoding="utf-8"
    )
    (output_dir / "summary.txt").write_text(result.to_summary_text(), encoding="utf-8")

    plot_main_mode_share(result, output_dir / "main_mode_share.png")
    plot_top_sequences(result, output_dir / "top_sequences.png")
    plot_transit_occupancy(result, output_dir / "transit_occupancy.png")


def _write_comparison_outputs(scenarios_dir: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    comparison = compare_scenarios(scenarios_dir)

    comparison.table.to_csv(output_dir / "scenario_comparison.csv", index=False)
    (output_dir / "scenario_comparison.md").write_text(comparison.markdown, encoding="utf-8")
    (output_dir / "scenario_comparison.tex").write_text(comparison.latex, encoding="utf-8")

    plot_mode_share_comparison(comparison.table, output_dir / "mode_share_comparison.png")
    plot_transit_load_comparison(comparison.table, output_dir / "transit_load_comparison.png")

    emissions_df, emissions_md = compare_emissions(comparison)
    if not emissions_df.empty:
        emissions_df.to_csv(output_dir / "emissions_comparison.csv", index=False)
        (output_dir / "emissions_comparison.md").write_text(emissions_md, encoding="utf-8")
        plot_emissions_comparison(emissions_df, output_dir / "emissions_comparison.png")

    validation = validate_against_benchmarks(comparison)
    (output_dir / "empirical_validation.json").write_text(
        json.dumps(validation, indent=2, allow_nan=False), encoding="utf-8"
    )
    (output_dir / "empirical_validation.md").write_text(validation["markdown"], encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="casablanca-eval",
        description="Evaluate and compare CasablancaBox multimodal simulation runs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    eval_p = sub.add_parser("evaluate", help="Evaluate a single scenario output directory.")
    eval_p.add_argument("--input-dir", type=Path, required=True, help="Directory with *_trips.csv or *.geojson.")
    eval_p.add_argument("--output-dir", type=Path, required=True, help="Directory for evaluation tables and plots.")
    eval_p.add_argument("--name", type=str, default=None, help="Optional scenario label.")

    cmp_p = sub.add_parser("compare", help="Compare all scenario directories under a root folder.")
    cmp_p.add_argument("--scenarios-dir", type=Path, required=True, help="Root directory containing scenario folders.")
    cmp_p.add_argument("--output-dir", type=Path, required=True, help="Directory for comparison outputs and charts.")

    web_p = sub.add_parser("export-web", help="Export compact browser playback JSON bundles for the web workspace.")
    web_p.add_argument("--resources-dir", type=Path, required=True, help="Path to CasablancaBox/resources.")
    web_p.add_argument("--raw-results-dir", type=Path, required=True, help="Directory containing raw scenario *_trips.geojson.")
    web_p.add_argument("--eval-results-dir", type=Path, required=True, help="Directory containing evaluated summary.json and scenario_comparison.csv.")
    web_p.add_argument("--output-dir", type=Path, required=True, help="Output directory (e.g. web/data).")
    web_p.add_argument("--citizen-step-sec", type=int, default=15, help="Target citizen keyframe cadence in seconds.")
    web_p.add_argument("--transit-step-sec", type=int, default=10, help="Target transit keyframe cadence in seconds.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "evaluate":
        _write_scenario_outputs(args.input_dir, args.output_dir, args.name)
    elif args.command == "compare":
        _write_comparison_outputs(args.scenarios_dir, args.output_dir)
    elif args.command == "export-web":
        info = export_web_bundle(
            args.resources_dir,
            args.raw_results_dir,
            args.eval_results_dir,
            args.output_dir,
            citizen_step_sec=args.citizen_step_sec,
            transit_step_sec=args.transit_step_sec,
        )
        print(
            f"Exported {len(info['scenarios'])} scenarios to {args.output_dir} "
            f"({info['total_bytes'] / 1024:.1f} KB total, citizen_step={info['citizen_step_sec']}s)"
        )
    else:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
