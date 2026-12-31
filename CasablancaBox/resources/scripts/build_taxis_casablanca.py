"""Generate snapped Casablanca Red Petit Taxi stands and White Grand Taxi (GT1-GT5) corridor layers.

Reads `casa_corridor_drive.graphml` so every stand and Grand Taxi stop snaps cleanly onto
a verified drivable road node inside the Casablanca corridor bbox [-7.685, -7.580] x [33.495, 33.595].
"""

from __future__ import annotations

import csv
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

RES_DIR = Path(__file__).resolve().parents[1]

# 20 real South-Central & Downtown Casablanca Petit Taxi (Red) hubs -> 160 roaming Dacia Logan taxis
PETIT_TAXI_STANDS: List[Tuple[str, float, float, int]] = [
    ("Sidi Maârouf Zenith Stand", -7.6485, 33.5260, 10),
    ("Technopark Casablanca Stand", -7.6562, 33.5425, 8),
    ("Lissasfa Terminus Stand", -7.6745, 33.5228, 8),
    ("Hay Nassim Stand", -7.6720, 33.5355, 6),
    ("Casa Nearshore Stand", -7.6383, 33.5303, 8),
    ("Californie Marjane Stand", -7.6308, 33.5311, 6),
    ("Oulfa / Hay Hassani Stand", -7.6695, 33.5535, 8),
    ("Facultés / Route El Jadida Stand", -7.6578, 33.5495, 8),
    ("Gare de L'Oasis Stand", -7.6328, 33.5542, 10),
    ("Maârif Twin Center Stand", -7.6322, 33.5865, 12),
    ("Maârif Bd Bir Anzarane Stand", -7.6395, 33.5775, 8),
    ("Abdelmoumen Interchange Stand", -7.6261, 33.5754, 10),
    ("Rond-Point d'Europe Stand", -7.6215, 33.5842, 6),
    ("Mers Sultan Stand", -7.6110, 33.5785, 8),
    ("Habous / Palais Royal Stand", -7.6042, 33.5765, 6),
    ("Derb Sultan El Fida Stand", -7.6035, 33.5685, 8),
    ("Derb Milan Stand", -7.5960, 33.5625, 6),
    ("Parc de la Ligue Arabe Stand", -7.6205, 33.5890, 8),
    ("Place de la Victoire Stand", -7.6052, 33.5862, 6),
    ("Gare Casa Voyageurs Stand", -7.5900, 33.5900, 10),
]

# 5 real Casablanca White Grand Taxi (Dacia Lodgy, 6 pax) collective arterial corridors
GRAND_TAXI_CORRIDORS: Dict[str, List[Tuple[str, float, float]]] = {
    "GT1": [
        ("GT Lissasfa", -7.6745, 33.5228),
        ("GT Sidi Maârouf Sud", -7.6620, 33.5280),
        ("GT Sidi Maârouf", -7.6510, 33.5330),
        ("GT Technopark", -7.6562, 33.5425),
        ("GT CIL / Rivoli", -7.6460, 33.5500),
        ("GT L'Oasis", -7.6328, 33.5542),
        ("GT Beauséjour", -7.6410, 33.5665),
        ("GT Maârif Bir Anzarane", -7.6395, 33.5775),
        ("GT Maârif Twin Center", -7.6322, 33.5865),
        ("GT Mers Sultan", -7.6110, 33.5785),
    ],
    "GT2": [
        ("GT Hay Nassim", -7.6720, 33.5355),
        ("GT Oulfa Sud", -7.6710, 33.5450),
        ("GT Oulfa", -7.6695, 33.5535),
        ("GT Hay Hassani", -7.6635, 33.5520),
        ("GT Facultés", -7.6578, 33.5495),
        ("GT Californie", -7.6308, 33.5311),
        ("GT Polo / Oasis", -7.6285, 33.5475),
        ("GT Hôpitaux", -7.6245, 33.5645),
        ("GT Abdelmoumen", -7.6261, 33.5754),
        ("GT Derb Sultan", -7.6035, 33.5685),
    ],
    "GT3": [
        ("GT Sidi Maârouf Zenith", -7.6485, 33.5260),
        ("GT Casa Nearshore", -7.6383, 33.5303),
        ("GT Azzohour", -7.6240, 33.5305),
        ("GT Taddart", -7.6168, 33.5321),
        ("GT Inara", -7.6145, 33.5445),
        ("GT Bd Al Qods", -7.6120, 33.5565),
        ("GT El Fida", -7.6075, 33.5660),
        ("GT Habous", -7.6042, 33.5765),
        ("GT Casa Voyageurs", -7.5900, 33.5900),
    ],
    "GT4": [
        ("GT Lissasfa", -7.6745, 33.5228),
        ("GT Sidi Maârouf", -7.6510, 33.5330),
        ("GT Panoramique", -7.6240, 33.5430),
        ("GT Bouchntouf", -7.6080, 33.5560),
        ("GT Derb Milan", -7.5960, 33.5625),
        ("GT Derb Sultan", -7.6035, 33.5685),
        ("GT Place de la Victoire", -7.6052, 33.5862),
        ("GT Casa Voyageurs", -7.5900, 33.5900),
    ],
    "GT5": [
        ("GT Maârif Ouest", -7.6465, 33.5795),
        ("GT Maârif Twin Center", -7.6322, 33.5865),
        ("GT Rond-Point d'Europe", -7.6215, 33.5842),
        ("GT Parc Ligue Arabe", -7.6205, 33.5890),
        ("GT Mers Sultan", -7.6110, 33.5785),
        ("GT Habous", -7.6042, 33.5765),
        ("GT Belvédère", -7.5965, 33.5860),
        ("GT Casa Voyageurs", -7.5900, 33.5900),
    ],
}


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(min(1.0, a)))


