"""Export compact, strict-JSON browser playback bundles for the CasablancaBox v2 web workspace."""

from __future__ import annotations

from collections import defaultdict
import json
import math
from pathlib import Path
import re
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import pandas as pd

from casablanca_eval.metrics import (
    LINE_CAPACITIES,
    PREFERRED_LINE_ORDER,
    PREFERRED_SCENARIO_ORDER,
    VEHICLE_CAPACITIES,
    parse_sequence,
)

COORD_SCALE = 100_000
DEFAULT_T_ORIGIN_UNIX = 1735714800  # 2025-01-01T07:00:00 (MARS epoch in CasablancaBox configs)
WINDOW_DURATION_SEC = 10_800  # 3 hours (07:00 - 10:00)

SCENARIO_METADATA: Dict[str, Dict[str, str]] = {
    "legacy_s1_minimal": {
        "label": "Legacy Minimal (T1 + L300 + GT1–GT2)",
        "shortLabel": "Legacy S1",
        "description": "Pre-expansion baseline: unidirectional T1 + L300 + GT1–GT2 + 160 Red Petits Taxis (no T2–T4, no BW1/BW2, no ONCF TNR).",
    },
    "baseline": {
        "label": "Baseline Network (Full 2025/2026 8-Mode)",
        "shortLabel": "Baseline",
        "description": "Full 2025/2026 Casablanca network: Tram T1–T4 (8–10m), ONCF TNR (20m), BW1/BW2 (8m), GT1–GT5 White Grands Taxis (4m), L300/L7/L9E, 160 Red Petits Taxis, 23% car access, 12 bike hubs.",
    },
    "high_frequency": {
        "label": "High Frequency Transit (Peak)",
        "shortLabel": "High Freq",
        "description": "Intensified peak headways (T1–T4 5m, BW1/BW2 5m, GT1–GT5 3m, buses 6m, ONCF TNR 10m) with 160 Red Petits Taxis.",
    },
    "low_emission_zone": {
        "label": "Low-Emission Zone (Car Restraint + Peak Transit)",
        "shortLabel": "LEZ Policy",
        "description": "Downtown car-restraint policy (9% car access) paired with high-frequency T1–T4, BW1/BW2, ONCF TNR, and shared taxis for maximum CO₂e abatement.",
    },
    "no_shared_bikes": {
        "label": "No Shared Bikes",
        "shortLabel": "No Bikes",
        "description": "Full 8-mode baseline network with shared rental bicycles disabled to isolate first/last-mile cycling impact.",
    },
    "tram_disruption": {
        "label": "Tramway T1–T4 Disruption (Outage)",
        "shortLabel": "Tram Outage",
        "description": "Complete Tramway T1–T4 outage (0 trams dispatched) measuring resilience via White Grands Taxis (GT1–GT5), Red Petits Taxis, Bus/BW1–BW2, and ONCF TNR.",
    },
}

_MODE_NAME_TO_CODE: Dict[str, str] = {
    "walking": "W",
    "cardriving": "D",
    "car": "D",
    "carrentaldriving": "P",
    "petittaxi": "P",
    "grandtaxi": "G",
    "bus": "B",
    "cyclingrentalbike": "C",
    "cyclingownbike": "C",
    "cycling": "C",
    "tram": "T",
    "train": "T",
}

# MARS ModalChoice enum integer values emitted in ActiveCapability
_ACTIVE_CAP_INT_TO_CODE: Dict[int, str] = {
    0: "W",  # Walking
    1: "C",  # CyclingOwnBike
    2: "C",  # CyclingRentalBike
    3: "D",  # CarDriving
    4: "P",  # CarRentalDriving -> Petit Taxi (Red)
    7: "T",  # Train / Tram (disambiguated by ActiveRailKind)
    8: "B",  # Bus / Grand Taxi (disambiguated by ActiveBusKind)
}

_FEATURE_START_RE = re.compile(r'\{\s*"type"\s*:\s*"Feature"')


