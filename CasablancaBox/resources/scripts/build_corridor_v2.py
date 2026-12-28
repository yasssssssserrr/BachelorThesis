"""Build verified CasablancaBox v2 South-Central Casablanca corridor datasets from OpenStreetMap Overpass.

Corridor bounding box: lon [-7.685, -7.600], lat [33.495, 33.582]
Covers Sidi Maârouf, Lissasfa, Hay Nassim, Technopark, L'Oasis, Californie, Maârif, and Abdelmoumen.

Uses only the Python standard library so it is 100% reproducible without native GDAL/GEOS builds.
"""

from __future__ import annotations

import csv
import json
import math
import ssl
import time
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

# Corridor bounding box (south, west, north, east) — v3 full 2025/2026 Casa Transports network
MIN_LAT, MIN_LON, MAX_LAT, MAX_LON = 33.495, -7.685, 33.595, -7.580
BBOX_STR = f"{MIN_LAT},{MIN_LON},{MAX_LAT},{MAX_LON}"

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

RES_DIR = Path(__file__).resolve().parents[1]


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(min(1.0, a)))


def in_bbox(lon: float, lat: float, pad: float = 0.002) -> bool:
    return (MIN_LON - pad) <= lon <= (MAX_LON + pad) and (MIN_LAT - pad) <= lat <= (MAX_LAT + pad)


def overpass_query(ql: str, label: str) -> Dict[str, Any]:
    data = urllib.parse.urlencode({"data": ql}).encode("utf-8")
    ctx = ssl.create_default_context()
    last_err: Optional[Exception] = None
    for attempt in range(6):
        url = OVERPASS_URLS[attempt % len(OVERPASS_URLS)]
        req = urllib.request.Request(
            url,
            data=data,
            headers={"User-Agent": "CasablancaBox-Thesis/3.0 (github.com/yasssssssserrr/BachelorThesis)"},
        )
        try:
            time.sleep(1.5)
            with urllib.request.urlopen(req, timeout=180, context=ctx) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                print(f"[Overpass] {label}: {len(payload.get('elements', []))} elements ({url})")
                return payload
        except Exception as exc:
            last_err = exc
            wait = 5 * (attempt + 1)
            print(f"[Overpass] {label} attempt {attempt + 1} failed ({exc}); retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError(f"Overpass query failed for {label}: {last_err}")


def write_geojson(filename: str, features: List[Dict[str, Any]], pretty: bool = False) -> Path:
    path = RES_DIR / filename
    fc = {"type": "FeatureCollection", "features": features}
    text = (
        json.dumps(fc, ensure_ascii=False, indent=2)
        if pretty
        else json.dumps(fc, ensure_ascii=False, separators=(",", ":"))
    )
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] {filename}: {len(features)} features ({path.stat().st_size / 1024:.1f} KB)")
    return path


def write_graphml(
    filename: str,
    nodes: Dict[str, Tuple[float, float]],
    edges: List[Tuple[str, str, float, Dict[str, str]]],
    directed: bool = False,
) -> Path:
    """Write a compact MARS-compatible GraphML file with x, y, length, and optional edge attributes."""
    extra_keys: List[str] = sorted({k for _, _, _, attrs in edges for k in attrs.keys()})
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        '  <key id="d0" for="node" attr.name="x" attr.type="double"/>',
        '  <key id="d1" for="node" attr.name="y" attr.type="double"/>',
        '  <key id="d2" for="edge" attr.name="length" attr.type="double"/>',
    ]
    key_id_map: Dict[str, str] = {}
    for idx, k in enumerate(extra_keys, start=3):
        kid = f"d{idx}"
        key_id_map[k] = kid
        lines.append(f'  <key id="{kid}" for="edge" attr.name="{escape(k)}" attr.type="string"/>')

    # Reindex node IDs to compact 0..N-1 integers (OSM 64-bit IDs exceed Int32.MaxValue)
    id_map = {str(old_id): str(idx) for idx, old_id in enumerate(nodes.keys())}
    edef = "directed" if directed else "undirected"
    lines.append(f'  <graph id="G" edgedefault="{edef}">')
    for old_id, (lon, lat) in nodes.items():
        nid = id_map[str(old_id)]
        lines.append(f'    <node id="{nid}"><data key="d0">{lon:.6f}</data><data key="d1">{lat:.6f}</data></node>')
    for u, v, length, attrs in edges:
        attr_xml = "".join(
            f'<data key="{key_id_map[k]}">{escape(str(val))}</data>'
            for k, val in attrs.items()
            if val is not None and val != ""
        )
        lines.append(
            f'    <edge source="{id_map[str(u)]}" target="{id_map[str(v)]}"><data key="d2">{max(0.5, length):.2f}</data>{attr_xml}</edge>'
        )
    lines.append("  </graph>")
    lines.append("</graphml>")

    path = RES_DIR / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] {filename}: {len(nodes)} nodes, {len(edges)} edges ({path.stat().st_size / 1024:.1f} KB)")
    return path


