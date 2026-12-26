import json
from pathlib import Path

from casablanca_eval.web_export import (
    COORD_SCALE,
    encode_citizen_track,
    encode_transit_track,
    export_web_bundle,
    resolve_leg_mode,
)


def _decode_citizen(flat: list[int], scale: int = COORD_SCALE) -> list[tuple[int, float, float]]:
    pts = []
    t = lon = lat = 0
    for i in range(0, len(flat), 3):
        if i == 0:
            t, lon, lat = flat[0], flat[1], flat[2]
        else:
            t += flat[i]
            lon += flat[i + 1]
            lat += flat[i + 2]
        pts.append((t, lon / scale, lat / scale))
    return pts


def test_encode_citizen_keyframes_collapses_stationary_and_preserves_endpoints_and_single_point() -> None:
    origin = 1735714800
    # Single-point track must encode cleanly as 3 ints without crashing or NaN
    single = encode_citizen_track([[-7.651234, 33.541234, 0, origin + 100]], origin, step_sec=15)
    assert single == [100, -765123, 3354123]

    # Stationary run from t=0..50, then moves every 1s from t=51..90
    coords = [[-7.65000, 33.54000, 0, origin + t] for t in range(0, 51)]
    for t in range(51, 91):
        coords.append([-7.65000 + (t - 50) * 0.0001, 33.54000, 0, origin + t])

    flat = encode_citizen_track(coords, origin, step_sec=15)
    decoded = _decode_citizen(flat)
    # Exact start & end preserved
    assert decoded[0][0] == 0
    assert decoded[-1][0] == 90
    assert abs(decoded[-1][1] - (-7.64600)) < 2e-5
    # Stationary interior (1..49) collapsed -> far fewer points than raw 91
    assert len(decoded) < 12
    # Exit of stationary plateau (t=50) preserved before motion starts
    assert any(t == 50 for t, _, _ in decoded)


def test_encode_transit_keyframes_preserves_every_passenger_count_change() -> None:
    origin = 1735714800
    # Two features for the same vehicle StableId=7: pax=0 for t=0..25, pax=3 for t=26..50
    features = [
        (
            0,
            [[-7.67000 + t * 0.0002, 33.53500, 0, origin + t] for t in range(0, 26)],
        ),
        (
            3,
            [[-7.67000 + t * 0.0002, 33.53500, 0, origin + t] for t in range(26, 51)],
        ),
    ]
    flat = encode_transit_track(features, origin, step_sec=10)
    assert len(flat) % 4 == 0
    # Reconstruct (t, pax) pairs
    t = 0
    pairs = []
    for i in range(0, len(flat), 4):
        t = flat[i] if i == 0 else t + flat[i]
        pairs.append((t, flat[i + 3]))
    assert pairs[0] == (0, 0)
    assert pairs[-1] == (50, 3)
    assert any(t_val == 26 and pax == 3 for t_val, pax in pairs)


def test_active_capability_maps_to_per_leg_mode_code() -> None:
    assert resolve_leg_mode(0, "Bus") == "W"
    assert resolve_leg_mode(2, "Walking") == "C"
    assert resolve_leg_mode(7, "Train") == "T"
    assert resolve_leg_mode(8, "Bus") == "B"
    assert resolve_leg_mode(None, "CyclingRentalBike") == "C"
    assert resolve_leg_mode("unknown", "Train") == "T"


