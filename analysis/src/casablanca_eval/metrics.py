"""Core evaluation metrics and cross-scenario comparison for CasablancaBox v2."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from casablanca_eval.loader import discover_table, load_trips

MODALITIES: List[str] = [
    "Walking",
    "CarDriving",
    "PetitTaxi",
    "GrandTaxi",
    "Bus",
    "CyclingRentalBike",
    "Tram",
    "Train",
]

DISPLAY_LABELS: Dict[str, str] = {
    "Walking": "Walking",
    "CarDriving": "Private Car",
    "PetitTaxi": "Petit Taxi (Red)",
    "GrandTaxi": "Grand Taxi (White)",
    "Bus": "Bus / BW1–BW2",
    "CyclingRentalBike": "Shared Bike",
    "Tram": "Tram (T1–T4)",
    "Train": "ONCF Rail (TNR)",
}

VEHICLE_CAPACITIES: Dict[str, int] = {
    "PetitTaxi": 3,
    "GrandTaxi": 6,
    "Bus": 105,
    "Busway": 140,
    "Tram": 256,
    "Train": 600,
}

LINE_CAPACITIES: Dict[str, int] = {
    "T1": 256,
    "T2": 256,
    "T3": 256,
    "T4": 256,
    "TNR": 600,
    "BW1": 140,
    "BW2": 140,
    "GT1": 6,
    "GT2": 6,
    "GT3": 6,
    "GT4": 6,
    "GT5": 6,
    "L300": 105,
    "L7": 105,
    "L9E": 105,
}

PREFERRED_LINE_ORDER: List[str] = [
    "T1", "T2", "T3", "T4", "TNR", "BW1", "BW2", "GT1", "GT2", "GT3", "GT4", "GT5", "L300", "L7", "L9E"
]

PREFERRED_SCENARIO_ORDER: List[str] = [
    "legacy_s1_minimal",
    "baseline",
    "high_frequency",
    "low_emission_zone",
    "no_shared_bikes",
    "tram_disruption",
]

# Two-sided 95% Student-t critical values by degrees of freedom (df = n - 1)
_T_CRIT_95: Dict[int, float] = {
    1: 12.706,
    2: 4.303,
    3: 3.182,
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
}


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


def _line_sort_key(line: str) -> tuple[int, str]:
    if line in PREFERRED_LINE_ORDER:
        return (PREFERRED_LINE_ORDER.index(line), line)
    return (len(PREFERRED_LINE_ORDER), line)


def summarize_transit_by_line(
    df: pd.DataFrame,
    mode: str,
    default_line: str,
    default_capacity: int,
) -> List[Dict[str, Any]]:
    """Summarize transit occupancy grouped by line using line-specific vehicle capacities."""
    if df is None or df.empty:
        return [summarize_transit_occupancy(pd.DataFrame(), mode, default_line, default_capacity)]

    if "line" not in df.columns or not df["line"].notna().any():
        return [summarize_transit_occupancy(df, mode, default_line, default_capacity)]

    work = df.copy()
    work["_line_norm"] = work["line"].fillna(default_line).astype(str).str.strip()
    lines = sorted(work["_line_norm"].unique().tolist(), key=_line_sort_key)

    rows: List[Dict[str, Any]] = []
    for ln in lines:
        sub = work[work["_line_norm"] == ln]
        cap = LINE_CAPACITIES.get(ln, default_capacity)
        rows.append(summarize_transit_occupancy(sub, mode=mode, line_default=ln, capacity=cap))
    return rows


def _resolve_main_mode(main_raw: str, rail_kind: str, bus_kind: str = "") -> str:
    """Resolve 8-mode Casablanca taxonomy (splitting Train->Tram/Train, CarRentalDriving->PetitTaxi, Bus->GrandTaxi/Bus)."""
    if main_raw == "CarRentalDriving":
        return "PetitTaxi"
    if main_raw == "Bus" and bus_kind.strip() == "GrandTaxi":
        return "GrandTaxi"
    if main_raw == "Train":
        rk = rail_kind.strip()
        if rk == "Train":
            return "Train"
        # Both ActiveRailKind=='Tram' and absent/empty ActiveRailKind (v1 files) map to Tram
        return "Tram"
    return main_raw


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
    mode_mean_length_m: Dict[str, Optional[float]] = field(default_factory=dict)
    leg_depth_counts: Dict[str, int] = field(default_factory=dict)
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
            "mode_mean_length_m": {
                k: (round(v, 1) if v is not None else None) for k, v in self.mode_mean_length_m.items()
            },
            "leg_depth_counts": self.leg_depth_counts,
            "used_sequence_fallback": self.used_sequence_fallback,
            "top_sequences": {str(k): int(v) for k, v in self.top_sequences.items()},
            "transit_occupancy": transit_records,
            "taxonomy_note": (
                "8-mode Casablanca taxonomy: ActiveRailKind separates Tram (T1–T4) vs ONCF Rail (TNR); "
                "CarRentalDriving maps to Petit Taxi (Red); ActiveBusKind separates Grand Taxi (White, GT1–GT5) vs Bus/BW1–BW2."
            ),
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
                f"  - {label:16s} ({mode:17s}): {self.mode_counts[mode]:5d} ({self.mode_share_pct[mode]:6.2f}%)"
            )
        lines.append("\nTransit vehicle occupancy:")
        for _, row in self.transit_occupancy.iterrows():
            util_str = (
                f"{row['peak_utilization_pct']:.2f}%"
                if pd.notna(row["peak_utilization_pct"])
                else "N/A"
            )
            lines.append(
                f"  - {row['mode']} ({row['line']}): dispatched={int(row['vehicles_dispatched'])}, "
                f"peak_pax={int(row['peak_passengers'])}, mean_vehicle_peak={row['mean_vehicle_peak_passengers']:.2f}, "
                f"peak_util={util_str}"
            )
        if not self.top_sequences.empty:
            lines.append("\nTop mode sequences:")
            for seq, count in self.top_sequences.items():
                lines.append(f"  - {seq}: {int(count)}")
        return "\n".join(lines) + "\n"


def evaluate_scenario(input_dir: Path, name: Optional[str] = None, top_n: int = 20) -> ScenarioResult:
    """Evaluate a single simulation output directory (Citizen, BusDriver, TramDriver, TrainDriver)."""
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
        main_raw = df["routemainmodality"].fillna("").astype(str).str.strip()
    else:
        used_fallback = True

        def _majority(tokens: List[str]) -> str:
            if not tokens:
                return ""
            return str(pd.Series(tokens).value_counts().index[0])

        main_raw = seq_lists.apply(_majority)

    if "activerailkind" in df.columns:
        rail_kind = df["activerailkind"].fillna("").astype(str).str.strip()
    else:
        rail_kind = pd.Series(["" for _ in range(total)], index=df.index)

    if "activebuskind" in df.columns:
        bus_kind = df["activebuskind"].fillna("").astype(str).str.strip()
    else:
        bus_kind = pd.Series(["" for _ in range(total)], index=df.index)

    resolved_main = pd.Series(
        [_resolve_main_mode(m, rk, bk) for m, rk, bk in zip(main_raw, rail_kind, bus_kind)],
        index=df.index,
    )

    mode_counts = {m: int((resolved_main == m).sum()) for m in MODALITIES}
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
    mode_mean_length_m: Dict[str, Optional[float]] = {m: None for m in MODALITIES}
    if "routelength" in df.columns:
        pos_lengths = df["routelength"].dropna()
        pos_lengths = pos_lengths[pos_lengths > 0]
        if not pos_lengths.empty:
            mean_len = float(pos_lengths.mean())
            median_len = float(pos_lengths.median())
        for m in MODALITIES:
            sub_len = df.loc[resolved_main == m, "routelength"].dropna()
            sub_len = sub_len[sub_len > 0]
            if not sub_len.empty:
                mode_mean_length_m[m] = round(float(sub_len.mean()), 1)

    leg_lengths = seq_lists.apply(len)
    leg_depth_counts = {
        "1_leg": int((leg_lengths <= 1).sum()),
        "2_legs": int((leg_lengths == 2).sum()),
        "3plus_legs": int((leg_lengths >= 3).sum()),
    }

    seq_strings = seq_lists.apply(lambda s: " > ".join(s))
    top_sequences = seq_strings[seq_strings != ""].value_counts().head(top_n)

    bus_path = discover_table(input_dir, "BusDriver_trips")
    tram_path = discover_table(input_dir, "TramDriver_trips")
    train_path = discover_table(input_dir, "TrainDriver_trips")
    bus_df = load_trips(bus_path) if bus_path is not None else pd.DataFrame()
    tram_df = load_trips(tram_path) if tram_path is not None else pd.DataFrame()
    train_df = load_trips(train_path) if train_path is not None else pd.DataFrame()

    transit_rows: List[Dict[str, Any]] = []
    transit_rows.extend(summarize_transit_by_line(tram_df, mode="Tram", default_line="T1–T4", default_capacity=VEHICLE_CAPACITIES["Tram"]))
    transit_rows.extend(summarize_transit_by_line(train_df, mode="Train", default_line="TNR", default_capacity=VEHICLE_CAPACITIES["Train"]))
    if not bus_df.empty and "line" in bus_df.columns:
        is_gt = bus_df["line"].fillna("").astype(str).str.strip().str.upper().str.startswith("GT")
        gt_df = bus_df[is_gt]
        regular_bus_df = bus_df[~is_gt]
        if not gt_df.empty:
            transit_rows.extend(
                summarize_transit_by_line(gt_df, mode="GrandTaxi", default_line="GT", default_capacity=VEHICLE_CAPACITIES["GrandTaxi"])
            )
        transit_rows.extend(
            summarize_transit_by_line(regular_bus_df, mode="Bus", default_line="Bus", default_capacity=VEHICLE_CAPACITIES["Bus"])
        )
    else:
        transit_rows.extend(summarize_transit_by_line(bus_df, mode="Bus", default_line="Bus", default_capacity=VEHICLE_CAPACITIES["Bus"]))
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
        mode_mean_length_m=mode_mean_length_m,
        leg_depth_counts=leg_depth_counts,
        used_sequence_fallback=used_fallback,
        citizen_source=citizen_path.name,
    )


@dataclass
class ComparisonResult:
    table: pd.DataFrame
    markdown: str
    latex: str = ""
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


def _aggregate_mode_transit(transit_df: pd.DataFrame, mode: str) -> Dict[str, Optional[float]]:
    sub = transit_df[transit_df["mode"] == mode]
    if sub.empty:
        return {"vehicles_dispatched": 0.0, "peak_passengers": 0.0, "peak_utilization_pct": None}
    dispatched = float(sub["vehicles_dispatched"].sum())
    peak_pax = float(sub["peak_passengers"].max())
    valid_utils = sub["peak_utilization_pct"].dropna()
    peak_util = float(valid_utils.max()) if not valid_utils.empty else None
    return {
        "vehicles_dispatched": dispatched,
        "peak_passengers": peak_pax,
        "peak_utilization_pct": peak_util,
    }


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

        bus_agg = [_aggregate_mode_transit(r.transit_occupancy, "Bus") for r in runs]
        gt_agg = [_aggregate_mode_transit(r.transit_occupancy, "GrandTaxi") for r in runs]
        tram_agg = [_aggregate_mode_transit(r.transit_occupancy, "Tram") for r in runs]
        train_agg = [_aggregate_mode_transit(r.transit_occupancy, "Train") for r in runs]

        def _mean_opt(values: List[Optional[float]]) -> Optional[float]:
            valid = [float(v) for v in values if v is not None and not pd.isna(v)]
            return round(float(np.mean(valid)), 2) if valid else None

        def _sd(values: List[float]) -> Optional[float]:
            if len(values) <= 1:
                return None
            return round(float(np.std(values, ddof=1)), 2)

        row: Dict[str, Any] = {
            "scenario": scenario_dir.name,
            "replications": len(runs),
            "total_trips": round(float(np.mean([r.total_trips for r in runs])), 2),
            "walking_pct": round(float(np.mean([r.mode_share_pct["Walking"] for r in runs])), 2),
            "car_pct": round(float(np.mean([r.mode_share_pct["CarDriving"] for r in runs])), 2),
            "petit_taxi_pct": round(float(np.mean([r.mode_share_pct["PetitTaxi"] for r in runs])), 2),
            "grand_taxi_pct": round(float(np.mean([r.mode_share_pct["GrandTaxi"] for r in runs])), 2),
            "bus_pct": round(float(np.mean([r.mode_share_pct["Bus"] for r in runs])), 2),
            "shared_bike_pct": round(float(np.mean([r.mode_share_pct["CyclingRentalBike"] for r in runs])), 2),
            "tram_pct": round(float(np.mean([r.mode_share_pct["Tram"] for r in runs])), 2),
            "train_pct": round(float(np.mean([r.mode_share_pct["Train"] for r in runs])), 2),
            "multimodal_pct": round(float(np.mean([r.multimodal_share_pct for r in runs])), 2),
            "mean_route_length_m": _mean_opt([r.mean_route_length_m for r in runs]),
            "bus_vehicles_dispatched": round(float(np.mean([b["vehicles_dispatched"] for b in bus_agg])), 2),
            "bus_peak_passengers": round(float(np.mean([b["peak_passengers"] for b in bus_agg])), 2),
            "bus_peak_utilization_pct": _mean_opt([b["peak_utilization_pct"] for b in bus_agg]),
            "grand_taxi_vehicles_dispatched": round(float(np.mean([g["vehicles_dispatched"] for g in gt_agg])), 2),
            "grand_taxi_peak_passengers": round(float(np.mean([g["peak_passengers"] for g in gt_agg])), 2),
            "grand_taxi_peak_utilization_pct": _mean_opt([g["peak_utilization_pct"] for g in gt_agg]),
            "tram_vehicles_dispatched": round(float(np.mean([t["vehicles_dispatched"] for t in tram_agg])), 2),
            "tram_peak_passengers": round(float(np.mean([t["peak_passengers"] for t in tram_agg])), 2),
            "tram_peak_utilization_pct": _mean_opt([t["peak_utilization_pct"] for t in tram_agg]),
            "train_vehicles_dispatched": round(float(np.mean([tr["vehicles_dispatched"] for tr in train_agg])), 2),
            "train_peak_passengers": round(float(np.mean([tr["peak_passengers"] for tr in train_agg])), 2),
            "train_peak_utilization_pct": _mean_opt([tr["peak_utilization_pct"] for tr in train_agg]),
        }
        if len(runs) > 1:
            trips_sd = _sd([float(r.total_trips) for r in runs])
            t_crit = _T_CRIT_95.get(len(runs) - 1, 1.96)
            row["total_trips_sd"] = trips_sd
            row["total_trips_ci95"] = round(t_crit * trips_sd / (len(runs) ** 0.5), 2) if trips_sd is not None else None
            row["walking_pct_sd"] = _sd([r.mode_share_pct["Walking"] for r in runs])
            row["car_pct_sd"] = _sd([r.mode_share_pct["CarDriving"] for r in runs])
            row["petit_taxi_pct_sd"] = _sd([r.mode_share_pct["PetitTaxi"] for r in runs])
            row["grand_taxi_pct_sd"] = _sd([r.mode_share_pct["GrandTaxi"] for r in runs])
            row["bus_pct_sd"] = _sd([r.mode_share_pct["Bus"] for r in runs])
            row["shared_bike_pct_sd"] = _sd([r.mode_share_pct["CyclingRentalBike"] for r in runs])
            row["tram_pct_sd"] = _sd([r.mode_share_pct["Tram"] for r in runs])
            row["train_pct_sd"] = _sd([r.mode_share_pct["Train"] for r in runs])
            row["multimodal_pct_sd"] = _sd([r.multimodal_share_pct for r in runs])
        rows.append(row)

    table = pd.DataFrame(rows)
    markdown = _render_comparison_markdown(table)
    latex = render_comparison_latex(table)
    return ComparisonResult(table=table, markdown=markdown, latex=latex, scenario_results=grouped_results)


def _fmt_mean_sd(mean_val: Any, sd_val: Any = None, suffix: str = "%") -> str:
    if mean_val is None or pd.isna(mean_val):
        return "N/A"
    m = f"{float(mean_val):.1f}{suffix}"
    if sd_val is not None and not pd.isna(sd_val):
        return f"{m} ± {float(sd_val):.1f}"
    return m


def _render_comparison_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "# Scenario Comparison\n\nNo scenario outputs found.\n"

    headers = [
        "Scenario",
        "Reps",
        "Trips",
        "Walk",
        "Car",
        "Petit Taxi",
        "Grand Taxi",
        "Bus/BW1–BW2",
        "Bike",
        "Tram T1–T4",
        "ONCF TNR",
        "Multimodal",
        "Fleet (Bus/GT/Tram/TNR)",
    ]
    lines = [
        "# CasablancaBox v5 — 8-Mode Casablanca Corridor Comparison",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, r in df.iterrows():
        reps = int(r["replications"])
        trips_sd = r.get("total_trips_sd") if reps > 1 else None
        trips_str = (
            f"{int(round(r['total_trips']))}"
            if reps == 1
            else _fmt_mean_sd(r["total_trips"], trips_sd, suffix="")
        )
        bus_disp = int(round(r["bus_vehicles_dispatched"]))
        gt_disp = int(round(r.get("grand_taxi_vehicles_dispatched", 0) or 0))
        tram_disp = int(round(r["tram_vehicles_dispatched"]))
        train_disp = int(round(r["train_vehicles_dispatched"]))
        lines.append(
            f"| `{r['scenario']}` | {reps} | {trips_str} | "
            f"{_fmt_mean_sd(r['walking_pct'], r.get('walking_pct_sd'))} | "
            f"{_fmt_mean_sd(r['car_pct'], r.get('car_pct_sd'))} | "
            f"{_fmt_mean_sd(r.get('petit_taxi_pct', 0.0), r.get('petit_taxi_pct_sd'))} | "
            f"{_fmt_mean_sd(r.get('grand_taxi_pct', 0.0), r.get('grand_taxi_pct_sd'))} | "
            f"{_fmt_mean_sd(r['bus_pct'], r.get('bus_pct_sd'))} | "
            f"{_fmt_mean_sd(r['shared_bike_pct'], r.get('shared_bike_pct_sd'))} | "
            f"{_fmt_mean_sd(r['tram_pct'], r.get('tram_pct_sd'))} | "
            f"{_fmt_mean_sd(r['train_pct'], r.get('train_pct_sd'))} | "
            f"{_fmt_mean_sd(r['multimodal_pct'], r.get('multimodal_pct_sd'))} | "
            f"{bus_disp} / {gt_disp} / {tram_disp} / {train_disp} |"
        )
    lines.extend(
        [
            "",
            "*Note: 8-mode Casablanca taxonomy — Petit Taxi (Red, `CarRentalDriving`), Grand Taxi (White `GT1–GT5`, "
            "`ActiveBusKind=GrandTaxi`), Bus/BW1–BW2, Tram (`T1–T4`), and ONCF `TNR` (`ActiveRailKind`). Multi-seed runs report mean ± sample SD.*",
            "",
        ]
    )
    return "\n".join(lines)


def render_comparison_latex(df: pd.DataFrame) -> str:
    """Render a publication-ready LaTeX booktabs table of cross-scenario results."""
    if df.empty:
        return "% No scenario outputs found.\n"

    def _tex_val(mean_val: Any, sd_val: Any = None, pct: bool = True) -> str:
        if mean_val is None or pd.isna(mean_val):
            return "--"
        suffix = r"\%" if pct else ""
        m = f"{float(mean_val):.1f}{suffix}"
        if sd_val is not None and not pd.isna(sd_val):
            return f"${float(mean_val):.1f} \\pm {float(sd_val):.1f}${suffix}"
        return m

    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{CasablancaBox v5 — 8-Mode Casablanca Mobility Comparison including Red Petits Taxis \& White Grands Taxis (mean $\pm$ SD).}",
        r"\label{tab:casablanca_corridor_comparison}",
        r"\begin{tabular}{lrrrrrrrrrr}",
        r"\toprule",
        r"Scenario & Trips & Walk & Car & P.Taxi & G.Taxi & Bus/BW & Bike & Tram & ONCF & MM \\",
        r"\midrule",
    ]
    for _, r in df.iterrows():
        scen = str(r["scenario"]).replace("_", r"\_")
        reps = int(r["replications"])
        trips = _tex_val(r["total_trips"], r.get("total_trips_sd") if reps > 1 else None, pct=False)
        lines.append(
            f"\\texttt{{{scen}}} & {trips} & "
            f"{_tex_val(r['walking_pct'], r.get('walking_pct_sd'))} & "
            f"{_tex_val(r['car_pct'], r.get('car_pct_sd'))} & "
            f"{_tex_val(r.get('petit_taxi_pct', 0.0), r.get('petit_taxi_pct_sd'))} & "
            f"{_tex_val(r.get('grand_taxi_pct', 0.0), r.get('grand_taxi_pct_sd'))} & "
            f"{_tex_val(r['bus_pct'], r.get('bus_pct_sd'))} & "
            f"{_tex_val(r['shared_bike_pct'], r.get('shared_bike_pct_sd'))} & "
            f"{_tex_val(r['tram_pct'], r.get('tram_pct_sd'))} & "
            f"{_tex_val(r['train_pct'], r.get('train_pct_sd'))} & "
            f"{_tex_val(r['multimodal_pct'], r.get('multimodal_pct_sd'))} \\\\"
        )
    lines.extend(
        [
            r"\bottomrule",
            r"\end{tabular}",
            r"\end{table}",
            "",
        ]
    )
    return "\n".join(lines)