def resolve_leg_mode(
    active_capability: Any,
    route_main_modality: Any,
    active_rail_kind: Any = None,
    active_bus_kind: Any = None,
) -> str:
    """Resolve an 8-mode code ('W'|'D'|'P'|'G'|'B'|'C'|'T'|'R') from MARS telemetry fields."""
    rail_kind = str(active_rail_kind).strip() if active_rail_kind is not None else ""
    bus_kind = str(active_bus_kind).strip() if active_bus_kind is not None else ""

    def _finalize(code: str) -> str:
        if code == "T" and rail_kind == "Train":
            return "R"
        if code == "B" and bus_kind == "GrandTaxi":
            return "G"
        return code

    if active_capability is not None and not (isinstance(active_capability, float) and math.isnan(active_capability)):
        if isinstance(active_capability, (int, float)) and not isinstance(active_capability, bool):
            code = _ACTIVE_CAP_INT_TO_CODE.get(int(active_capability))
            if code is not None:
                return _finalize(code)
        else:
            s = str(active_capability).strip()
            if s.isdigit():
                code = _ACTIVE_CAP_INT_TO_CODE.get(int(s))
                if code is not None:
                    return _finalize(code)
            norm = re.sub(r"[^a-z]+", "", s.lower())
            if norm in _MODE_NAME_TO_CODE:
                return _finalize(_MODE_NAME_TO_CODE[norm])

    if route_main_modality is not None:
        norm = re.sub(r"[^a-z]+", "", str(route_main_modality).lower())
        if norm in _MODE_NAME_TO_CODE:
            return _finalize(_MODE_NAME_TO_CODE[norm])
    return "W"


def _quantize(val: float, scale: int = COORD_SCALE) -> int:
    return int(round(float(val) * scale))


def _collapse_stationary(points: List[Tuple[int, int, int]]) -> List[Tuple[int, int, int]]:
    """Collapse runs of identical quantized coordinates to entry + exit keyframes."""
    if len(points) <= 2:
        return points
    out: List[Tuple[int, int, int]] = [points[0]]
    for i in range(1, len(points) - 1):
        prev_pt = out[-1]
        curr_pt = points[i]
        next_pt = points[i + 1]
        same_as_prev = curr_pt[1] == prev_pt[1] and curr_pt[2] == prev_pt[2]
        same_as_next = curr_pt[1] == next_pt[1] and curr_pt[2] == next_pt[2]
        if same_as_prev and same_as_next:
            continue
        out.append(curr_pt)
    out.append(points[-1])
    return out


def encode_citizen_track(
    coords: Sequence[Sequence[float]],
    t_origin_unix: int,
    step_sec: int = 15,
    scale: int = COORD_SCALE,
) -> List[int]:
    """
    Downsample and delta-encode a citizen trajectory into a flat integer array:
    `[t0, lon0_e5, lat0_e5, dt1, dlon1_e5, dlat1_e5, ...]`.
    """
    raw: List[Tuple[int, int, int]] = []
    for c in coords:
        if len(c) < 2:
            continue
        t_rel = int(round(float(c[3]) - t_origin_unix)) if len(c) >= 4 else len(raw)
        lon_q = _quantize(c[0], scale)
        lat_q = _quantize(c[1], scale)
        raw.append((t_rel, lon_q, lat_q))

    if not raw:
        return []
    if len(raw) == 1:
        t0, x0, y0 = raw[0]
        return [t0, x0, y0]

    raw.sort(key=lambda item: item[0])
    collapsed = _collapse_stationary(raw)

    sampled: List[Tuple[int, int, int]] = [collapsed[0]]
    for idx in range(1, len(collapsed) - 1):
        prev_kept = sampled[-1]
        curr = collapsed[idx]
        nxt = collapsed[idx + 1]
        is_plateau_edge = (
            (curr[1] == prev_kept[1] and curr[2] == prev_kept[2] and (curr[1] != nxt[1] or curr[2] != nxt[2]))
            or (curr[1] == nxt[1] and curr[2] == nxt[2] and (curr[1] != prev_kept[1] or curr[2] != prev_kept[2]))
        )
        if is_plateau_edge or (curr[0] - prev_kept[0]) >= step_sec:
            sampled.append(curr)
    if sampled[-1] != collapsed[-1]:
        sampled.append(collapsed[-1])

    flat: List[int] = [sampled[0][0], sampled[0][1], sampled[0][2]]
    prev_t, prev_x, prev_y = sampled[0]
    for t_val, x_val, y_val in sampled[1:]:
        flat.extend((t_val - prev_t, x_val - prev_x, y_val - prev_y))
        prev_t, prev_x, prev_y = t_val, x_val, y_val
    return flat


