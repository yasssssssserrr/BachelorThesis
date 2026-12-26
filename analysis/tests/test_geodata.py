"""Geospatial integrity tests for CasablancaBox GeoJSON and transit schedule datasets."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
RESOURCES_DIR = REPO_ROOT / "CasablancaBox" / "resources"

# Subset of SOHModel.Domain.Common.OsmFeatureCodes (validated against C# source)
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
    2081, 2082, 2084,  # Campus polygons kept for context
}

ACTIVE_GEOJSONS = [
    "casa_buildings.geojson",
    "casa_landuse.geojson",
    "casa_sidi_maarouf_pois_clean.geojson",
    "bicycle_rental_sidi_maarouf.geojson",
    "casablanca_T1_stations.geojson",
    "casablanca_T1_graph.geojson",
    "stations.geojson",
    "routes.geojson",
    "casa_sidi_maarouf_aoi.geojson",
]


def _load_geojson_strict(name: str) -> dict:
    path = RESOURCES_DIR / name
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"{name} must not have a UTF-8 BOM"
    return json.loads(raw.decode("utf-8"))


@pytest.mark.parametrize("filename", ACTIVE_GEOJSONS)
def test_active_geojsons_have_no_utf8_bom_and_valid_json(filename: str) -> None:
    payload = _load_geojson_strict(filename)
    assert payload.get("type") == "FeatureCollection"
    assert len(payload.get("features", [])) > 0


def test_buildings_have_osm_building_code_1500() -> None:
    features = _load_geojson_strict("casa_buildings.geojson")["features"]
    assert len(features) > 1000
    missing = [i for i, f in enumerate(features) if f["properties"].get("code") != 1500]
    assert not missing, f"{len(missing)} buildings missing OsmFeatureCodes.Buildings (1500)"


def test_landuse_has_valid_osm_feature_codes() -> None:
    features = _load_geojson_strict("casa_landuse.geojson")["features"]
    codes = [f["properties"].get("code") for f in features]
    invalid = [c for c in codes if not isinstance(c, int) or c not in VALID_LANDUSE_CODES]
    assert not invalid, f"Found {len(invalid)} invalid/missing landuse codes (sample: {invalid[:10]})"
    # MediatorLayer queries Residential (7203), Commercial (7209), ParkLandUse (7202)
    assert 7203 in codes, "Residential (7203) missing from casa_landuse.geojson"
    assert 7209 in codes, "Commercial (7209) missing from casa_landuse.geojson"
    assert 7202 in codes, "ParkLandUse (7202) missing from casa_landuse.geojson"


def test_pois_have_valid_in_layer_osm_codes() -> None:
    features = _load_geojson_strict("casa_sidi_maarouf_pois_clean.geojson")["features"]
    codes = [f["properties"].get("code") for f in features]
    invalid = [c for c in codes if not isinstance(c, int) or c not in VALID_POI_CODES]
    assert not invalid, f"Found {len(invalid)} invalid/out-of-layer POI codes: {set(invalid)}"
    # Verify previously broken post offices (2005) and sports shops (2522) are fixed
    assert 2005 in codes, "Postoffice (2005) missing from POIs"
    assert 2522 in codes, "SportsShop (2522) missing from POIs"
    assert 2303 in codes, "Cafe (2303) missing from POIs"


def test_bicycle_rental_hubs_have_unique_ids_clean_names_and_anzahl() -> None:
    features = _load_geojson_strict("bicycle_rental_sidi_maarouf.geojson")["features"]
    assert len(features) == 6
    ids = [str(f["properties"].get("osm_id")) for f in features]
    assert len(set(ids)) == len(ids), f"Duplicate bike hub osm_id values: {ids}"

    forbidden_substrings = ("Fischmarkt", "Bahnhof", "Straße", "Restaurant London")
    names = []
    for f in features:
        props = f["properties"]
        name = str(props.get("name") or "")
        assert name and name == name.strip(), f"Untrimmed or empty bike hub name: {name!r}"
        for bad in forbidden_substrings:
            assert bad not in name, f"Hamburg placeholder name still present: {name!r}"
        names.append(name)
        assert props.get("Anzahl") == 10, f"Expected Anzahl=10 (StandardAmount), got {props.get('Anzahl')!r}"
    assert len(set(names)) == len(names), f"Duplicate bike hub names: {names}"


def test_tram_and_bus_stations_match_schedules_and_metadata() -> None:
    tram_feats = _load_geojson_strict("casablanca_T1_stations.geojson")["features"]
    tram_graph_feats = _load_geojson_strict("casablanca_T1_graph.geojson")["features"]
    for f in tram_feats:
        assert f["properties"].get("linekat") == "Tramway", f"Unexpected Tram linekat: {f['properties']}"
    for f in tram_graph_feats:
        if f["geometry"]["type"] != "LineString":
            assert f["properties"].get("linekat") == "Tramway", f"Unexpected T1 graph linekat: {f['properties']}"

    with (RESOURCES_DIR / "tram_t1_line.csv").open("r", encoding="utf-8-sig") as fh:
        tram_csv_ids = {row["station_id"].strip() for row in csv.DictReader(fh)}
    tram_geo_ids = {str(f["properties"]["id"]) for f in tram_feats}
    assert tram_csv_ids == tram_geo_ids

    bus_feats = _load_geojson_strict("stations.geojson")["features"]
    with (RESOURCES_DIR / "bus_L300_line.csv").open("r", encoding="utf-8-sig") as fh:
        bus_csv_ids = {row["station_id"].strip() for row in csv.DictReader(fh)}
    bus_geo_ids = {str(f["properties"]["id"]) for f in bus_feats}
    assert bus_csv_ids == bus_geo_ids
    for f in bus_feats:
        assert f["properties"].get("lines") == "L300"
