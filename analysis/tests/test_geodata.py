"""Geospatial integrity tests for CasablancaBox v2 South-Central Casablanca corridor datasets."""

from __future__ import annotations

import csv
import json
import math
import xml.etree.ElementTree as ET
from collections import defaultdict, deque
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
RESOURCES_DIR = REPO_ROOT / "CasablancaBox" / "resources"

# Corridor bounds (v3 full 2025/2026 Casa Transports network + 0.007 deg tolerance)
MIN_LON, MAX_LON = -7.692, -7.573
MIN_LAT, MAX_LAT = 33.488, 33.602

VALID_POI_CODES = {
    2000, 2001, 2002, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2016,
    2030, 2031, 2032, 2033, 2034, 2081, 2082, 2083, 2084, 2099,
    2100, 2101, 2110, 2120, 2121, 2129,
    2200, 2201, 2202, 2203, 2204, 2205, 2206, 2251, 2252, 2253, 2254, 2255, 2256, 2257,
    2300, 2301, 2302, 2303, 2304, 2305, 2306, 2307,
    2400, 2401, 2402, 2403, 2404, 2405, 2406, 2421, 2422, 2423, 2424,
    2500, 2501, 2502, 2503, 2504, 2505, 2511, 2512, 2513, 2514, 2515, 2516, 2517, 2518, 2519,
    2520, 2521, 2522, 2523, 2524, 2525, 2526, 2527, 2528, 2529, 2530, 2541, 2542, 2543, 2544,
    2546, 2547, 2561, 2562, 2563, 2564, 2565, 2566, 2567, 2568, 2590, 2591, 2592,
    2600, 2601, 2602,
    2700, 2701, 2704, 2705, 2706, 2721, 2722, 2723, 2724, 2725, 2731, 2732, 2733, 2734, 2735,
    2736, 2737, 2741, 2742, 2743, 2744,
    2900, 2901, 2902, 2903, 2904, 2905, 2906, 2907, 2921, 2922, 2923, 2950, 2951, 2952, 2953,
    2954, 2955, 2961, 2962, 2963, 2964,
    3000, 3100, 3200, 3300, 3301, 3302,
    5201, 5202, 5203, 5204, 5205, 5206, 5207, 5208, 5209, 5250, 5251, 5260, 5261, 5262, 5263, 5270,
    5601, 5602, 5603, 5621, 5622, 5641, 5650, 5651, 5652, 5655, 5656, 5660, 5661, 5670, 5671,
}

VALID_LANDUSE_CODES = {
    7201, 7202, 7203, 7204, 7205, 7206, 7207, 7208, 7209, 7210,
    7211, 7212, 7213, 7214, 7215, 7216, 7217, 7218, 7219, 7220,
    8200, 8201, 8202, 8203, 8211, 8221,
    2081, 2082, 2084,
}

ACTIVE_GEOJSONS = [
    "casa_corridor_aoi.geojson",
    "casa_corridor_buildings.geojson",
    "casa_corridor_landuse.geojson",
    "casa_corridor_pois.geojson",
    "casa_corridor_car_parking.geojson",
    "casa_corridor_bike_hubs.geojson",
    "casa_corridor_petit_taxi_stands.geojson",
    "casablanca_tram_stations.geojson",
    "casablanca_tram_network.geojson",
    "casablanca_oncf_stations.geojson",
    "casablanca_oncf_rail.geojson",
    "casablanca_bus_stations.geojson",
    "casablanca_bus_routes.geojson",
]

GRAPHML_FILES = [
    "casa_corridor_walk.graphml",
    "casa_corridor_drive.graphml",
    "casablanca_tram_network.graphml",
    "casablanca_oncf_rail.graphml",
]


def _haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _load_geojson_strict(name: str) -> dict:
    path = RESOURCES_DIR / name
    assert path.is_file(), f"Missing v2 corridor GeoJSON: {name}"
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"{name} must not have a UTF-8 BOM"
    return json.loads(raw.decode("utf-8"))