def test_export_web_end_to_end_handles_zero_tram_disruption_and_strict_json(tmp_path: Path) -> None:
    res_dir = tmp_path / "resources"
    res_dir.mkdir()
    raw_dir = tmp_path / "raw_results"
    eval_dir = tmp_path / "eval_results"
    out_dir = tmp_path / "web_data"

    # Minimal static GeoJSON fixtures
    (res_dir / "casa_sidi_maarouf_aoi.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[[-7.68, 33.52], [-7.63, 33.52], [-7.63, 33.55], [-7.68, 33.55], [-7.68, 33.52]]],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_T1_stations.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": 92900, "lines": "T1", "short_name": "Lissasfa"},
                        "geometry": {"type": "MultiPoint", "coordinates": [[-7.6701, 33.5351]]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "stations.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "101", "name": "Stop A"},
                        "geometry": {"type": "Point", "coordinates": [-7.65, 33.54]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "bicycle_rental_sidi_maarouf.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"osm_id": "bike-hub-1", "name": "Hub 1", "Anzahl": 10},
                        "geometry": {"type": "Point", "coordinates": [-7.645, 33.538]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_T1_graph.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {"type": "LineString", "coordinates": [[-7.6701, 33.5351], [-7.6572, 33.5458]]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "routes.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"ref": "L300"},
                        "geometry": {"type": "LineString", "coordinates": [[-7.66, 33.53], [-7.64, 33.54]]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casa_sidi_maarouf_drive_graph.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {"type": "LineString", "coordinates": [[-7.66, 33.53], [-7.65, 33.54]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {"type": "LineString", "coordinates": [[-7.65, 33.54], [-7.66, 33.53]]},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casa_landuse.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
    (res_dir / "casa_buildings.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")

    # Two scenarios: baseline + tram_disruption (0-byte TramDriver_trips.geojson)
    origin = 1735714800
    for scen, include_tram in [("baseline", True), ("tram_disruption", False)]:
        s_raw = raw_dir / scen
        s_raw.mkdir(parents=True)
        (s_raw / "Citizen_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [[-7.66, 33.53, 0, origin + 60], [-7.65, 33.54, 0, origin + 180]],
                            },
                            "properties": {
                                "StableId": 0,
                                "ActiveCapability": 8,
                                "RouteMainModality": "Bus",
                                "RouteModalities": "Walking_Bus_Walking",
                                "RouteLength": 1400,
                            },
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        (s_raw / "BusDriver_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [[-7.66, 33.53, 0, origin + 30], [-7.64, 33.54, 0, origin + 300]],
                            },
                            "properties": {"StableId": 1, "Line": "L300", "PassengerAmount": 4},
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        if include_tram:
            (s_raw / "TramDriver_trips.geojson").write_text(
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "geometry": {
                                    "type": "LineString",
                                    "coordinates": [[-7.67, 33.535, 0, origin + 60], [-7.657, 33.545, 0, origin + 360]],
                                },
                                "properties": {"StableId": 2, "Line": "T1", "PassengerAmount": 2},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
        else:
            (s_raw / "TramDriver_trips.geojson").write_text("", encoding="utf-8")

        s_eval = eval_dir / scen
        s_eval.mkdir(parents=True)
        (s_eval / "summary.json").write_text(
            json.dumps(
                {
                    "scenario": scen,
                    "total_trips": 1,
                    "mode_counts": {"Walking": 0, "Bus": 1, "CyclingRentalBike": 0, "Train": 0},
                    "mode_share_pct": {"Walking": 0.0, "Bus": 100.0, "CyclingRentalBike": 0.0, "Train": 0.0},
                    "multimodal_trips": 1,
                    "multimodal_share_pct": 100.0,
                    "top_sequences": {"Walking > Bus > Walking": 1},
                    "transit_occupancy": [
                        {"mode": "Bus", "line": "L300", "vehicles_dispatched": 1, "peak_passengers": 4, "peak_utilization_pct": 3.81},
                        {
                            "mode": "Tram (T1)",
                            "line": "T1",
                            "vehicles_dispatched": 1 if include_tram else 0,
                            "peak_passengers": 2 if include_tram else 0,
                            "peak_utilization_pct": 0.78 if include_tram else None,
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )

    (eval_dir / "scenario_comparison.csv").write_text(
        "scenario,replications,total_trips,walking_pct,bus_pct,shared_bike_pct,tram_pct,multimodal_pct,"
        "mean_route_length_m,bus_vehicles_dispatched,bus_peak_passengers,bus_peak_utilization_pct,"
        "tram_vehicles_dispatched,tram_peak_passengers,tram_peak_utilization_pct\n"
        "baseline,1,1,0.0,100.0,0.0,0.0,100.0,1400.0,1,4,3.81,1,2,0.78\n"
        "tram_disruption,1,1,0.0,100.0,0.0,0.0,100.0,1400.0,1,4,3.81,0,0,\n",
        encoding="utf-8",
    )

    export_web_bundle(res_dir, raw_dir, eval_dir, out_dir)

    def _reject_nan(token: str) -> None:
        raise ValueError(f"Invalid JSON token: {token}")

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    static_layers = json.loads((out_dir / "static_layers.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    assert len(static_layers["roads"]) == 1  # bidirectional duplicate deduplicated!
    assert static_layers["bikeStations"][0]["capacity"] == 10
    assert (out_dir / "scenario_comparison.csv").is_file()
    assert len(manifest["scenarios"]) == 2

    disruption_bundle = json.loads(
        (out_dir / "scenarios" / "tram_disruption.json").read_text(encoding="utf-8"), parse_constant=_reject_nan
    )
    assert len(disruption_bundle["citizens"]) == 1
    assert disruption_bundle["citizens"][0]["m"] == "B"
    assert all(tr["m"] != "T" for tr in disruption_bundle["transit"])
