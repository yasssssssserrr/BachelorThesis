"""Core evaluation metrics and cross-scenario comparison for CasablancaBox."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from casablanca_eval.loader import discover_table, load_trips

MODALITIES: List[str] = ["Walking", "Bus", "CyclingRentalBike", "Train"]

DISPLAY_LABELS: Dict[str, str] = {
    "Walking": "Walking",
    "Bus": "Bus (L300)",
    "CyclingRentalBike": "Shared Bike",
    "Train": "Tram (T1)",
}

VEHICLE_CAPACITIES: Dict[str, int] = {
    "Bus": 105,
    "Tram": 256,
}

PREFERRED_SCENARIO_ORDER: List[str] = [
    "legacy_unidirectional",
    "baseline",
    "high_frequency",
    "no_shared_bikes",
    "tram_disruption",
]


def parse_sequence(cell: Any) -> List[str]:
    """Parse a modalities sequence string (underscore, delimited, or JSON array) into tokens."""
    if cell is None:
        return []
    try:
        if pd.isna(cell):
            return []
    except (TypeError, ValueError):
        pass
    text = str(cell).strip()
    if not text or text.lower() in {"nan", "nat", "<na>"}:
        return []

    if text.startswith("[") and text.endswith("]"):
        try:
            data = json.loads(text.replace("'", '"'))
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except json.JSONDecodeError:
            pass

    parts = re.split(r"[;,>\|_\-\s]+", text.strip("[]"))
    cleaned = [p.strip().strip("'").strip('"') for p in parts if p.strip()]
    return [p for p in cleaned if p]


def summarize_transit_occupancy(
    df: pd.DataFrame,
    mode: str,
    line_default: str,
    capacity: int,
) -> Dict[str, Any]:
    """Summarize transit vehicle dispatches, peak load, and capacity utilization."""
    if df is None or df.empty:
        return {
            "mode": mode,
            "line": line_default,
            "capacity": capacity,
            "vehicles_dispatched": 0,
            "telemetry_records": 0,
            "peak_passengers": 0,
            "mean_vehicle_peak_passengers": 0.0,
            "nonzero_load_records": 0,
            "peak_utilization_pct": None,
        }

    pax = (
        pd.to_numeric(df["passengeramount"], errors="coerce").fillna(0)
        if "passengeramount" in df.columns
        else pd.Series([0] * len(df))
    )
    if "stableid" in df.columns and df["stableid"].notna().any():
        per_vehicle_peak = pax.groupby(df["stableid"]).max()
        vehicles = int(per_vehicle_peak.shape[0])
        mean_vehicle_peak = float(per_vehicle_peak.mean()) if vehicles > 0 else 0.0
    else:
        vehicles = len(df)
        mean_vehicle_peak = float(pax.mean()) if len(pax) > 0 else 0.0

    peak = int(pax.max()) if len(pax) > 0 else 0
    line_val = (
        str(df["line"].dropna().iloc[0])
        if "line" in df.columns and df["line"].notna().any()
        else line_default
    )
    util = (peak / capacity) * 100.0 if (vehicles > 0 and capacity > 0) else None

    return {
        "mode": mode,
        "line": line_val,
        "capacity": capacity,
        "vehicles_dispatched": vehicles,
        "telemetry_records": int(len(df)),
        "peak_passengers": peak,
        "mean_vehicle_peak_passengers": round(mean_vehicle_peak, 2),
        "nonzero_load_records": int((pax > 0).sum()),
        "peak_utilization_pct": round(util, 2) if util is not None else None,
    }


@dataclass
class ScenarioResult:
    name: str
    input_dir: Path
    total_trips: int
    mode_counts: Dict[str, int]
    mode_share_pct: Dict[str, float]
    unknown_modality_trips: int
    multimodal_trips: int
    multimodal_share_pct: float
    mean_route_length_m: Optional[float]
    median_route_length_m: Optional[float]
    top_sequences: pd.Series
    transit_occupancy: pd.DataFrame
    used_sequence_fallback: bool = False
    citizen_source: Optional[str] = None

    def to_summary_dict(self) -> Dict[str, Any]:
        transit_records = [
            {k: (None if pd.isna(v) else v) for k, v in rec.items()}
            for rec in self.transit_occupancy.to_dict(orient="records")
        ]
        return {
            "scenario": self.name,
            "citizen_source": self.citizen_source,
            "total_trips": self.total_trips,
            "unknown_modality_trips": self.unknown_modality_trips,
            "mode_counts": self.mode_counts,
            "mode_share_pct": {k: round(v, 2) for k, v in self.mode_share_pct.items()},
            "multimodal_trips": self.multimodal_trips,
            "multimodal_share_pct": round(self.multimodal_share_pct, 2),
            "mean_route_length_m": (
                round(self.mean_route_length_m, 2) if self.mean_route_length_m is not None else None
            ),
            "median_route_length_m": (
                round(self.median_route_length_m, 2) if self.median_route_length_m is not None else None
            ),
            "used_sequence_fallback": self.used_sequence_fallback,
            "top_sequences": {str(k): int(v) for k, v in self.top_sequences.items()},
            "transit_occupancy": transit_records,
            "taxonomy_note": "MARS uses ModalChoice.Train / SpatialModalityType.TrainDriving for Casablanca Tram T1.",
        }

    def to_summary_text(self) -> str:
        lines = [
            f"Scenario: {self.name}",
            f"Source: {self.citizen_source or 'none'}",
            f"Total trip records: {self.total_trips}",
            f"Multimodal trips (>1 leg): {self.multimodal_trips} ({self.multimodal_share_pct:.2f}%)",
        ]
        if self.mean_route_length_m is not None:
            lines.append(
                f"Route length (m): mean={self.mean_route_length_m:.1f}, median={self.median_route_length_m:.1f}"
            )
        if self.unknown_modality_trips > 0:
            lines.append(f"Other/unclassified modality trips: {self.unknown_modality_trips}")
        lines.append("\nMain mode share:")
        for mode in MODALITIES:
            label = DISPLAY_LABELS[mode]
            lines.append(
                f"  - {label:14s} ({mode:17s}): {self.mode_counts[mode]:5d} ({self.mode_share_pct[mode]:6.2f}%)"
            )
        lines.append("\nTransit vehicle occupancy:")
        for _, row in self.transit_occupancy.iterrows():
            util_str = (
                f"{row['peak_utilization_pct']:.2f}%"
                if pd.notna(row["peak_utilization_pct"])
                else "N/A"
            )
            mode_label = (
                row["mode"]
                if f"({row['line']})" in str(row["mode"])
                else f"{row['mode']} ({row['line']})"
            )
            lines.append(
                f"  - {mode_label}: dispatched={int(row['vehicles_dispatched'])}, "
                f"peak_pax={int(row['peak_passengers'])}, mean_vehicle_peak={row['mean_vehicle_peak_passengers']:.2f}, "
                f"peak_util={util_str}"
            )
        if not self.top_sequences.empty:
            lines.append("\nTop mode sequences:")
            for seq, count in self.top_sequences.items():
                lines.append(f"  - {seq}: {int(count)}")
        return "\n".join(lines) + "\n"


def evaluate_scenario(input_dir: Path, name: Optional[str] = None, top_n: int = 20) -> ScenarioResult:
    """Evaluate a single simulation output directory (Citizen, BusDriver, TramDriver)."""
    scenario_name = name or input_dir.name
    citizen_path = discover_table(input_dir, "Citizen_trips")
    if citizen_path is None:
        raise FileNotFoundError(
            f"No Citizen_trips.csv or Citizen_trips.geojson found in {input_dir}"
        )

    df = load_trips(citizen_path)
    total = int(len(df))

    if "routemodalities" in df.columns:
        seq_lists = df["routemodalities"].apply(parse_sequence)
    else:
        seq_lists = pd.Series([[] for _ in range(total)], index=df.index)

    used_fallback = False
    if "routemainmodality" in df.columns:
        main_raw = df["routemainmodality"].astype(str).str.strip()
    else:
        used_fallback = True

        def _majority(tokens: List[str]) -> str:
            if not tokens:
                return ""
            return str(pd.Series(tokens).value_counts().index[0])

        main_raw = seq_lists.apply(_majority)

    mode_counts = {m: int((main_raw == m).sum()) for m in MODALITIES}
    known_total = sum(mode_counts.values())
    unknown_count = max(0, total - known_total)
    mode_share_pct = {
        m: (mode_counts[m] / total * 100.0) if total > 0 else 0.0 for m in MODALITIES
    }

    multimodal_mask = seq_lists.apply(lambda seq: len(seq) > 1)
    multimodal_trips = int(multimodal_mask.sum())
    multimodal_share_pct = (multimodal_trips / total * 100.0) if total > 0 else 0.0

    mean_len: Optional[float] = None
    median_len: Optional[float] = None
    if "routelength" in df.columns:
        pos_lengths = df["routelength"].dropna()
        pos_lengths = pos_lengths[pos_lengths > 0]
        if not pos_lengths.empty:
            mean_len = float(pos_lengths.mean())
            median_len = float(pos_lengths.median())

    seq_strings = seq_lists.apply(lambda s: " > ".join(s))
    top_sequences = seq_strings[seq_strings != ""].value_counts().head(top_n)

    bus_path = discover_table(input_dir, "BusDriver_trips")
    tram_path = discover_table(input_dir, "TramDriver_trips")
    bus_df = load_trips(bus_path) if bus_path is not None else pd.DataFrame()
    tram_df = load_trips(tram_path) if tram_path is not None else pd.DataFrame()

    transit_rows = [
        summarize_transit_occupancy(bus_df, mode="Bus", line_default="L300", capacity=VEHICLE_CAPACITIES["Bus"]),
        summarize_transit_occupancy(tram_df, mode="Tram (T1)", line_default="T1", capacity=VEHICLE_CAPACITIES["Tram"]),
    ]
    transit_df = pd.DataFrame(transit_rows)

    return ScenarioResult(
        name=scenario_name,
        input_dir=input_dir,
        total_trips=total,
        mode_counts=mode_counts,
        mode_share_pct=mode_share_pct,
        unknown_modality_trips=unknown_count,
        multimodal_trips=multimodal_trips,
        multimodal_share_pct=multimodal_share_pct,
        mean_route_length_m=mean_len,
        median_route_length_m=median_len,
        top_sequences=top_sequences,
        transit_occupancy=transit_df,
        used_sequence_fallback=used_fallback,
        citizen_source=citizen_path.name,
    )


@dataclass
class ComparisonResult:
    table: pd.DataFrame
    markdown: str
    scenario_results: Dict[str, List[ScenarioResult]] = field(default_factory=dict)


def _discover_scenario_runs(scenario_dir: Path) -> List[Path]:
    seed_dirs = sorted(
        d
        for d in scenario_dir.iterdir()
        if d.is_dir() and d.name.startswith("seed_") and discover_table(d, "Citizen_trips") is not None
    )
    if seed_dirs:
        return seed_dirs
    if discover_table(scenario_dir, "Citizen_trips") is not None:
        return [scenario_dir]
    return []


def _scenario_sort_key(name: str) -> tuple[int, str]:
    if name in PREFERRED_SCENARIO_ORDER:
        return (PREFERRED_SCENARIO_ORDER.index(name), name)
    return (len(PREFERRED_SCENARIO_ORDER), name)


def compare_scenarios(scenarios_dir: Path) -> ComparisonResult:
    """Evaluate and compare all scenario subdirectories under `scenarios_dir`."""
    candidates = sorted(
        (d for d in scenarios_dir.iterdir() if d.is_dir()),
        key=lambda d: _scenario_sort_key(d.name),
    )

    rows: List[Dict[str, Any]] = []
    grouped_results: Dict[str, List[ScenarioResult]] = {}

    for scenario_dir in candidates:
        run_dirs = _discover_scenario_runs(scenario_dir)
        if not run_dirs:
            continue

        runs = [evaluate_scenario(rdir, name=scenario_dir.name) for rdir in run_dirs]
        grouped_results[scenario_dir.name] = runs

        bus_rows = [r.transit_occupancy[r.transit_occupancy["mode"] == "Bus"].iloc[0] for r in runs]
        tram_rows = [r.transit_occupancy[r.transit_occupancy["mode"] == "Tram (T1)"].iloc[0] for r in runs]

        def _mean_opt(values: List[Optional[float]]) -> Optional[float]:
            valid = [float(v) for v in values if v is not None and not pd.isna(v)]
            return round(float(np.mean(valid)), 2) if valid else None

        row: Dict[str, Any] = {
            "scenario": scenario_dir.name,
            "replications": len(runs),
            "total_trips": round(float(np.mean([r.total_trips for r in runs])), 2),
            "walking_pct": round(float(np.mean([r.mode_share_pct["Walking"] for r in runs])), 2),
            "bus_pct": round(float(np.mean([r.mode_share_pct["Bus"] for r in runs])), 2),
            "shared_bike_pct": round(float(np.mean([r.mode_share_pct["CyclingRentalBike"] for r in runs])), 2),
            "tram_pct": round(float(np.mean([r.mode_share_pct["Train"] for r in runs])), 2),
            "multimodal_pct": round(float(np.mean([r.multimodal_share_pct for r in runs])), 2),
            "mean_route_length_m": _mean_opt([r.mean_route_length_m for r in runs]),
            "bus_vehicles_dispatched": round(float(np.mean([b["vehicles_dispatched"] for b in bus_rows])), 2),
            "bus_peak_passengers": round(float(np.mean([b["peak_passengers"] for b in bus_rows])), 2),
            "bus_peak_utilization_pct": _mean_opt([b["peak_utilization_pct"] for b in bus_rows]),
            "tram_vehicles_dispatched": round(float(np.mean([t["vehicles_dispatched"] for t in tram_rows])), 2),
            "tram_peak_passengers": round(float(np.mean([t["peak_passengers"] for t in tram_rows])), 2),
            "tram_peak_utilization_pct": _mean_opt([t["peak_utilization_pct"] for t in tram_rows]),
        }
        if len(runs) > 1:
            row["total_trips_sd"] = round(float(np.std([r.total_trips for r in runs], ddof=1)), 2)
        rows.append(row)

    table = pd.DataFrame(rows)
    markdown = _render_comparison_markdown(table)
    return ComparisonResult(table=table, markdown=markdown, scenario_results=grouped_results)


def _fmt_opt(val: Any, suffix: str = "") -> str:
    if val is None or pd.isna(val):
        return "N/A"
    return f"{float(val):.1f}{suffix}" if suffix == "%" else f"{val}"


def _render_comparison_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "# Scenario Comparison\n\nNo scenario outputs found.\n"

    headers = [
        "Scenario",
        "Trips",
        "Walking (%)",
        "Bus L300 (%)",
        "Shared Bike (%)",
        "Tram T1 (%)",
        "Multimodal (%)",
        "Bus Dispatched / Peak Pax",
        "Tram Dispatched / Peak Pax",
    ]
    lines = [
        "# CasablancaBox Scenario Comparison",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, r in df.iterrows():
        bus_disp = int(round(r["bus_vehicles_dispatched"]))
        bus_peak = int(round(r["bus_peak_passengers"]))
        tram_disp = int(round(r["tram_vehicles_dispatched"]))
        tram_peak = int(round(r["tram_peak_passengers"]))
        trips_val = int(round(r["total_trips"])) if r["replications"] == 1 else f"{r['total_trips']:.1f}"
        lines.append(
            f"| `{r['scenario']}` | {trips_val} | {r['walking_pct']:.1f}% | "
            f"{r['bus_pct']:.1f}% | {r['shared_bike_pct']:.1f}% | {r['tram_pct']:.1f}% | "
            f"{r['multimodal_pct']:.1f}% | {bus_disp} / {bus_peak} ({_fmt_opt(r['bus_peak_utilization_pct'], '%')}) | "
            f"{tram_disp} / {tram_peak} ({_fmt_opt(r['tram_peak_utilization_pct'], '%')}) |"
        )
    lines.extend(
        [
            "",
            "*Note: Tram T1 uses MARS `ModalChoice.Train` / `SpatialModalityType.TrainDriving` in raw outputs. "
            "Utilization is computed against EvoBus capacity (105) and Alstom Citadis 302 capacity (256).*",
            "",
        ]
    )
    return "\n".join(lines)