def _parse_graphml(name: str) -> tuple[dict[str, tuple[float, float]], list[tuple[str, str, float]]]:
    path = RESOURCES_DIR / name
    assert path.is_file(), f"Missing v2 corridor GraphML: {name}"
    tree = ET.parse(path)
    root = tree.getroot()
    ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
    kmap = {k.attrib["id"]: k.attrib.get("attr.name") for k in root.findall("g:key", ns)}
    nodes: dict[str, tuple[float, float]] = {}
    for n in root.findall(".//g:node", ns):
        d = {kmap.get(el.attrib["key"], el.attrib["key"]): el.text for el in n.findall("g:data", ns)}
        nodes[n.attrib["id"]] = (float(d["x"]), float(d["y"]))
    edges: list[tuple[str, str, float]] = []
    for e in root.findall(".//g:edge", ns):
        d = {kmap.get(el.attrib["key"], el.attrib["key"]): el.text for el in e.findall("g:data", ns)}
        edges.append((e.attrib["source"], e.attrib["target"], float(d.get("length", 0))))
    return nodes, edges


def _connected_components(nodes: dict, edges: list) -> int:
    adj: dict[str, list[str]] = defaultdict(list)
    for u, v, _ in edges:
        adj[u].append(v)
        adj[v].append(u)
    seen: set[str] = set()
    comps = 0
    for nid in nodes:
        if nid in seen:
            continue
        comps += 1
        q = deque([nid])
        seen.add(nid)
        while q:
            cur = q.popleft()
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
    return comps


@pytest.mark.parametrize("filename", ACTIVE_GEOJSONS)
def test_active_geojsons_have_no_utf8_bom_and_valid_json(filename: str) -> None:
    payload = _load_geojson_strict(filename)
    assert payload.get("type") == "FeatureCollection"
    assert len(payload.get("features", [])) > 0


@pytest.mark.parametrize("graph_name", GRAPHML_FILES)
def test_corridor_graphs_are_single_connected_component_with_positive_lengths(graph_name: str) -> None:
    nodes, edges = _parse_graphml(graph_name)
    assert len(nodes) >= 10
    assert len(edges) >= 9
    assert all(length > 0 for _, _, length in edges), f"Non-positive edge length in {graph_name}"
    assert _connected_components(nodes, edges) == 1, f"{graph_name} is disconnected!"


def test_tram_and_oncf_rail_graphs_are_strictly_disjoint() -> None:
    tram_nodes, _ = _parse_graphml("casablanca_tram_network.graphml")
    oncf_nodes, _ = _parse_graphml("casablanca_oncf_rail.graphml")
    min_dist = min(
        _haversine_m(tx, ty, ox, oy)
        for tx, ty in tram_nodes.values()
        for ox, oy in oncf_nodes.values()
    )
    assert min_dist >= 50.0, (
        f"Tram and ONCF rail graphs come within {min_dist:.1f}m (< 50m) — risk of TrainDriving cross-routing!"
    )


def test_buildings_landuse_and_pois_have_valid_osm_codes() -> None:
    buildings = _load_geojson_strict("casa_corridor_buildings.geojson")["features"]
    assert len(buildings) >= 2000
    assert all(f["properties"].get("code") == 1500 for f in buildings)

    landuse = _load_geojson_strict("casa_corridor_landuse.geojson")["features"]
    lu_codes = [f["properties"].get("code") for f in landuse]
    assert all(isinstance(c, int) and c in VALID_LANDUSE_CODES for c in lu_codes)
    assert 7203 in lu_codes and 7209 in lu_codes and 7202 in lu_codes

    pois = _load_geojson_strict("casa_corridor_pois.geojson")["features"]
    assert len(pois) >= 200
    poi_codes = [f["properties"].get("code") for f in pois]
    invalid = [c for c in poi_codes if not isinstance(c, int) or c not in VALID_POI_CODES]
    assert not invalid, f"Invalid POI codes: {set(invalid)}"
    # Ensure Eat (2301/2302/2303), Errand (2501/2601/2101), FreeTime (2204/2252) are well represented
    assert any(c in {2301, 2302, 2303} for c in poi_codes)
    assert any(c in {2501, 2601, 2101, 2005} for c in poi_codes)
    assert any(c in {2204, 2252} for c in poi_codes)


def test_car_parking_and_bike_hubs_meet_capacity_and_uniqueness() -> None:
    parking = _load_geojson_strict("casa_corridor_car_parking.geojson")["features"]
    assert len(parking) >= 15
    total_spaces = sum(int(f["properties"].get("area", 0)) for f in parking)
    assert total_spaces >= 1200, f"Insufficient car parking capacity for 1000-citizen 25% car fleet: {total_spaces}"

    bikes = _load_geojson_strict("casa_corridor_bike_hubs.geojson")["features"]
    assert len(bikes) == 12
    ids = [str(f["properties"].get("osm_id")) for f in bikes]
    assert len(set(ids)) == 12
    for f in bikes:
        assert f["properties"].get("Anzahl") == 12
        name = str(f["properties"].get("name") or "")
        assert name and name == name.strip()