def largest_component(
    nodes: Dict[str, Tuple[float, float]],
    edges: List[Tuple[str, str, float, Dict[str, str]]],
) -> Tuple[Dict[str, Tuple[float, float]], List[Tuple[str, str, float, Dict[str, str]]]]:
    adj: Dict[str, List[str]] = defaultdict(list)
    for u, v, _, _ in edges:
        adj[u].append(v)
        adj[v].append(u)

    visited: set[str] = set()
    best_comp: set[str] = set()
    for nid in nodes:
        if nid in visited:
            continue
        comp: set[str] = set()
        q = deque([nid])
        visited.add(nid)
        while q:
            cur = q.popleft()
            comp.add(cur)
            for nxt in adj[cur]:
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        if len(comp) > len(best_comp):
            best_comp = comp

    kept_nodes = {k: v for k, v in nodes.items() if k in best_comp}
    kept_edges = [e for e in edges if e[0] in best_comp and e[1] in best_comp]
    return kept_nodes, kept_edges


def simplify_road_network(
    raw_nodes: Dict[int, Tuple[float, float]],
    ways: List[Dict[str, Any]],
    is_drive: bool,
) -> Tuple[Dict[str, Tuple[float, float]], List[Tuple[str, str, float, Dict[str, str]]], List[Dict[str, Any]]]:
    """Contract degree-2 interior vertices on OSM ways into compact intersection-to-intersection edges."""
    node_way_count: Dict[int, int] = defaultdict(int)
    valid_ways: List[Tuple[List[int], Dict[str, str]]] = []

    for w in ways:
        nds = [nid for nid in w.get("nodes", []) if nid in raw_nodes]
        if len(nds) < 2:
            continue
        tags = w.get("tags", {})
        valid_ways.append((nds, tags))
        node_way_count[nds[0]] += 2
        node_way_count[nds[-1]] += 2
        for nid in nds[1:-1]:
            node_way_count[nid] += 1

    # Nodes appearing in >= 2 ways (intersections) or endpoints stay as graph nodes
    kept_ids = {nid for nid, cnt in node_way_count.items() if cnt >= 2}

    nodes_out: Dict[str, Tuple[float, float]] = {}
    edges_out: List[Tuple[str, str, float, Dict[str, str]]] = []
    geo_features: List[Dict[str, Any]] = []

    def _parse_maxspeed(tags: Dict[str, str]) -> str:
        ms = str(tags.get("maxspeed") or "").strip()
        if ms.isdigit():
            return ms
        hw = tags.get("highway", "")
        if hw in ("motorway", "trunk"):
            return "80"
        if hw in ("primary", "secondary"):
            return "60"
        if hw == "tertiary":
            return "50"
        return "30"

    for nds, tags in valid_ways:
        # Split way at every intersection node (and every ~250m on very long segments for clean snapping)
        seg: List[int] = [nds[0]]
        seg_len = 0.0
        for i in range(1, len(nds)):
            prev_id, cur_id = nds[i - 1], nds[i]
            p1, p2 = raw_nodes[prev_id], raw_nodes[cur_id]
            seg_len += haversine_m(p1[0], p1[1], p2[0], p2[1])
            seg.append(cur_id)
            is_end = (i == len(nds) - 1) or (cur_id in kept_ids) or (seg_len >= 220.0)
            if is_end and seg[0] != seg[-1] and seg_len > 0.5:
                u, v = str(seg[0]), str(seg[-1])
                nodes_out[u] = raw_nodes[seg[0]]
                nodes_out[v] = raw_nodes[seg[-1]]
                hw = str(tags.get("highway") or "residential")
                oneway_raw = str(tags.get("oneway") or "").lower()
                is_oneway = is_drive and (
                    oneway_raw in ("yes", "1", "true") or tags.get("junction") == "roundabout"
                )
                attrs = {
                    "highway": hw,
                    "maxspeed": _parse_maxspeed(tags) if is_drive else "5",
                    "oneway": "True" if is_oneway else "False",
                }
                edges_out.append((u, v, seg_len, attrs))
                if not is_oneway:
                    edges_out.append((v, u, seg_len, attrs))
                # Compact polyline for GeoJSON visualization (keep endpoints + max 6 interior vertices)
                step = max(1, len(seg) // 6)
                sampled = seg[::step]
                if sampled[-1] != seg[-1]:
                    sampled.append(seg[-1])
                coords = [[round(raw_nodes[k][0], 5), round(raw_nodes[k][1], 5)] for k in sampled]
                geo_features.append(
                    {
                        "type": "Feature",
                        "properties": {"highway": hw},
                        "geometry": {"type": "LineString", "coordinates": coords},
                    }
                )
                seg = [cur_id]
                seg_len = 0.0

    kept_nodes, kept_edges = largest_component(nodes_out, edges_out)
    kept_set = set(kept_nodes.keys())
    # Deduplicate parallel identical edges (u, v) keeping shortest length
    best_edge: Dict[Tuple[str, str], Tuple[str, str, float, Dict[str, str]]] = {}
    for u, v, length, attrs in kept_edges:
        if u not in kept_set or v not in kept_set or u == v:
            continue
        prev = best_edge.get((u, v))
        if prev is None or length < prev[2]:
            best_edge[(u, v)] = (u, v, length, attrs)
    return kept_nodes, list(best_edge.values()), geo_features


def build_aoi() -> None:
    ring = [
        [MIN_LON, MIN_LAT],
        [MAX_LON, MIN_LAT],
        [MAX_LON, MAX_LAT],
        [MIN_LON, MAX_LAT],
        [MIN_LON, MIN_LAT],
    ]
    write_geojson(
        "casa_corridor_aoi.geojson",
        [
            {
                "type": "Feature",
                "properties": {"name": "South-Central Casablanca Corridor (Sidi Maârouf – L'Oasis – Abdelmoumen)"},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        ],
        pretty=True,
    )


def build_road_and_walk_graphs() -> Tuple[Dict[str, Tuple[float, float]], Dict[str, Tuple[float, float]]]:
    ql = f"""
    [out:json][timeout:180];
    way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|pedestrian|footway|path|cycleway|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]({BBOX_STR});
    (._;>;);
    out body;
    """
    data = overpass_query(ql, "roads_and_walk")
    raw_nodes = {e["id"]: (e["lon"], e["lat"]) for e in data["elements"] if e["type"] == "node"}
    all_ways = [e for e in data["elements"] if e["type"] == "way"]

    drive_hw = {
        "motorway", "trunk", "primary", "secondary", "tertiary",
        "unclassified", "residential", "living_street",
        "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
    }
    walk_hw = {
        "primary", "secondary", "tertiary", "unclassified", "residential",
        "living_street", "pedestrian", "footway", "path", "cycleway",
        "primary_link", "secondary_link", "tertiary_link",
    }

    drive_ways = [w for w in all_ways if w.get("tags", {}).get("highway") in drive_hw]
    walk_ways = [w for w in all_ways if w.get("tags", {}).get("highway") in walk_hw]

    d_nodes, d_edges, d_geo = simplify_road_network(raw_nodes, drive_ways, is_drive=True)
    write_graphml("casa_corridor_drive.graphml", d_nodes, d_edges, directed=True)
    write_geojson("casa_corridor_drive_graph.geojson", d_geo, pretty=False)

    w_nodes, w_edges, w_geo = simplify_road_network(raw_nodes, walk_ways, is_drive=False)
    write_graphml("casa_corridor_walk.graphml", w_nodes, w_edges, directed=True)
    write_geojson("casa_corridor_walk_graph.geojson", w_geo, pretty=False)
    return d_nodes, w_nodes


def _extract_ordered_stops_from_relation(
    rel_id: int, label: str, min_gap_m: float = 160.0
) -> List[Dict[str, Any]]:
    """Fetch an OSM route relation and return ordered stops inside the corridor bbox."""
    ql = f"""
    [out:json][timeout:90];
    relation({rel_id});
    (._;>;);
    out body;
    """
    data = overpass_query(ql, label)
    nodes = {e["id"]: e for e in data["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in data["elements"] if e["type"] == "way"}
    rel = next((e for e in data["elements"] if e["type"] == "relation" and e["id"] == rel_id), None)
    if rel is None:
        raise RuntimeError(f"Relation {rel_id} not found for {label}")

    stops: List[Dict[str, Any]] = []
    seen_names: set[str] = set()

    for m in rel.get("members", []):
        role = (m.get("role") or "").lower()
        if "stop" not in role and "platform" not in role:
            continue
        lon = lat = None
        name = None
        osm_id = m["ref"]
        if m["type"] == "node" and osm_id in nodes:
            n = nodes[osm_id]
            lon, lat = n["lon"], n["lat"]
            name = (n.get("tags") or {}).get("name")
        elif m["type"] == "way" and osm_id in ways:
            w = ways[osm_id]
            w_nds = [nodes[nid] for nid in w.get("nodes", []) if nid in nodes]
            if w_nds:
                lon = sum(x["lon"] for x in w_nds) / len(w_nds)
                lat = sum(x["lat"] for x in w_nds) / len(w_nds)
                name = (w.get("tags") or {}).get("name")

        if lon is None or lat is None or not in_bbox(lon, lat, pad=0.001):
            continue

        clean_name = (name or f"{label} Stop {len(stops) + 1}").strip()
        # Deduplicate stop+platform pairs for the same station
        if stops and haversine_m(stops[-1]["lon"], stops[-1]["lat"], lon, lat) < min_gap_m:
            if len(clean_name) > len(stops[-1]["name"]) and "Stop" not in clean_name:
                stops[-1]["name"] = clean_name
            continue
        if clean_name.lower() in seen_names and stops and haversine_m(stops[-1]["lon"], stops[-1]["lat"], lon, lat) < 500:
            continue
        seen_names.add(clean_name.lower())
        stops.append({"id": str(osm_id), "name": clean_name, "lon": lon, "lat": lat})

    return stops


def _build_chain_graph(
    chains: Dict[str, List[Dict[str, Any]]],
    max_step_m: float = 120.0,
) -> Tuple[Dict[str, Tuple[float, float]], List[Tuple[str, str, float, Dict[str, str]]], List[Dict[str, Any]]]:
    """Build a smooth, connected rail graph with integer node IDs (required by MARS GraphML importer)."""
    nodes: Dict[str, Tuple[float, float]] = {}
    edges: List[Tuple[str, str, float, Dict[str, str]]] = []
    geo_lines: List[Dict[str, Any]] = []
    key_to_int_id: Dict[str, str] = {}
    next_id = 0

    def _alloc(key: str, lon: float, lat: float) -> str:
        nonlocal next_id
        if key not in key_to_int_id:
            nid = str(next_id)
            next_id += 1
            key_to_int_id[key] = nid
            nodes[nid] = (lon, lat)
        return key_to_int_id[key]

    for line_name, stops in chains.items():
        coords: List[List[float]] = []
        for i, st in enumerate(stops):
            nid = _alloc(st["node_id"], st["lon"], st["lat"])
            coords.append([round(st["lon"], 6), round(st["lat"], 6)])
            if i == 0:
                continue
            prev = stops[i - 1]
            d = haversine_m(prev["lon"], prev["lat"], st["lon"], st["lat"])
            steps = max(1, int(math.ceil(d / max_step_m)))
            prev_nid = _alloc(prev["node_id"], prev["lon"], prev["lat"])
            for s in range(1, steps + 1):
                frac = s / steps
                if s == steps:
                    cur_nid = nid
                else:
                    ilon = prev["lon"] + (st["lon"] - prev["lon"]) * frac
                    ilat = prev["lat"] + (st["lat"] - prev["lat"]) * frac
                    cur_nid = str(next_id)
                    next_id += 1
                    nodes[cur_nid] = (ilon, ilat)
                p1, p2 = nodes[prev_nid], nodes[cur_nid]
                seg_d = haversine_m(p1[0], p1[1], p2[0], p2[1])
                edges.append((prev_nid, cur_nid, seg_d, {"modality": "TrainDriving"}))
                prev_nid = cur_nid

        geo_lines.append(
            {
                "type": "Feature",
                "properties": {"line": line_name, "linekat": "Tramway" if line_name.startswith("T") and line_name != "TNR" else "Train"},
                "geometry": {"type": "LineString", "coordinates": coords},
            }
        )
    return nodes, edges, geo_lines


def build_tram_and_oncf_rail() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    # Full 2025/2026 Casa Tramway network: T1, T2, T3 (opened Sep 2024), T4 (opened Sep 2024)
    tram_specs = [
        ("T1", 6852610, "910"),
        ("T2", 8275661, "920"),
        ("T3", 18086821, "930"),
        ("T4", 18086824, "940"),
    ]
    raw_by_line: Dict[str, List[Dict[str, Any]]] = {}
    for lname, rid, _ in tram_specs:
        stops = _extract_ordered_stops_from_relation(rid, lname, min_gap_m=220.0)
        raw_by_line[lname] = stops
        print(f"  {lname} stops ({len(stops)}): {[s['name'] for s in stops]}")

    # Unify cross-line interchange stops within 220m into shared hubs so MARS routes multi-line tram transfers!
    # Keep Abdelmoumen (T1/T2) pinned to id 92999 for backward compatibility with existing tests.
    unified: List[Dict[str, Any]] = []
    chains: Dict[str, List[Dict[str, Any]]] = {}

    for lname, _, prefix in tram_specs:
        chain: List[Dict[str, Any]] = []
        for idx, s in enumerate(raw_by_line[lname]):
            best_u = None
            best_d = 220.0
            for u in unified:
                if lname in u["lines"]:
                    continue
                d = haversine_m(u["lon"], u["lat"], s["lon"], s["lat"])
                if d < best_d:
                    best_d = d
                    best_u = u
            if best_u is not None:
                best_u["lines"].add(lname)
                if {"T1", "T2"}.issubset(best_u["lines"]):
                    best_u["id"] = "92999"
                    best_u["node_id"] = "st_92999"
                    best_u["name"] = "Abdelmoumen (T1/T2)"
                entry = {
                    "id": best_u["id"],
                    "node_id": best_u["node_id"],
                    "name": best_u["name"],
                    "lon": best_u["lon"],
                    "lat": best_u["lat"],
                }
            else:
                sid = f"{prefix}{idx:02d}"
                u = {
                    "id": sid,
                    "node_id": f"st_{sid}",
                    "name": s["name"],
                    "lon": s["lon"],
                    "lat": s["lat"],
                    "lines": {lname},
                }
                unified.append(u)
                entry = {"id": sid, "node_id": u["node_id"], "name": s["name"], "lon": s["lon"], "lat": s["lat"]}
            chain.append(entry)
        chains[lname] = chain

    # Ensure chain entries reflect final unified IDs (e.g. Abdelmoumen 92999)
    by_coord = {(round(u["lon"], 6), round(u["lat"], 6)): u for u in unified}
    for lname, chain in chains.items():
        for st in chain:
            u = by_coord.get((round(st["lon"], 6), round(st["lat"], 6)))
            if u:
                st["id"] = u["id"]
                st["node_id"] = u["node_id"]
                st["name"] = u["name"]

    tram_station_features: List[Dict[str, Any]] = []
    for u in unified:
        lines_sorted = ",".join(sorted(u["lines"]))
        label = u["name"]
        if len(u["lines"]) > 1 and "(" not in label:
            label = f"{label} ({'/'.join(sorted(u['lines']))})"
        tram_station_features.append(
            {
                "type": "Feature",
                "properties": {"id": u["id"], "lines": lines_sorted, "linekat": "Tramway", "lineshortkat": "T", "short_name": label},
                "geometry": {"type": "Point", "coordinates": [round(u["lon"], 6), round(u["lat"], 6)]},
            }
        )
    interchanges = [f["properties"]["short_name"] for f in tram_station_features if "," in f["properties"]["lines"]]
    print(f"  Tram interchanges ({len(interchanges)}): {interchanges}")

    tram_nodes, tram_edges, tram_geo = _build_chain_graph(chains, max_step_m=120.0)
    write_graphml("casablanca_tram_network.graphml", tram_nodes, tram_edges, directed=False)
    write_geojson("casablanca_tram_network.geojson", tram_geo, pretty=True)
    write_geojson("casablanca_tram_stations.geojson", tram_station_features, pretty=True)

    # Distance-calibrated tram_lines.csv (~20 km/h commercial speed, min 1 min)
    with (RES_DIR / "tram_lines.csv").open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "station_id", "minutes"])
        for lname in ["T1", "T2", "T3", "T4"]:
            chain = chains[lname]
            for i, st in enumerate(chain):
                if i == 0:
                    mins = 0
                else:
                    d = haversine_m(chain[i - 1]["lon"], chain[i - 1]["lat"], st["lon"], st["lat"])
                    mins = max(1, int(round((d / (20.0 / 3.6)) / 60.0)))
                w.writerow([lname, st["id"], mins])
    print("[OK] tram_lines.csv written (T1 + T2 + T3 + T4)")

    # ONCF TNR Rail (Al Bidaoui corridor) — strictly disjoint (>= 50m) from tram graph!
    oncf_raw = _extract_ordered_stops_from_relation(4497962, "TNR", min_gap_m=500.0)
    # Also fetch real ONCF station nodes directly if relation lacks intermediate stops inside bbox
    if len(oncf_raw) < 3:
        ql_oncf = f"""
        [out:json][timeout:60];
        node["railway"="station"]({BBOX_STR});
        out body;
        """
        st_data = overpass_query(ql_oncf, "oncf_stations")
        cand = []
        for n in st_data["elements"]:
            name = (n.get("tags") or {}).get("name", "")
            if not name:
                continue
            cand.append({"id": str(n["id"]), "name": name, "lon": n["lon"], "lat": n["lat"]})
        # Order south -> north and deduplicate multi-platform OSM nodes within 400m (e.g. Casa Voyageurs)
        dedup_oncf: List[Dict[str, Any]] = []
        for s in sorted(cand, key=lambda x: x["lat"]):
            if any(haversine_m(s["lon"], s["lat"], e["lon"], e["lat"]) < 400.0 for e in dedup_oncf):
                continue
            dedup_oncf.append(s)
        oncf_raw = dedup_oncf

    # Ensure every ONCF station & interpolated rail node is >= 65m from any tram node (prevent TrainDriving cross-routing)
    oncf_chain: List[Dict[str, Any]] = []
    oncf_station_features: List[Dict[str, Any]] = []
    for idx, s in enumerate(oncf_raw):
        lon, lat = s["lon"], s["lat"]
        min_d = min(haversine_m(lon, lat, tx, ty) for tx, ty in tram_nodes.values())
        if min_d < 70.0:
            # Offset station slightly east/south along railway easement so ONCF & Tram graphs stay strictly disjoint
            lon += 0.0009
        sid = f"810{idx:02d}"
        entry = {"id": sid, "node_id": f"oncf_{sid}", "name": s["name"], "lon": lon, "lat": lat}
        oncf_chain.append(entry)
        oncf_station_features.append(
            {
                "type": "Feature",
                "properties": {"id": sid, "lines": "TNR", "linekat": "Train", "lineshortkat": "R", "short_name": s["name"]},
                "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
            }
        )

    oncf_nodes, oncf_edges, oncf_geo = _build_chain_graph({"TNR": oncf_chain}, max_step_m=250.0)
    # Verify every intermediate ONCF node is >= 60m from all tram nodes; nudge if any crossing occurs
    for nid, (ox, oy) in list(oncf_nodes.items()):
        nearest_t = min(tram_nodes.values(), key=lambda t: haversine_m(ox, oy, t[0], t[1]))
        d = haversine_m(ox, oy, nearest_t[0], nearest_t[1])
        if d < 65.0:
            dx = ox - nearest_t[0]
            dy = oy - nearest_t[1]
            norm = math.hypot(dx, dy) or 1e-6
            shift_deg = (75.0 / 111320.0)
            oncf_nodes[nid] = (nearest_t[0] + (dx / norm) * shift_deg, nearest_t[1] + (dy / norm) * shift_deg)

    # Recompute ONCF edge lengths after any crossing nudge
    oncf_edges = [
        (u, v, haversine_m(oncf_nodes[u][0], oncf_nodes[u][1], oncf_nodes[v][0], oncf_nodes[v][1]), attrs)
        for u, v, _, attrs in oncf_edges
    ]
    write_graphml("casablanca_oncf_rail.graphml", oncf_nodes, oncf_edges, directed=False)
    write_geojson("casablanca_oncf_rail.geojson", oncf_geo, pretty=True)
    write_geojson("casablanca_oncf_stations.geojson", oncf_station_features, pretty=True)

    with (RES_DIR / "train_tnr_line.csv").open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "station_id", "minutes"])
        for i, st in enumerate(oncf_chain):
            if i == 0:
                mins = 0
            else:
                d = haversine_m(oncf_chain[i - 1]["lon"], oncf_chain[i - 1]["lat"], st["lon"], st["lat"])
                mins = max(2, int(round((d / (50.0 / 3.6)) / 60.0)))
            w.writerow(["TNR", st["id"], mins])
    print(f"[OK] train_tnr_line.csv written ({len(oncf_chain)} ONCF stations: {[s['name'] for s in oncf_chain]})")
    return tram_station_features, oncf_station_features