def encode_transit_track(
    feature_segments: Sequence[Tuple[int, Sequence[Sequence[float]]]],
    t_origin_unix: int,
    step_sec: int = 10,
    scale: int = COORD_SCALE,
) -> List[int]:
    """
    Merge per-feature transit segments for a single vehicle into a flat integer array:
    `[t0, lon0_e5, lat0_e5, pax0, dt1, dlon1_e5, dlat1_e5, pax1, ...]`,
    preserving every passenger-count transition, endpoints, and `step_sec` cadence.
    """
    raw: List[Tuple[int, int, int, int]] = []
    for pax, coords in feature_segments:
        pax_int = max(0, int(pax))
        for c in coords:
            if len(c) < 2:
                continue
            t_rel = int(round(float(c[3]) - t_origin_unix)) if len(c) >= 4 else len(raw)
            raw.append((t_rel, _quantize(c[0], scale), _quantize(c[1], scale), pax_int))

    if not raw:
        return []
    raw.sort(key=lambda item: item[0])

    dedup: List[Tuple[int, int, int, int]] = []
    for pt in raw:
        if dedup and dedup[-1][0] == pt[0]:
            dedup[-1] = pt
        else:
            dedup.append(pt)

    if len(dedup) == 1:
        t0, x0, y0, p0 = dedup[0]
        return [t0, x0, y0, p0]

    sampled: List[Tuple[int, int, int, int]] = [dedup[0]]
    for idx in range(1, len(dedup) - 1):
        prev_kept = sampled[-1]
        prev_raw = dedup[idx - 1]
        curr = dedup[idx]
        pax_changed = curr[3] != prev_raw[3] or curr[3] != prev_kept[3]
        if pax_changed or (curr[0] - prev_kept[0]) >= step_sec:
            sampled.append(curr)
    if sampled[-1] != dedup[-1]:
        sampled.append(dedup[-1])

    flat: List[int] = [sampled[0][0], sampled[0][1], sampled[0][2], sampled[0][3]]
    prev_t, prev_x, prev_y = sampled[0][0], sampled[0][1], sampled[0][2]
    for t_val, x_val, y_val, pax_val in sampled[1:]:
        flat.extend((t_val - prev_t, x_val - prev_x, y_val - prev_y, pax_val))
        prev_t, prev_x, prev_y = t_val, x_val, y_val
    return flat


def iter_geojson_features(path: Path) -> Iterator[Dict[str, Any]]:
    """Stream GeoJSON Feature objects from arbitrarily large FeatureCollections."""
    if not path.is_file() or path.stat().st_size == 0:
        return

    if path.stat().st_size < 16 * 1024 * 1024:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        for feat in payload.get("features", []):
            if isinstance(feat, dict):
                yield feat
        return

    decoder = json.JSONDecoder()
    chunk_size = 8 * 1024 * 1024
    buf = ""
    with path.open("r", encoding="utf-8-sig") as fh:
        while True:
            chunk = fh.read(chunk_size)
            eof = not chunk
            if eof and not buf:
                break
            buf += chunk
            pos = 0
            while True:
                match = _FEATURE_START_RE.search(buf, pos)
                if match is None:
                    buf = buf[-32:] if not eof else ""
                    break
                start_idx = match.start()
                try:
                    feat, end_idx = decoder.raw_decode(buf, start_idx)
                except json.JSONDecodeError:
                    if eof:
                        buf = ""
                        break
                    buf = buf[start_idx:]
                    break
                if isinstance(feat, dict) and feat.get("type") == "Feature":
                    yield feat
                pos = end_idx
            if eof:
                break


