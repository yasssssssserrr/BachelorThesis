import json
from pathlib import Path

from casablanca_eval.loader import discover_table, load_trips


def test_load_trips_csv_and_geojson_produce_identical_canonical_frames(tmp_path: Path) -> None:
    csv_path = tmp_path / "Citizen_trips.csv"
    csv_path.write_text(
        "creation_id,agent_type,StableId,ActiveCapability,RouteMainModality,RouteModalities,RouteLength\n"
        "a1,Citizen,1,0,Walking,Walking,240\n"
        "a2,Citizen,2,8,Bus,Walking_Bus_Walking,1850\n"
        "a3,Citizen,3,7,Train,Walking_Train_Walking,3120\n",
        encoding="utf-8",
    )

    geojson_path = tmp_path / "Citizen_trips.geojson"
    geojson_payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54, 0, 1735714800]]},
                "properties": {
                    "creation_id": "a1",
                    "agent_type": "Citizen",
                    "StableId": 1,
                    "ActiveCapability": 0,
                    "RouteMainModality": "Walking",
                    "RouteModalities": "Walking",
                    "RouteLength": 240,
                },
            },
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54, 0, 1735714810]]},
                "properties": {
                    "creation_id": "a2",
                    "agent_type": "Citizen",
                    "StableId": 2,
                    "ActiveCapability": 8,
                    "RouteMainModality": "Bus",
                    "RouteModalities": "Walking_Bus_Walking",
                    "RouteLength": 1850,
                },
            },
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54, 0, 1735714820]]},
                "properties": {
                    "creation_id": "a3",
                    "agent_type": "Citizen",
                    "StableId": 3,
                    "ActiveCapability": 7,
                    "RouteMainModality": "Train",
                    "RouteModalities": "Walking_Train_Walking",
                    "RouteLength": 3120,
                },
            },
        ],
    }
    geojson_path.write_text(json.dumps(geojson_payload), encoding="utf-8")

    df_csv = load_trips(csv_path)
    df_geo = load_trips(geojson_path)

    cols = ["creation_id", "agent_type", "stableid", "routemainmodality", "routemodalities", "routelength"]
    assert list(df_csv[cols].columns) == list(df_geo[cols].columns)
    assert df_csv[cols].to_dict(orient="records") == df_geo[cols].to_dict(orient="records")


def test_missing_or_empty_driver_file_returns_empty_dataframe(tmp_path: Path) -> None:
    assert discover_table(tmp_path, "TramDriver_trips") is None

    empty_csv = tmp_path / "TramDriver_trips.csv"
    empty_csv.write_text("StableId,Line,PassengerAmount\n", encoding="utf-8")
    df_empty_csv = load_trips(empty_csv)
    assert df_empty_csv.empty

    empty_geo = tmp_path / "BusDriver_trips.geojson"
    empty_geo.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    df_empty_geo = load_trips(empty_geo)
    assert df_empty_geo.empty


def test_load_trips_geojson_handles_nested_properties_without_dropping_features(tmp_path: Path) -> None:
    nested_geo = tmp_path / "Citizen_trips.geojson"
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54]]},
                "properties": {
                    "StableId": 1,
                    "RouteMainModality": "Walking",
                    "RouteModalities": "Walking",
                    "meta": {"source": "nested"},
                },
            },
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54]]},
                "properties": {
                    "StableId": 2,
                    "RouteMainModality": "Bus",
                    "RouteModalities": "Walking_Bus_Walking",
                },
            },
        ],
    }
    nested_geo.write_text(json.dumps(payload), encoding="utf-8")

    df = load_trips(nested_geo)
    assert len(df) == 2
    assert list(df["routemainmodality"]) == ["Walking", "Bus"]