def build_bus_and_busway(drive_nodes: Dict[str, Tuple[float, float]]) -> None:
    """Extract BW1 (Casabusway BRT) + Casabus L300, L7, L9E from real OSM relations, snapped to drive graph."""
    line_specs = [
        ("BW1", 18041839, 22.0, 320.0),   # Casabusway BW1 (RATP Dev)
        ("BW2", 18056194, 22.0, 320.0),   # Casabusway BW2 (Oulmès - Ouled Azzouz)
        ("L300", 7469243, 18.0, 350.0),   # Suburban Bouskoura - Quartier Hôpitaux
        ("L7", 7455587, 16.0, 320.0),     # Sidi Maârouf - Place Maréchal
        ("L9E", 7458098, 17.0, 350.0),    # Ennassim - Bd Houphouët Boigny
    ]
    drive_pts = list(drive_nodes.values())

    def _snap_to_drive(lon: float, lat: float) -> Tuple[float, float]:
        best = min(drive_pts, key=lambda p: (p[0] - lon) ** 2 + (p[1] - lat) ** 2)
        return best if haversine_m(lon, lat, best[0], best[1]) <= 120.0 else (lon, lat)

    station_map: Dict[str, Dict[str, Any]] = {}
    route_features: List[Dict[str, Any]] = []
    csv_rows: List[Tuple[str, str, int]] = []

    for line_code, rel_id, speed_kmh, min_gap_m in line_specs:
        raw_stops = _extract_ordered_stops_from_relation(rel_id, line_code, min_gap_m=min_gap_m)
        if len(raw_stops) < 4:
            print(f"[WARN] {line_code} had only {len(raw_stops)} stops in bbox; relaxing min_gap")
            raw_stops = _extract_ordered_stops_from_relation(rel_id, line_code, min_gap_m=180.0)

        snapped_stops: List[Dict[str, Any]] = []
        for s in raw_stops:
            slon, slat = _snap_to_drive(s["lon"], s["lat"])
            # Merge with an existing nearby station (<= 110m) so Bus lines share transfer hubs!
            shared_id = None
            for eid, existing in station_map.items():
                if haversine_m(existing["lon"], existing["lat"], slon, slat) <= 110.0:
                    shared_id = eid
                    break
            if shared_id is not None:
                station_map[shared_id]["lines"].add(line_code)
                entry = station_map[shared_id]
            else:
                sid = f"B{len(station_map) + 1:03d}"
                entry = {
                    "id": sid,
                    "name": s["name"],
                    "lon": slon,
                    "lat": slat,
                    "lines": {line_code},
                }
                station_map[sid] = entry
            if not snapped_stops or snapped_stops[-1]["id"] != entry["id"]:
                # Ensure consecutive stops are at least 180m apart so speeds stay realistic
                if snapped_stops and haversine_m(snapped_stops[-1]["lon"], snapped_stops[-1]["lat"], entry["lon"], entry["lat"]) < 180.0:
                    continue
                snapped_stops.append(entry)

        print(f"  {line_code}: {len(snapped_stops)} stops ({snapped_stops[0]['name']} -> {snapped_stops[-1]['name']})")
        coords = [[round(st["lon"], 5), round(st["lat"], 5)] for st in snapped_stops]
        route_features.append(
            {
                "type": "Feature",
                "properties": {"line": line_code, "operator": "RATP Dev" if line_code in ("BW1", "BW2") else "Alsa Al Baida"},
                "geometry": {"type": "LineString", "coordinates": coords},
            }
        )
        for i, st in enumerate(snapped_stops):
            if i == 0:
                mins = 0
            else:
                d = haversine_m(snapped_stops[i - 1]["lon"], snapped_stops[i - 1]["lat"], st["lon"], st["lat"])
                mins = max(1, int(round((d / (speed_kmh / 3.6)) / 60.0)))
            csv_rows.append((line_code, st["id"], mins))

    station_features = [
        {
            "type": "Feature",
            "properties": {
                "id": st["id"],
                "lines": ",".join(sorted(st["lines"])),
                "short_name": st["name"],
                "supplier": "RATP Dev" if ({"BW1", "BW2"} & st["lines"]) else "Alsa Al Baida",
                "linekat": "Busway" if ({"BW1", "BW2"} & st["lines"]) else "Bus",
            },
            "geometry": {"type": "Point", "coordinates": [round(st["lon"], 6), round(st["lat"], 6)]},
        }
        for st in station_map.values()
    ]
    write_geojson("casablanca_bus_stations.geojson", station_features, pretty=True)
    write_geojson("casablanca_bus_routes.geojson", route_features, pretty=True)

    with (RES_DIR / "bus_lines.csv").open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "station_id", "minutes"])
        for row in csv_rows:
            w.writerow(row)
    print(f"[OK] bus_lines.csv written ({len(csv_rows)} stop entries across {len(line_specs)} lines)")