def _round_coord(pt: Sequence[float], decimals: int = 5) -> List[float]:
    return [round(float(pt[0]), decimals), round(float(pt[1]), decimals)]


def _extract_linestrings(geom: Optional[Dict[str, Any]], decimals: int = 5) -> List[List[List[float]]]:
    if not geom:
        return []
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    if gtype == "LineString":
        return [[_round_coord(p, decimals) for p in coords if len(p) >= 2]]
    if gtype == "MultiLineString":
        return [[_round_coord(p, decimals) for p in line if len(p) >= 2] for line in coords]
    return []


def _extract_polygon_rings(geom: Optional[Dict[str, Any]], decimals: int = 5) -> List[List[List[float]]]:
    if not geom:
        return []
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings: List[List[List[float]]] = []
    if gtype == "Polygon" and coords:
        rings.append([_round_coord(p, decimals) for p in coords[0] if len(p) >= 2])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly:
                rings.append([_round_coord(p, decimals) for p in poly[0] if len(p) >= 2])
    return rings


def _extract_point(geom: Optional[Dict[str, Any]], decimals: int = 5) -> Optional[Tuple[float, float]]:
    if not geom:
        return None
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if gtype == "Point" and isinstance(coords, list) and len(coords) >= 2:
        return (round(float(coords[0]), decimals), round(float(coords[1]), decimals))
    if gtype == "MultiPoint" and isinstance(coords, list) and coords and len(coords[0]) >= 2:
        return (round(float(coords[0][0]), decimals), round(float(coords[0][1]), decimals))
    return None


