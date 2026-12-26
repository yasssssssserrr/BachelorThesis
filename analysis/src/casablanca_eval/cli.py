"""Command-line interface for evaluating and comparing CasablancaBox runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from casablanca_eval.metrics import MODALITIES, compare_scenarios, evaluate_scenario
from casablanca_eval.plots import (
    plot_main_mode_share,
    plot_mode_share_comparison,
    plot_top_sequences,
    plot_transit_load_comparison,
    plot_transit_occupancy,
)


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

    plot_mode_share_comparison(comparison.table, output_dir / "mode_share_comparison.png")
    plot_transit_load_comparison(comparison.table, output_dir / "transit_load_comparison.png")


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

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "evaluate":
        _write_scenario_outputs(args.input_dir, args.output_dir, args.name)
    elif args.command == "compare":
        _write_comparison_outputs(args.scenarios_dir, args.output_dir)
    else:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