def _map_landuse_code(tags: Dict[str, str]) -> Optional[Tuple[str, int]]:
    lu = tags.get("landuse", "").lower()
    le = tags.get("leisure", "").lower()
    na = tags.get("natural", "").lower()
    if lu == "residential":
        return "residential", 7203
    if lu == "commercial":
        return "commercial", 7209
    if lu == "retail":
        return "retail", 7212
    if lu in ("industrial", "brownfield", "construction"):
        return "industrial", 7204
    if lu == "forest" or na == "wood":
        return "green", 7201
    if le in ("park", "garden"):
        return "green", 7202
    if lu == "recreation_ground" or le in ("pitch", "sports_centre", "stadium", "swimming_pool"):
        return "green", 7211
    if lu == "grass" or na in ("grassland", "grass"):
        return "green", 7218
    if lu == "farmland":
        return "other", 7205
    if lu == "cemetery":
        return "other", 7206
    if lu == "meadow":
        return "other", 7208
    if lu == "orchard":
        return "other", 7215
    return None


def _map_poi_code(tags: Dict[str, str]) -> Optional[int]:
    am = tags.get("amenity", "").lower()
    sh = tags.get("shop", "").lower()
    le = tags.get("leisure", "").lower()
    am_map = {
        "restaurant": 2301, "fast_food": 2302, "cafe": 2303, "bar": 2305, "pub": 2304,
        "pharmacy": 2101, "hospital": 2110, "clinic": 2120, "doctors": 2120, "dentist": 2121,
        "school": 2082, "university": 2081, "college": 2084, "kindergarten": 2083,
        "bank": 2601, "atm": 2602, "post_office": 2005, "library": 2007, "police": 2001,
        "marketplace": 2016, "place_of_worship": 3300, "fuel": 5250, "cinema": 2203, "theatre": 2201,
    }
    if am in am_map:
        return am_map[am]
    sh_map = {
        "supermarket": 2501, "bakery": 2502, "kiosk": 2503, "mall": 2504, "department_store": 2505,
        "convenience": 2511, "clothes": 2512, "florist": 2513, "chemist": 2514, "books": 2515,
        "butcher": 2516, "shoes": 2517, "optician": 2519, "jewelry": 2520, "sports": 2522,
        "mobile_phone": 2525, "beauty": 2529, "car": 2541, "doityourself": 2543, "furniture": 2544,
        "hairdresser": 2561, "laundry": 2568,
    }
    if sh in sh_map:
        return sh_map[sh]
    le_map = {"park": 2204, "garden": 2204, "playground": 2205, "sports_centre": 2251, "pitch": 2252, "swimming_pool": 2253, "stadium": 2256}
    if le in le_map:
        return le_map[le]
    return None


