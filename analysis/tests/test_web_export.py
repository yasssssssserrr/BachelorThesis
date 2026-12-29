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
    single = encode_citizen_track([[-7.651234, 33.541234, 0, origin + 100]], origin, step_sec=15)
    assert single == [100, -765123, 3354123]

    coords = [[-7.65000, 33.54000, 0, origin + t] for t in range(0, 51)]
    for t in range(51, 91):
        coords.append([-7.65000 + (t - 50) * 0.0001, 33.54000, 0, origin + t])

    flat = encode_citizen_track(coords, origin, step_sec=15)
    decoded = _decode_citizen(flat)
    assert decoded[0][0] == 0
    assert decoded[-1][0] == 90
    assert abs(decoded[-1][1] - (-7.64600)) < 2e-5
    assert len(decoded) < 12
    assert any(t == 50 for t, _, _ in decoded)


def test_encode_transit_keyframes_preserves_every_passenger_count_change() -> None:
    origin = 1735714800
    features = [
        (0, [[-7.67000 + t * 0.0002, 33.53500, 0, origin + t] for t in range(0, 26)]),
        (3, [[-7.67000 + t * 0.0002, 33.53500, 0, origin + t] for t in range(26, 51)]),
    ]
    flat = encode_transit_track(features, origin, step_sec=10)
    assert len(flat) % 4 == 0
    t = 0
    pairs = []
    for i in range(0, len(flat), 4):
        t = flat[i] if i == 0 else t + flat[i]
        pairs.append((t, flat[i + 3]))
    assert pairs[0] == (0, 0)
    assert pairs[-1] == (50, 3)
    assert any(t_val == 26 and pax == 3 for t_val, pax in pairs)


def test_active_capability_and_rail_kind_map_to_eight_mode_codes() -> None:
    assert resolve_leg_mode(0, "Bus") == "W"
    assert resolve_leg_mode(2, "Walking") == "C"
    assert resolve_leg_mode(3, "CarDriving") == "D"
    assert resolve_leg_mode(4, "CarRentalDriving") == "P"
    assert resolve_leg_mode(7, "Train", "Tram") == "T"
    assert resolve_leg_mode(7, "Train", "Train") == "R"
    # v1 backward compatibility: no ActiveRailKind defaults Train -> T (Tram)
    assert resolve_leg_mode(7, "Train", None) == "T"
    assert resolve_leg_mode(8, "Bus") == "B"
    assert resolve_leg_mode(8, "Bus", "", "GrandTaxi") == "G"
    assert resolve_leg_mode(None, "CyclingRentalBike") == "C"
    assert resolve_leg_mode(None, "CarDriving") == "D"
    assert resolve_leg_mode(None, "CarRentalDriving") == "P"
    assert resolve_leg_mode("unknown", "Train", "Train") == "R"