def load_drive_nodes() -> List[Tuple[float, float]]:
    ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
    tree = ET.parse(RES_DIR / "casa_corridor_drive.graphml")
    pts: List[Tuple[float, float]] = []
    for node in tree.getroot().findall(".//g:node", ns):
        x = y = None
        for d in node.findall("g:data", ns):
            k = d.attrib.get("key")
            if k == "d0" and d.text:
                x = float(d.text)
            elif k == "d1" and d.text:
                y = float(d.text)
        if x is not None and y is not None:
            pts.append((x, y))
    return pts


def snap(lon: float, lat: float, drive_pts: List[Tuple[float, float]]) -> Tuple[float, float]:
    best = min(drive_pts, key=lambda p: (p[0] - lon) ** 2 + (p[1] - lat) ** 2)
    return round(best[0], 6), round(best[1], 6)


def main() -> None:
    drive_pts = load_drive_nodes()
    print(f"Loaded {len(drive_pts)} drive graph nodes.")

    # 1. Write Petit Taxi (Red) stands GeoJSON
    pt_features: List[Dict[str, Any]] = []
    total_petit_taxis = 0
    for idx, (name, lon, lat, count) in enumerate(PETIT_TAXI_STANDS, start=1):
        slon, slat = snap(lon, lat, drive_pts)
        total_petit_taxis += count
        pt_features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": f"PT{idx:02d}",
                    "name": name,
                    "count": count,
                    "vehicle": "Dacia Logan",
                    "color": "red",
                },
                "geometry": {"type": "Point", "coordinates": [slon, slat]},
            }
        )
    (RES_DIR / "casa_corridor_petit_taxi_stands.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": pt_features}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"[OK] casa_corridor_petit_taxi_stands.geojson: {len(pt_features)} stands ({total_petit_taxis} Red Petits Taxis)")

    # 2. Merge White Grand Taxi (GT1-GT5) cleanly into bus stations, routes, and bus_lines.csv (idempotent)
    bus_st_path = RES_DIR / "casablanca_bus_stations.geojson"
    bus_rt_path = RES_DIR / "casablanca_bus_routes.geojson"
    bus_lines_path = RES_DIR / "bus_lines.csv"

    bus_st = json.loads(bus_st_path.read_text(encoding="utf-8"))
    bus_rt = json.loads(bus_rt_path.read_text(encoding="utf-8"))

    # Remove any previous GT* entries so script is 100% idempotent
    base_stations: List[Dict[str, Any]] = []
    for f in bus_st["features"]:
        if str(f["properties"].get("id", "")).startswith("GT"):
            continue
        lines = [x.strip() for x in str(f["properties"].get("lines", "")).split(",") if x.strip() and not x.strip().startswith("GT")]
        f["properties"]["lines"] = ",".join(lines)
        base_stations.append(f)

    base_routes = [f for f in bus_rt["features"] if not str(f["properties"].get("line", "")).startswith("GT")]

    with bus_lines_path.open("r", encoding="utf-8") as fh:
        base_csv_rows = [row for row in csv.reader(fh) if row and not row[0].startswith("GT")]

    gt_station_by_key: Dict[str, Dict[str, Any]] = {}
    gt_counter = 1
    gt_csv_rows: List[List[str]] = []

    for line_code, stops in GRAND_TAXI_CORRIDORS.items():
        line_coords: List[List[float]] = []
        line_stops: List[Tuple[str, float, float]] = []
        for name, lon, lat in stops:
            slon, slat = snap(lon, lat, drive_pts)
            # Reuse an existing station (bus or GT) within 110m for realistic multimodal transfers
            matched_id = None
            matched_coord = (slon, slat)
            for f in base_stations:
                fx, fy = f["geometry"]["coordinates"]
                if haversine_m(fx, fy, slon, slat) <= 110.0:
                    matched_id = f["properties"]["id"]
                    matched_coord = (fx, fy)
                    cur_lines = {x.strip() for x in str(f["properties"]["lines"]).split(",") if x.strip()}
                    cur_lines.add(line_code)
                    f["properties"]["lines"] = ",".join(sorted(cur_lines))
                    break
            if matched_id is None:
                for key, gf in gt_station_by_key.items():
                    fx, fy = gf["geometry"]["coordinates"]
                    if haversine_m(fx, fy, slon, slat) <= 110.0:
                        matched_id = gf["properties"]["id"]
                        matched_coord = (fx, fy)
                        cur_lines = {x.strip() for x in str(gf["properties"]["lines"]).split(",") if x.strip()}
                        cur_lines.add(line_code)
                        gf["properties"]["lines"] = ",".join(sorted(cur_lines))
                        break
            if matched_id is None:
                matched_id = f"GT{gt_counter:02d}"
                gt_counter += 1
                gt_station_by_key[matched_id] = {
                    "type": "Feature",
                    "properties": {
                        "id": matched_id,
                        "lines": line_code,
                        "short_name": name,
                        "supplier": "Grand Taxi Casablanca",
                        "linekat": "GrandTaxi",
                    },
                    "geometry": {"type": "Point", "coordinates": [slon, slat]},
                }
            line_stops.append((matched_id, matched_coord[0], matched_coord[1]))
            line_coords.append([round(matched_coord[0], 5), round(matched_coord[1], 5)])

        base_routes.append(
            {
                "type": "Feature",
                "properties": {"line": line_code, "operator": "Grand Taxi Casablanca", "service": "GrandTaxi"},
                "geometry": {"type": "LineString", "coordinates": line_coords},
            }
        )
        # Calibrate inter-stop travel time at ~26 km/h arterial Grand Taxi speed
        for i, (sid, x, y) in enumerate(line_stops):
            if i == 0:
                mins = 0
            else:
                d = haversine_m(line_stops[i - 1][1], line_stops[i - 1][2], x, y)
                mins = max(1, int(round((d / (26.0 / 3.6)) / 60.0)))
            gt_csv_rows.append([line_code, sid, str(mins)])

    all_stations = base_stations + list(gt_station_by_key.values())
    bus_st_path.write_text(
        json.dumps({"type": "FeatureCollection", "features": all_stations}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    bus_rt_path.write_text(
        json.dumps({"type": "FeatureCollection", "features": base_routes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with bus_lines_path.open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh)
        w.writerows(base_csv_rows)
        w.writerows(gt_csv_rows)
    print(f"[OK] Added GT1-GT5 ({len(gt_station_by_key)} new GT stands, {len(gt_csv_rows)} GT stop entries, total {len(all_stations)} road-transit stops)")


if __name__ == "__main__":
    main()