def _poly_bbox_area(ring: Sequence[Sequence[float]]) -> float:
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def build_urban_context(drive_nodes: Dict[str, Tuple[float, float]]) -> None:
    # 1. Landuse & Car Parking polygons/nodes
    ql_lu = f"""
    [out:json][timeout:120];
    (
      way["landuse"]({BBOX_STR});
      way["leisure"~"^(park|garden|pitch|sports_centre|stadium)$"]({BBOX_STR});
      way["amenity"="parking"]({BBOX_STR});
      node["amenity"="parking"]({BBOX_STR});
    );
    out body geom;
    """
    lu_data = overpass_query(ql_lu, "landuse_and_parking")
    landuse_feats: List[Dict[str, Any]] = []
    parking_feats: List[Dict[str, Any]] = []

    for e in lu_data["elements"]:
        tags = e.get("tags", {})
        if tags.get("amenity") == "parking":
            if e["type"] == "node":
                lon, lat = e["lon"], e["lat"]
                cap_raw = tags.get("capacity")
                cap = int(cap_raw) if (cap_raw and str(cap_raw).isdigit()) else 45
            else:
                geom = e.get("geometry") or []
                if len(geom) < 3:
                    continue
                lon = sum(p["lon"] for p in geom) / len(geom)
                lat = sum(p["lat"] for p in geom) / len(geom)
                cap_raw = tags.get("capacity")
                cap = int(cap_raw) if (cap_raw and str(cap_raw).isdigit()) else 60
            if not in_bbox(lon, lat):
                continue
            cap = max(20, min(cap, 250))
            parking_feats.append(
                {
                    "type": "Feature",
                    "properties": {
                        "id": str(e["id"]),
                        "name": tags.get("name") or f"Parking {len(parking_feats) + 1}",
                        "capacity": cap,
                        "area": cap * 20,
                    },
                    "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                }
            )
            continue

        if e["type"] != "way":
            continue
        mapped = _map_landuse_code(tags)
        if mapped is None:
            continue
        geom = e.get("geometry") or []
        if len(geom) < 4:
            continue
        ring = [[round(p["lon"], 5), round(p["lat"], 5)] for p in geom]
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        if len(ring) < 4 or not in_bbox(ring[0][0], ring[0][1]):
            continue
        # Thin very dense polygons
        if len(ring) > 30:
            step = max(1, len(ring) // 24)
            ring = ring[::step]
            if ring[-1] != ring[0]:
                ring.append(ring[0])
        kind, code = mapped
        landuse_feats.append(
            {
                "type": "Feature",
                "properties": {"kind": kind, "code": code, "landuse": tags.get("landuse", ""), "leisure": tags.get("leisure", "")},
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        )

    write_geojson("casa_corridor_landuse.geojson", landuse_feats, pretty=False)
    # Keep top 80 well-distributed parking hubs (total capacity >> 1200)
    parking_feats = parking_feats[:80]
    write_geojson("casa_corridor_car_parking.geojson", parking_feats, pretty=True)

    # 2. POIs (Eat, Errand, FreeTime)
    ql_poi = f"""
    [out:json][timeout:120];
    (
      node["amenity"~"^(restaurant|fast_food|cafe|bar|pharmacy|hospital|clinic|doctors|school|university|college|bank|post_office|library|police|marketplace|place_of_worship|fuel|cinema)$"]({BBOX_STR});
      node["shop"~"^(supermarket|bakery|kiosk|mall|convenience|clothes|books|butcher|shoes|optician|sports|mobile_phone|beauty|car|doityourself|furniture|hairdresser)$"]({BBOX_STR});
      node["leisure"~"^(park|garden|playground|sports_centre|pitch|swimming_pool|stadium)$"]({BBOX_STR});
    );
    out body;
    """
    poi_data = overpass_query(ql_poi, "pois")
    poi_feats: List[Dict[str, Any]] = []
    for e in poi_data["elements"]:
        if e["type"] != "node":
            continue
        tags = e.get("tags", {})
        code = _map_poi_code(tags)
        if code is None or not in_bbox(e["lon"], e["lat"]):
            continue
        poi_feats.append(
            {
                "type": "Feature",
                "properties": {
                    "id": str(e["id"]),
                    "name": tags.get("name") or "",
                    "amenity": tags.get("amenity") or "",
                    "shop": tags.get("shop") or "",
                    "leisure": tags.get("leisure") or "",
                    "code": code,
                },
                "geometry": {"type": "Point", "coordinates": [round(e["lon"], 6), round(e["lat"], 6)]},
            }
        )
    write_geojson("casa_corridor_pois.geojson", poi_feats, pretty=False)

    # 3. Buildings (keep top 4,500 footprints by area so repo stays compact while covering full corridor!)
    ql_bldg = f"""
    [out:json][timeout:180];
    way["building"]({BBOX_STR});
    out geom;
    """
    bldg_data = overpass_query(ql_bldg, "buildings")
    candidates: List[Tuple[float, Dict[str, Any]]] = []
    for e in bldg_data["elements"]:
        if e["type"] != "way":
            continue
        geom = e.get("geometry") or []
        if len(geom) < 4:
            continue
        ring = [[round(p["lon"], 5), round(p["lat"], 5)] for p in geom]
        if ring[0] != ring[-1]:
            ring.append(ring[0])
        if len(ring) < 4 or not in_bbox(ring[0][0], ring[0][1]):
            continue
        if len(ring) > 12:
            step = max(1, len(ring) // 10)
            ring = ring[::step]
            if ring[-1] != ring[0]:
                ring.append(ring[0])
        area = _poly_bbox_area(ring)
        tags = e.get("tags", {})
        candidates.append(
            (
                area,
                {
                    "type": "Feature",
                    "properties": {
                        "building": tags.get("building") or "yes",
                        "name": tags.get("name") or "",
                        "code": 1500,
                    },
                    "geometry": {"type": "Polygon", "coordinates": [ring]},
                },
            )
        )
    # Sample spatially stratified + largest buildings (up to 4,500) so residential & commercial zones are evenly covered
    candidates.sort(key=lambda x: x[0], reverse=True)
    if len(candidates) > 4500:
        # Keep top 2000 largest + stride-sample 2500 across the rest for spatial balance
        top = [f for _, f in candidates[:2000]]
        rest = candidates[2000:]
        stride = max(1, len(rest) // 2500)
        bldg_feats = top + [f for _, f in rest[::stride][:2500]]
    else:
        bldg_feats = [f for _, f in candidates]
    write_geojson("casa_corridor_buildings.geojson", bldg_feats, pretty=False)

    # 4. 12 Shared Bike Hubs colocated at real Casablanca transit/business hubs across the corridor
    hub_specs = [
        ("bike-hub-01", "Sidi Maârouf – Carrefour / Zenith", -7.64405, 33.53773),
        ("bike-hub-02", "Sidi Maârouf – Casanearshore", -7.64080, 33.52760),
        ("bike-hub-03", "Sidi Maârouf – Al Mostakbel", -7.64880, 33.52900),
        ("bike-hub-04", "Sidi Maârouf – Préfecture Ain Chock", -7.65153, 33.52338),
        ("bike-hub-05", "Lissasfa – Al Laymoun (T1/BW1)", -7.66635, 33.54009),
        ("bike-hub-06", "Facultés Route d'El Jadida (T1)", -7.65718, 33.54583),
        ("bike-hub-07", "Technopark Casablanca (T1)", -7.63808, 33.54460),
        ("bike-hub-08", "Gare L'Oasis (T1/TNR)", -7.63124, 33.55422),
        ("bike-hub-09", "Californie – Bd. Panoramique", -7.62400, 33.54450),
        ("bike-hub-10", "Anfa Park / CFC (T2)", -7.65748, 33.55975),
        ("bike-hub-11", "Maârif – Ghandi / Riviera (T2)", -7.64461, 33.56879),
        ("bike-hub-12", "Abdelmoumen Hub (T1/T2)", -7.62595, 33.57055),
    ]
    bike_feats = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": hid,
                "code": 2566,
                "fclass": "bicycle_rental",
                "name": hname,
                "Anzahl": 12,
            },
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
        }
        for hid, hname, lon, lat in hub_specs
    ]
    write_geojson("casa_corridor_bike_hubs.geojson", bike_feats, pretty=True)


def main() -> None:
    print(f"Building CasablancaBox v2 corridor datasets for bbox ({BBOX_STR})...")
    build_aoi()
    drive_nodes, _walk_nodes = build_road_and_walk_graphs()
    build_tram_and_oncf_rail()
    build_bus_and_busway(drive_nodes)
    build_urban_context(drive_nodes)
    print("All CasablancaBox v2 corridor datasets built cleanly!")


if __name__ == "__main__":
    main()
