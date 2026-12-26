#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Evaluate multimodal Citizen trips from a CSV or GeoJSON file via CLI.

For full multi-scenario evaluation including BusDriver and TramDriver occupancy,
prefer the `casablanca-eval` package under `analysis/`.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

MODALITIES = ["Walking", "Bus", "CyclingRentalBike", "Train"]
_PROPERTIES_RE = re.compile(r'"properties"\s*:\s*(\{[^{}]*\})')


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def map_columns(df: pd.DataFrame) -> Dict[str, str]:
    actual = {_norm_name(str(c)): str(c) for c in df.columns}
    candidates = {
        "creation_id": ["creationid", "creation_id", "cid", "id"],
        "agent_type": ["agenttype", "agent_type", "type"],
        "stableid": ["stableid", "stable_id", "sid"],
        "activecapability": ["activecapability", "active_capability", "capability", "cap"],
        "routemainmodality": ["routemainmodality", "route_main_modality", "routemainmode", "mainmodality", "mainmode"],
        "routemodalities": ["routemodalities", "route_modalities", "routesequence", "routemodes", "modalities", "modes", "sequence"],
    }
    mapping: Dict[str, str] = {}
    for canonical, names in candidates.items():
        for name in names:
            key = _norm_name(name)
            if key in actual:
                mapping[canonical] = actual[key]
                break
    return mapping


def parse_sequence(cell: Any) -> List[str]:
    if cell is None or (isinstance(cell, float) and np.isnan(cell)):
        return []
    text = str(cell).strip()
    if not text or text.lower() == "nan":
        return []
    if text.startswith("[") and text.endswith("]"):
        try:
            data = json.loads(text.replace("'", '"'))
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except json.JSONDecodeError:
            pass
    parts = re.split(r"[;,>\|_\-\s]+", text.strip("[]"))
    return [p.strip().strip("'").strip('"') for p in parts if p.strip()]


def load_input(input_path: Path) -> pd.DataFrame:
    if input_path.suffix.lower() == ".geojson":
        text = input_path.read_text(encoding="utf-8-sig")
        records = [json.loads(m.group(1)) for m in _PROPERTIES_RE.finditer(text)]
        return pd.DataFrame.from_records(records)
    return pd.read_csv(input_path, low_memory=False)


def run_evaluation(input_path: Path, output_dir: Path, top_n: int = 20) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    df = load_input(input_path)
    colmap = map_columns(df)
    df = df.rename(columns={actual: canonical for canonical, actual in colmap.items()})

    df["seq_list"] = df["routemodalities"].apply(parse_sequence) if "routemodalities" in df.columns else [[] for _ in range(len(df))]

    if "routemainmodality" in df.columns:
        main_series = df["routemainmodality"]
        used_fallback = False
    else:
        main_series = df["seq_list"].apply(lambda s: pd.Series(s).value_counts().index[0] if s else np.nan)
        used_fallback = True

    total = len(df)
    main_counts = pd.Series({m: int((main_series == m).sum()) for m in MODALITIES}, name="count")
    main_share = pd.Series({m: (main_counts[m] / total * 100.0) if total else 0.0 for m in MODALITIES}, name="pct")

    seq_strings = df["seq_list"].apply(lambda s: " > ".join(s))
    top_sequences = seq_strings[seq_strings != ""].value_counts().head(top_n)

    main_counts.to_csv(output_dir / "main_mode_counts.csv", header=["count"])
    main_share.round(4).to_csv(output_dir / "main_mode_share_pct.csv", header=["pct"])
    top_sequences.to_csv(output_dir / "top_sequences.csv", header=["count"])

    fig, ax = plt.subplots()
    main_share.plot(kind="bar", ax=ax)
    ax.set_title("Main mode share")
    ax.set_ylabel("% of trips")
    fig.tight_layout()
    fig.savefig(output_dir / "main_mode_share_pct.png", dpi=150)
    plt.close(fig)

    with (output_dir / "summary.txt").open("w", encoding="utf-8") as fh:
        fh.write(f"Input: {input_path}\nTrips: {total}\n")
        fh.write("Modalities (ordered): " + ", ".join(MODALITIES) + "\n\nMain mode share (%):\n")
        fh.write(main_share.round(2).to_string() + "\n")
        if used_fallback:
            fh.write("\nNote: `routemainmodality` missing; used majority of `routemodalities`.\n")
        if not top_sequences.empty:
            fh.write("\nTop sequences:\n" + top_sequences.to_string() + "\n")

    print(f"Done. Outputs written to: {output_dir}")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate CasablancaBox Citizen trips (CSV or GeoJSON).")
    parser.add_argument("--input", type=Path, required=True, help="Path to Citizen_trips.csv or Citizen_trips.geojson.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory (defaults to <input>/../eval_outputs).")
    parser.add_argument("--top-n", type=int, default=20, help="Number of top mode sequences to save.")
    return parser.parse_args(argv)


if __name__ == "__main__":
    cli_args = parse_args()
    out_dir = cli_args.output_dir or (cli_args.input.parent / "eval_outputs")
    run_evaluation(cli_args.input, out_dir, top_n=cli_args.top_n)