def _ring_bbox_area(ring: Sequence[Sequence[float]]) -> float:
    if len(ring) < 3:
        return 0.0
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def build_static_layers(resources_dir: Path, max_buildings: int = 1200) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Build compact static Casablanca Corridor v2 map layers and bounding box (with v1 fallback)."""
    def _load(*names: str) -> List[Dict[str, Any]]:
        for name in names:
            p = resources_dir / name
            if p.is_file():
                return json.loads(p.read_text(encoding="utf-8-sig")).get("features", [])
        return []

    aoi_rings: List[List[List[float]]] = []
    for f in _load("casa_corridor_aoi.geojson", "casa_sidi_maarouf_aoi.geojson"):
        aoi_rings.extend(_extract_polygon_rings(f.get("geometry")))

    roads: List[List[List[float]]] = []
    seen_edges: set[Tuple[Tuple[float, float], ...]] = set()
    for f in _load("casa_corridor_drive_graph.geojson", "casa_sidi_maarouf_drive_graph.geojson"):
        for line in _extract_linestrings(f.get("geometry"), decimals=4):
            if len(line) < 2:
                continue
            # Keep endpoints for compact static background road rendering (saves ~1 MB on expanded corridor)
            dedup_line = [line[0], line[-1]] if line[0] != line[-1] else []
            if len(dedup_line) < 2:
                continue
            fwd = tuple((pt[0], pt[1]) for pt in dedup_line)
            rev = fwd[::-1]
            key = fwd if fwd <= rev else rev
            if key in seen_edges:
                continue
            seen_edges.add(key)
            roads.append(dedup_line)

    tram_network: List[Dict[str, Any]] = []
    tram_track: List[List[List[float]]] = []
    for f in _load("casablanca_tram_network.geojson", "casablanca_T1_graph.geojson"):
        props = f.get("properties") or {}
        ln = str(props.get("line") or props.get("lines") or "T1")
        for seg in _extract_linestrings(f.get("geometry")):
            tram_network.append({"line": ln, "coords": seg})
            tram_track.append(seg)

    oncf_rail: List[List[List[float]]] = []
    for f in _load("casablanca_oncf_rail.geojson"):
        oncf_rail.extend(_extract_linestrings(f.get("geometry")))

    bus_routes: List[Dict[str, Any]] = []
    bus_route: List[List[List[float]]] = []
    for f in _load("casablanca_bus_routes.geojson", "routes.geojson"):
        props = f.get("properties") or {}
        ln = str(props.get("line") or props.get("ref") or "L300")
        for seg in _extract_linestrings(f.get("geometry")):
            bus_routes.append({"line": ln, "coords": seg})
            bus_route.append(seg)

    tram_stations: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casablanca_tram_stations.geojson", "casablanca_T1_stations.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        lines_str = str(props.get("lines") or "T1")
        line_list = [x.strip() for x in lines_str.split(",") if x.strip()]
        tram_stations.append(
            {
                "id": str(props.get("id", idx)),
                "name": str(props.get("short_name") or props.get("name") or f"Tram Stop {idx + 1}"),
                "line": lines_str,
                "interchange": len(line_list) > 1,
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    oncf_stations: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casablanca_oncf_stations.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        oncf_stations.append(
            {
                "id": str(props.get("id", idx)),
                "name": str(props.get("short_name") or props.get("name") or f"ONCF Station {idx + 1}"),
                "line": str(props.get("lines") or "TNR"),
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    bus_stations: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casablanca_bus_stations.geojson", "stations.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        bus_stations.append(
            {
                "id": str(props.get("id", idx)),
                "name": str(props.get("short_name") or props.get("name") or f"Bus Stop {idx + 1}"),
                "line": str(props.get("lines") or "L300"),
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    bike_stations: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casa_corridor_bike_hubs.geojson", "bicycle_rental_sidi_maarouf.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        cap_raw = next((props[k] for k in ("Anzahl", "amount", "capacity") if props.get(k) is not None), 10)
        try:
            cap_val = int(cap_raw)
        except (TypeError, ValueError):
            cap_val = 10
        bike_stations.append(
            {
                "id": str(props.get("osm_id") or props.get("id") or f"bike-{idx + 1}"),
                "name": str(props.get("name") or f"Bike Hub {idx + 1}"),
                "capacity": cap_val,
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    car_parking: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casa_corridor_car_parking.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        try:
            cap_val = int(props.get("capacity") or props.get("area") or 30)
        except (TypeError, ValueError):
            cap_val = 30
        car_parking.append(
            {
                "id": str(props.get("id") or f"park-{idx + 1}"),
                "name": str(props.get("name") or f"Parking {idx + 1}"),
                "capacity": cap_val,
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    petit_taxi_stands: List[Dict[str, Any]] = []
    for idx, f in enumerate(_load("casa_corridor_petit_taxi_stands.geojson")):
        pt = _extract_point(f.get("geometry"))
        if pt is None:
            continue
        props = f.get("properties") or {}
        try:
            cnt = int(props.get("count") or 8)
        except (TypeError, ValueError):
            cnt = 8
        petit_taxi_stands.append(
            {
                "id": str(props.get("id") or f"PT{idx + 1:02d}"),
                "name": str(props.get("name") or f"Petit Taxi Stand {idx + 1}"),
                "count": cnt,
                "lon": pt[0],
                "lat": pt[1],
            }
        )

    landuse: List[Dict[str, Any]] = []
    for f in _load("casa_corridor_landuse.geojson", "casa_landuse.geojson"):
        props = f.get("properties") or {}
        kind = str(props.get("kind") or props.get("landuse") or props.get("leisure") or "urban")
        rings = _extract_polygon_rings(f.get("geometry"), decimals=4)
        if rings:
            thinned = [r[:: max(1, len(r) // 24)] + ([r[-1]] if r[-1] != r[0] else []) for r in rings]
            landuse.append({"kind": kind, "rings": thinned})

    building_candidates: List[Tuple[float, List[List[float]]]] = []
    for f in _load("casa_corridor_buildings.geojson", "casa_buildings.geojson"):
        for ring in _extract_polygon_rings(f.get("geometry"), decimals=4):
            if len(ring) >= 4:
                building_candidates.append((_ring_bbox_area(ring), ring[:10]))
    building_candidates.sort(key=lambda item: item[0], reverse=True)
    buildings = [ring for _, ring in building_candidates[:max_buildings]]

    all_pts: List[Tuple[float, float]] = []
    for r in aoi_rings:
        all_pts.extend((p[0], p[1]) for p in r)
    for st in tram_stations + oncf_stations + bus_stations + bike_stations:
        all_pts.append((st["lon"], st["lat"]))
    if not all_pts:
        all_pts = [(-7.685, 33.495), (-7.600, 33.582)]

    bounds = {
        "minLon": round(min(p[0] for p in all_pts), 5),
        "maxLon": round(max(p[0] for p in all_pts), 5),
        "minLat": round(min(p[1] for p in all_pts), 5),
        "maxLat": round(max(p[1] for p in all_pts), 5),
    }

    static_layers = {
        "aoi": aoi_rings,
        "landuse": landuse,
        "buildings": buildings,
        "roads": roads,
        "tramNetwork": tram_network,
        "tramTrack": tram_track,
        "oncfRail": oncf_rail,
        "busRoutes": bus_routes,
        "busRoute": bus_route,
        "tramStations": tram_stations,
        "oncfStations": oncf_stations,
        "busStations": bus_stations,
        "bikeStations": bike_stations,
        "carParking": car_parking,
        "petitTaxiStands": petit_taxi_stands,
    }
    return static_layers, bounds


def _resolve_raw_scenario_dir(scenario_root: Path) -> Optional[Path]:
    """Return `seed_1` when multi-seed outputs exist, otherwise `scenario_root` directly."""
    seed1 = scenario_root / "seed_1"
    if (seed1 / "Citizen_trips.geojson").is_file():
        return seed1
    if (scenario_root / "Citizen_trips.geojson").is_file():
        return scenario_root
    return None


def _export_scenario_file(
    scenario_id: str,
    raw_scenario_dir: Path,
    citizen_step_sec: int,
    transit_step_sec: int,
    t_origin_unix: int = DEFAULT_T_ORIGIN_UNIX,
) -> Dict[str, Any]:
    citizens: List[Dict[str, Any]] = []
    citizen_path = raw_scenario_dir / "Citizen_trips.geojson"
    for feat in iter_geojson_features(citizen_path):
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if geom.get("type") == "MultiLineString":
            coords = [pt for line in coords for pt in line]
        if not coords:
            continue
        props = feat.get("properties") or {}
        flat = encode_citizen_track(coords, t_origin_unix, step_sec=citizen_step_sec)
        if not flat:
            continue
        rail_kind = props.get("ActiveRailKind")
        bus_kind = props.get("ActiveBusKind")
        leg_mode = resolve_leg_mode(props.get("ActiveCapability"), props.get("RouteMainModality"), rail_kind, bus_kind)
        main_mode = resolve_leg_mode(None, props.get("RouteMainModality"), rail_kind, bus_kind)
        chain_tokens = parse_sequence(props.get("RouteModalities"))
        chain_str = " > ".join(chain_tokens) if chain_tokens else str(props.get("RouteMainModality") or "Walking")
        try:
            route_len = int(round(float(props.get("RouteLength") or 0)))
        except (TypeError, ValueError):
            route_len = 0
        citizens.append(
            {
                "m": leg_mode,
                "mm": main_mode,
                "c": chain_str,
                "l": route_len,
                "p": flat,
            }
        )

    transit: List[Dict[str, Any]] = []
    for fname, mode_code, default_line, default_cap in [
        ("BusDriver_trips.geojson", "B", "L300", VEHICLE_CAPACITIES["Bus"]),
        ("TramDriver_trips.geojson", "T", "T1", VEHICLE_CAPACITIES["Tram"]),
        ("TrainDriver_trips.geojson", "R", "TNR", VEHICLE_CAPACITIES["Train"]),
    ]:
        grouped: Dict[int, List[Tuple[int, Sequence[Sequence[float]]]]] = defaultdict(list)
        line_by_id: Dict[int, str] = {}
        tpath = raw_scenario_dir / fname
        for idx, feat in enumerate(iter_geojson_features(tpath)):
            geom = feat.get("geometry") or {}
            coords = geom.get("coordinates") or []
            if not coords:
                continue
            props = feat.get("properties") or {}
            sid_raw = props.get("StableId", idx)
            try:
                sid = int(sid_raw)
            except (TypeError, ValueError):
                sid = idx
            pax_raw = props.get("PassengerAmount", 0)
            try:
                pax = int(pax_raw)
            except (TypeError, ValueError):
                pax = 0
            grouped[sid].append((pax, coords))
            line_by_id[sid] = str(props.get("Line") or default_line)

        for sid in sorted(grouped.keys()):
            flat = encode_transit_track(grouped[sid], t_origin_unix, step_sec=transit_step_sec)
            if not flat:
                continue
            ln = line_by_id[sid]
            eff_mode = "G" if (mode_code == "B" and ln.upper().startswith("GT")) else mode_code
            transit.append(
                {
                    "m": eff_mode,
                    "id": sid,
                    "line": ln,
                    "cap": LINE_CAPACITIES.get(ln, default_cap),
                    "p": flat,
                }
            )

    return {
        "id": scenario_id,
        "tOriginUnix": t_origin_unix,
        "scale": COORD_SCALE,
        "citizens": citizens,
        "transit": transit,
    }


def _sanitize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {k: (None if pd.isna(v) else v) for k, v in row.items()}


def _write_strict_json(path: Path, payload: Any) -> int:
    text = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def export_web_bundle(
    resources_dir: Path,
    raw_results_dir: Path,
    eval_results_dir: Path,
    output_dir: Path,
    citizen_step_sec: int = 15,
    transit_step_sec: int = 10,
    max_total_bytes: int = 6 * 1024 * 1024,
) -> Dict[str, Any]:
    """Export static_layers.json, scenarios/*.json, and manifest.json within the 6 MiB budget."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scenarios_out = output_dir / "scenarios"
    scenarios_out.mkdir(parents=True, exist_ok=True)

    cmp_csv = eval_results_dir / "scenario_comparison.csv"
    cmp_df = pd.read_csv(cmp_csv) if cmp_csv.is_file() else pd.DataFrame()
    csv_bytes = 0
    if cmp_csv.is_file():
        csv_text = cmp_csv.read_text(encoding="utf-8")
        (output_dir / "scenario_comparison.csv").write_text(csv_text, encoding="utf-8")
        csv_bytes = len(csv_text.encode("utf-8"))
    cmp_by_id = {
        str(r["scenario"]): _sanitize_row(r)
        for r in cmp_df.to_dict(orient="records")
    }

    em_csv = eval_results_dir / "emissions_comparison.csv"
    em_df = pd.read_csv(em_csv) if em_csv.is_file() else pd.DataFrame()
    em_by_id = {
        str(r["scenario"]): _sanitize_row(r)
        for r in em_df.to_dict(orient="records")
    }
    val_path = eval_results_dir / "empirical_validation.json"
    validation_data = json.loads(val_path.read_text(encoding="utf-8")) if val_path.is_file() else {}

    discovered: List[Tuple[str, Path]] = []
    for p in sorted(
        (d for d in raw_results_dir.iterdir() if d.is_dir()),
        key=lambda d: (
            PREFERRED_SCENARIO_ORDER.index(d.name) if d.name in PREFERRED_SCENARIO_ORDER else 99,
            d.name,
        ),
    ):
        resolved = _resolve_raw_scenario_dir(p)
        if resolved is not None:
            discovered.append((p.name, resolved))

    scenario_ids = [sid for sid, _ in discovered]

    profiles = [
        (1200, citizen_step_sec, transit_step_sec),
        (800, max(citizen_step_sec, 20), max(transit_step_sec, 15)),
        (500, max(citizen_step_sec, 30), max(transit_step_sec, 20)),
        (300, max(citizen_step_sec, 45), max(transit_step_sec, 30)),
        (200, max(citizen_step_sec, 60), max(transit_step_sec, 45)),
    ]

    total_bytes = 0
    used_citizen_step = citizen_step_sec
    used_transit_step = transit_step_sec
    manifest: Dict[str, Any] = {}
    # Cache encoded scenario bundles by (c_step, t_step) so building-only retries never re-stream ~1.5 GB GeoJSON
    encoded_cache: Dict[Tuple[int, int], Tuple[int, List[Dict[str, Any]]]] = {}
    seen_profiles: set[Tuple[int, int, int]] = set()

    for max_bldg, c_step, t_step in profiles:
        if (max_bldg, c_step, t_step) in seen_profiles:
            continue
        seen_profiles.add((max_bldg, c_step, t_step))
        used_citizen_step = c_step
        used_transit_step = t_step
        static_layers, bounds = build_static_layers(resources_dir, max_buildings=max_bldg)
        static_bytes = _write_strict_json(output_dir / "static_layers.json", static_layers)

        cadence_key = (c_step, t_step)
        if cadence_key in encoded_cache:
            scen_bytes, scenario_entries = encoded_cache[cadence_key]
        else:
            scenario_entries = []
            scen_bytes = 0
            for sid, raw_dir in discovered:
                bundle = _export_scenario_file(
                    sid,
                    raw_dir,
                    citizen_step_sec=c_step,
                    transit_step_sec=t_step,
                )
                scen_bytes += _write_strict_json(scenarios_out / f"{sid}.json", bundle)

                summary_path = eval_results_dir / sid / "summary.json"
                summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
                meta = SCENARIO_METADATA.get(
                    sid,
                    {"label": sid.replace("_", " ").title(), "shortLabel": sid, "description": ""},
                )
                scenario_entries.append(
                    {
                        "id": sid,
                        "label": meta["label"],
                        "shortLabel": meta["shortLabel"],
                        "description": meta["description"],
                        "dataFile": f"data/scenarios/{sid}.json",
                        "citizenSegments": len(bundle["citizens"]),
                        "transitVehicles": len(bundle["transit"]),
                        "summary": summary,
                        "comparison": cmp_by_id.get(sid, {}),
                        "emissions": em_by_id.get(sid, {}),
                    }
                )
            encoded_cache[cadence_key] = (scen_bytes, scenario_entries)

        manifest = {
            "version": "5.0.0",
            "modes": ["W", "D", "P", "G", "B", "C", "T", "R"],
            "lines": PREFERRED_LINE_ORDER,
            "validation": validation_data,
            "window": {
                "startIso": "2025-01-01T07:00:00",
                "endIso": "2025-01-01T10:00:00",
                "durationSec": WINDOW_DURATION_SEC,
                "tOriginUnix": DEFAULT_T_ORIGIN_UNIX,
            },
            "sampling": {
                "citizenStepSec": used_citizen_step,
                "transitStepSec": used_transit_step,
                "coordDecimals": 5,
                "scale": COORD_SCALE,
            },
            "bounds": bounds,
            "defaultScenario": "baseline" if "baseline" in scenario_ids else (scenario_ids[0] if scenario_ids else ""),
            "scenarios": scenario_entries,
        }
        manifest_bytes = _write_strict_json(output_dir / "manifest.json", manifest)
        total_bytes = static_bytes + scen_bytes + manifest_bytes + csv_bytes
        if total_bytes <= max_total_bytes:
            break

    return {
        "total_bytes": total_bytes,
        "citizen_step_sec": used_citizen_step,
        "transit_step_sec": used_transit_step,
        "scenarios": scenario_ids,
    }