def test_multi_line_tram_oncf_and_bus_stations_and_calibrated_speeds() -> None:
    # 1. Tramway T1 + T2 with shared Abdelmoumen interchange
    tram_st = _load_geojson_strict("casablanca_tram_stations.geojson")["features"]
    tram_by_id = {str(f["properties"]["id"]): f for f in tram_st}
    interchange = [
        f for f in tram_st
        if "T1" in str(f["properties"].get("lines", "")) and "T2" in str(f["properties"].get("lines", ""))
    ]
    assert len(interchange) >= 1, "Expected shared T1,T2 interchange station (Abdelmoumen)"
    for f in tram_st:
        assert f["properties"].get("linekat") == "Tramway"
        lon, lat = f["geometry"]["coordinates"] if f["geometry"]["type"] == "Point" else f["geometry"]["coordinates"][0]
        assert MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT

    with (RESOURCES_DIR / "tram_lines.csv").open("r", encoding="utf-8") as fh:
        tram_rows = list(csv.DictReader(fh))
    tram_lines_seen = {r["line"] for r in tram_rows}
    assert {"T1", "T2", "T3", "T4"}.issubset(tram_lines_seen)
    for r in tram_rows:
        assert r["station_id"] in tram_by_id

    # 2. ONCF TNR train stations
    oncf_st = _load_geojson_strict("casablanca_oncf_stations.geojson")["features"]
    assert len(oncf_st) >= 3
    oncf_by_id = {str(f["properties"]["id"]): f for f in oncf_st}
    with (RESOURCES_DIR / "train_tnr_line.csv").open("r", encoding="utf-8") as fh:
        oncf_rows = list(csv.DictReader(fh))
    assert len(oncf_rows) >= 3
    for r in oncf_rows:
        assert r["station_id"] in oncf_by_id

    # 3. Bus, Busway & White Grand Taxi (GT1-GT5) lines with realistic speeds (no 2.4 km/h bugs)
    bus_st = _load_geojson_strict("casablanca_bus_stations.geojson")["features"]
    bus_by_id = {str(f["properties"]["id"]): f for f in bus_st}
    with (RESOURCES_DIR / "bus_lines.csv").open("r", encoding="utf-8") as fh:
        bus_rows = list(csv.DictReader(fh))
    bus_lines_seen = {r["line"] for r in bus_rows}
    assert {"BW1", "BW2", "L300", "GT1", "GT2", "GT3", "GT4", "GT5"}.issubset(bus_lines_seen)

    # Verify Red Petit Taxi stands (20 stands, 160 roaming cabs) & GT1-GT5 baseline schedule coverage
    pt_stands = _load_geojson_strict("casa_corridor_petit_taxi_stands.geojson")["features"]
    assert len(pt_stands) == 20
    assert sum(int(f["properties"].get("count", 0)) for f in pt_stands) == 160
    for f in pt_stands:
        lon, lat = f["geometry"]["coordinates"][:2]
        assert MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT

    with (RESOURCES_DIR / "bus_schedule_baseline.csv").open("r", encoding="utf-8") as fh:
        sched_lines = {r["line"] for r in csv.DictReader(fh)}
    assert {"GT1", "GT2", "GT3", "GT4", "GT5", "BW1", "BW2", "L300"}.issubset(sched_lines)

    prev_by_line: dict[str, tuple[float, float]] = {}
    for r in bus_rows:
        sid = r["station_id"]
        assert sid in bus_by_id, f"Bus stop {sid} missing from casablanca_bus_stations.geojson"
        lon, lat = bus_by_id[sid]["geometry"]["coordinates"][:2]
        line = r["line"]
        mins = int(r["minutes"])
        if line in prev_by_line:
            assert mins >= 1
            d = _haversine_m(prev_by_line[line][0], prev_by_line[line][1], lon, lat)
            implied_kmh = (d / (mins * 60.0)) * 3.6
            assert 4.0 <= implied_kmh <= 60.0, (
                f"Unrealistic bus speed on {line} -> {sid}: {d:.0f}m in {mins}m ({implied_kmh:.1f} km/h)"
            )
        prev_by_line[line] = (lon, lat)
