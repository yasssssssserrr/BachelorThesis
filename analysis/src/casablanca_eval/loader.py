"""Fast loaders for CasablancaBox CSV and GeoJSON trip outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

_PROPERTIES_RE = re.compile(r'"properties"\s*:\s*(\{[^{}]*\})')

_COLUMN_CANDIDATES: Dict[str, List[str]] = {
    "creation_id": ["creationid", "creation_id", "cid", "id"],
    "agent_type": ["agenttype", "agent_type", "type"],
    "stableid": ["stableid", "stable_id", "sid"],
    "activecapability": ["activecapability", "active_capability", "capability", "cap"],
    "routemainmodality": [
        "routemainmodality",
        "route_main_modality",
        "routemainmode",
        "mainmodality",
        "mainmode",
    ],
    "routemodalities": [
        "routemodalities",
        "route_modalities",
        "routesequence",
        "routemodes",
        "modalities",
        "modes",
        "sequence",
    ],
    "routelength": ["routelength", "route_length", "length", "distance"],
    "line": ["line", "route", "route_line"],
    "passengeramount": ["passengeramount", "passenger_amount", "passengers", "pax"],
}


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def map_columns(df: pd.DataFrame) -> Dict[str, str]:
    """Map actual DataFrame headers to canonical lowercase column names."""
    actual = {_norm_name(str(c)): str(c) for c in df.columns}
    mapping: Dict[str, str] = {}
    for canonical, candidates in _COLUMN_CANDIDATES.items():
        for candidate in candidates:
            key = _norm_name(candidate)
            if key in actual:
                mapping[canonical] = actual[key]
                break
    return mapping


def discover_table(directory: Path, stem: str) -> Optional[Path]:
    """Find `<stem>.csv` or `<stem>.geojson` in `directory` (preferring CSV)."""
    for ext in (".csv", ".geojson"):
        candidate = directory / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def _extract_geojson_properties(path: Path) -> List[Dict[str, Any]]:
    """
    Extract feature `properties` dictionaries from a GeoJSON FeatureCollection.

    MARS trip GeoJSON files can exceed 200 MB of single-line coordinate arrays while
    containing only ~500-2000 flat property objects. Scanning `"properties":{...}`
    in streaming chunks avoids decoding millions of coordinate floats into memory.
    """
    records: List[Dict[str, Any]] = []
    chunk_size = 4 * 1024 * 1024
    overlap = 64 * 1024
    tail = ""
    nested_detected = False

    with path.open("r", encoding="utf-8-sig") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            buf = tail + chunk
            last_end = 0
            for match in _PROPERTIES_RE.finditer(buf):
                try:
                    records.append(json.loads(match.group(1)))
                except json.JSONDecodeError:
                    nested_detected = True
                    break
                last_end = match.end()
            if nested_detected:
                break
            tail = buf[max(last_end, len(buf) - overlap) :]

    if nested_detected:
        with path.open("r", encoding="utf-8-sig") as fh:
            payload = json.load(fh)
        features = payload.get("features", []) if isinstance(payload, dict) else []
        return [
            dict(feat.get("properties") or {})
            for feat in features
            if isinstance(feat, dict)
        ]

    return records


def _detect_csv_delimiter(path: Path) -> str:
    with path.open("r", encoding="utf-8-sig") as fh:
        first_line = fh.readline()
    if first_line.count(";") > first_line.count(","):
        return ";"
    return ","


def load_trips(path: Path) -> pd.DataFrame:
    """Load a CSV or GeoJSON trips file into a canonically named DataFrame."""
    if not path.is_file() or path.stat().st_size == 0:
        return pd.DataFrame()

    suffix = path.suffix.lower()
    if suffix == ".geojson":
        records = _extract_geojson_properties(path)
        if not records:
            return pd.DataFrame()
        df = pd.DataFrame.from_records(records)
    elif suffix == ".csv":
        sep = _detect_csv_delimiter(path)
        try:
            df = pd.read_csv(path, sep=sep, low_memory=False)
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    else:
        raise ValueError(f"Unsupported trip file extension: {path.suffix}")

    if df.empty:
        return df

    colmap = map_columns(df)
    df = df.rename(columns={actual: canonical for canonical, actual in colmap.items()})

    for numeric_col in ("stableid", "routelength", "passengeramount"):
        if numeric_col in df.columns:
            df[numeric_col] = pd.to_numeric(df[numeric_col], errors="coerce")

    return df