def test_export_web_v2_corridor_layers_six_modes_and_multiseed_seed1(tmp_path: Path) -> None:
    res_dir = tmp_path / "resources"
    res_dir.mkdir()
    raw_dir = tmp_path / "raw_results"
    eval_dir = tmp_path / "eval_results"
    out_dir = tmp_path / "web_data"

    # Corridor v2 static GeoJSON fixtures
    (res_dir / "casa_corridor_aoi.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[[-7.685, 33.495], [-7.600, 33.495], [-7.600, 33.582], [-7.685, 33.582], [-7.685, 33.495]]],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_tram_stations.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": 92999, "lines": "T1,T2", "short_name": "Abdelmoumen"},
                        "geometry": {"type": "Point", "coordinates": [-7.6261, 33.5754]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_tram_network.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"line": "T1"},
                        "geometry": {"type": "LineString", "coordinates": [[-7.6701, 33.5351], [-7.6261, 33.5754]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"line": "T2"},
                        "geometry": {"type": "LineString", "coordinates": [[-7.6650, 33.5620], [-7.6261, 33.5754]]},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_oncf_rail.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"line": "TNR"},
                        "geometry": {"type": "LineString", "coordinates": [[-7.651, 33.524], [-7.611, 33.577]]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_oncf_stations.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": 93100, "lines": "TNR", "short_name": "Gare Ennassim"},
                        "geometry": {"type": "Point", "coordinates": [-7.651, 33.524]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_bus_stations.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "101", "name": "Stop A", "lines": "BW1,L300"},
                        "geometry": {"type": "Point", "coordinates": [-7.65, 33.54]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casablanca_bus_routes.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"line": "BW1"},
                        "geometry": {"type": "LineString", "coordinates": [[-7.66, 33.53], [-7.64, 33.55]]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casa_corridor_bike_hubs.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "bike-1", "name": "Technopark Bike Hub", "Anzahl": 12},
                        "geometry": {"type": "Point", "coordinates": [-7.645, 33.538]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casa_corridor_car_parking.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "park-1", "name": "Parking A", "capacity": 50},
                        "geometry": {"type": "Point", "coordinates": [-7.640, 33.542]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (res_dir / "casa_corridor_drive_graph.geojson").write_text(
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
    (res_dir / "casa_corridor_landuse.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
    (res_dir / "casa_corridor_buildings.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")

    # Baseline stored under seed_1 (multi-seed layout) + tram_disruption directly
    origin = 1735714800
    for scen, sub_rel, include_tram in [("baseline", "seed_1", True), ("tram_disruption", "", False)]:
        s_raw = raw_dir / scen / sub_rel if sub_rel else raw_dir / scen
        s_raw.mkdir(parents=True)
        (s_raw / "Citizen_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[-7.66, 33.53, 0, origin + 60], [-7.65, 33.54, 0, origin + 180]]},
                            "properties": {
                                "StableId": 0,
                                "ActiveCapability": 3,
                                "ActiveRailKind": "",
                                "RouteMainModality": "CarDriving",
                                "RouteModalities": "Walking_CarDriving_Walking",
                                "RouteLength": 2400,
                            },
                        },
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[-7.651, 33.524, 0, origin + 90], [-7.611, 33.577, 0, origin + 360]]},
                            "properties": {
                                "StableId": 1,
                                "ActiveCapability": 7,
                                "ActiveRailKind": "Train",
                                "RouteMainModality": "Train",
                                "RouteModalities": "Walking_Train_Walking",
                                "RouteLength": 5400,
                            },
                        },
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
                            "geometry": {"type": "LineString", "coordinates": [[-7.66, 33.53, 0, origin + 30], [-7.64, 33.55, 0, origin + 300]]},
                            "properties": {"StableId": 1, "Line": "BW1", "PassengerAmount": 12},
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        (s_raw / "TrainDriver_trips.geojson").write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "LineString", "coordinates": [[-7.651, 33.524, 0, origin + 40], [-7.611, 33.577, 0, origin + 400]]},
                            "properties": {"StableId": 5, "Line": "TNR", "PassengerAmount": 8},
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
                                "geometry": {"type": "LineString", "coordinates": [[-7.67, 33.535, 0, origin + 60], [-7.626, 33.575, 0, origin + 360]]},
                                "properties": {"StableId": 2, "Line": "T1", "PassengerAmount": 4},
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
            json.dumps({"scenario": scen, "total_trips": 2, "mode_counts": {}, "mode_share_pct": {}, "transit_occupancy": []}),
            encoding="utf-8",
        )

    (eval_dir / "scenario_comparison.csv").write_text(
        "scenario,replications,total_trips,walking_pct,car_pct,bus_pct,shared_bike_pct,tram_pct,train_pct,multimodal_pct\n"
        "baseline,3,2,0.0,50.0,0.0,0.0,0.0,50.0,100.0\n"
        "tram_disruption,1,2,0.0,50.0,0.0,0.0,0.0,50.0,100.0\n",
        encoding="utf-8",
    )

    export_web_bundle(res_dir, raw_dir, eval_dir, out_dir)

    def _reject_nan(token: str) -> None:
        raise ValueError(f"Invalid JSON token: {token}")

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    static_layers = json.loads((out_dir / "static_layers.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    assert manifest["version"] == "5.0.0"
    assert manifest["modes"] == ["W", "D", "P", "G", "B", "C", "T", "R"]
    assert "TNR" in manifest["lines"]
    assert len(static_layers["roads"]) == 1
    assert len(static_layers["tramNetwork"]) == 2
    assert len(static_layers["oncfRail"]) == 1
    assert len(static_layers["oncfStations"]) == 1
    assert len(static_layers["carParking"]) == 1
    assert static_layers["tramStations"][0]["interchange"] is True
    assert static_layers["bikeStations"][0]["capacity"] == 12

    baseline_bundle = json.loads((out_dir / "scenarios" / "baseline.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    citizen_modes = {c["m"] for c in baseline_bundle["citizens"]}
    assert citizen_modes == {"D", "R"}
    transit_modes = {(t["m"], t["line"], t["cap"]) for t in baseline_bundle["transit"]}
    assert ("B", "BW1", 140) in transit_modes
    assert ("T", "T1", 256) in transit_modes
    assert ("R", "TNR", 600) in transit_modes

    disruption_bundle = json.loads((out_dir / "scenarios" / "tram_disruption.json").read_text(encoding="utf-8"), parse_constant=_reject_nan)
    assert all(tr["m"] != "T" for tr in disruption_bundle["transit"])
    assert any(tr["m"] == "R" for tr in disruption_bundle["transit"])
