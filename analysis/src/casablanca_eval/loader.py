"""Fast loaders for CasablancaBox CSV and GeoJSON trip outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

_PROPERTIES_KEY_RE = re.compile(r'"properties"\s*:\s*\{')

_COLUMN_CANDIDATES: Dict[str, List[str]] = {
    "creation_id": ["creationid", "creation_id", "cid", "id"],
    "agent_type": ["agenttype", "agent_type", "type"],
    "stableid": ["stableid", "stable_id", "sid"],
    "activecapability": ["activecapability", "active_capability", "capability", "cap"],
    "activerailkind": ["activerailkind", "active_rail_kind", "railkind", "rail_kind"],
    "activebuskind": ["activebuskind", "active_bus_kind", "buskind", "bus_kind"],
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
    containing only ~500-2000 property objects. Scanning `"properties":{` markers
    with `JSONDecoder.raw_decode` streams both flat and nested objects without
    decoding millions of coordinate floats into memory.
    """
    decoder = json.JSONDecoder()
    records: List[Dict[str, Any]] = []
    chunk_size = 4 * 1024 * 1024
    overlap = 64 * 1024
    tail = ""
    fallback_full = False

    with path.open("r", encoding="utf-8-sig") as fh:
        while True:
            chunk = fh.read(chunk_size)
            eof = not chunk
            if eof and not tail:
                break
            buf = tail + chunk
            pos = 0
            last_consumed = 0
            while True:
                match = _PROPERTIES_KEY_RE.search(buf, pos)
                if match is None:
                    break
                brace_start = match.end() - 1
                try:
                    obj, end_idx = decoder.raw_decode(buf, brace_start)
                except json.JSONDecodeError:
                    if not eof:
                        # Incomplete object straddling chunk boundary; keep from match start.
                        last_consumed = match.start()
                        break
                    fallback_full = True
                    break
                if isinstance(obj, dict):
                    records.append(obj)
                pos = end_idx
                last_consumed = end_idx

            if fallback_full or eof:
                break

            keep_from = max(last_consumed, len(buf) - overlap)
            if last_consumed > 0 and last_consumed < len(buf) and _PROPERTIES_KEY_RE.match(buf, last_consumed):
                keep_from = last_consumed
            tail = buf[keep_from:]

    if fallback_full:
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
