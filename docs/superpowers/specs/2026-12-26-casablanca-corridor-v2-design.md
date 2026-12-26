# CasablancaBox v2 — South-Central Casablanca Multimodal Corridor Design

**Date:** 2026-12-26  
**Repository:** `yasssssssserrr/BachelorThesis` (strictly isolated from `MARS-Group-HAW/model-soh`)  
**Selected Approach:** Approach 2 — South-Central Casablanca Corridor (`Sidi Maârouf → L'Oasis → Maârif / Abdelmoumen`)

---

## 1. Intent & Why

The v1 thesis release proved non-breaking `Train`/`Tram` coexistence and comparative multimodal evaluation inside a 7 × 7 km Sidi Maârouf box with 400 citizens, one Tramway line (5 stops along the northern rim), one Bus line (`L300`), and 6 shared bike hubs. Because Tram T1 only skimmed the AOI edge and `L300` was the sole bus line with uniform 3-minute stop-to-stop spacing, the simulation understated Casablanca's real multimodal network density.

**CasablancaBox v2** brings real South-Central Casablanca to life while staying self-contained, reproducible, and publishable on GitHub Pages:

- **Real multi-line transit web:** Extends the Area of Interest northward from Sidi Maârouf through **Technopark, L'Oasis, and Maârif to Abdelmoumen** (~9.5 × 9.5 km), enabling **Tramway T1** (extended to 11+ stops), **Tramway T2** (intersecting T1 at **Abdelmoumen** for genuine `T1 ↔ T2` rail transfers), **Casabusway BW1** (dedicated BRT cutting east–west across Sidi Maârouf from `Al Laymoun [T1]` through `Casanearshore` to `California / Taddart`), **Casabus L300, L007, and L036** (with distance-calibrated realistic travel times), and **ONCF TNR commuter rail** (`Gare Ennassim ↔ Gare L'Oasis`, exercising live `TrainLayer` + `TramLayer` coexistence).
- **Realistic multimodal urban mix:** Enables **private cars** (`CapabilityDrivingWithProbability`, backed by OSM `CarParkingLayer`) alongside walking, shared bikes, buses, BRT, tramways, and commuter rail, with **1,000 citizens** and **3-replication statistics** (mean ± SD) per scenario.
- **Modern runtime parity:** Upgrades `SOHModel`, `CasablancaBox`, `SOHTests`, and CI to **`.NET 10` (LTS, `net10.0`)** + **`Mars.Life.Simulations 5.3.1`**, matching current `MARS-Group-HAW/model-soh@master`.
- **Upgraded interactive web workspace:** Adds a **spatial demand/corridor heatmap toggle**, **side-by-side scenario comparison mode**, **line-level transit badges & filters** (`T1`, `T2`, `BW1`, `L300`, `L007`, `L036`, `TNR`, plus `Car`), and an academic **BibTeX citation & methodology block** — still 100% static, zero-CDN, and under GitHub Pages size budgets.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
1. **Runtime parity:** Build and pass all unit tests on `.NET 10` (`net10.0`) + `Mars.Life.Simulations 5.3.1` locally and in GitHub Actions CI.
2. **Real South-Central Casablanca geospatial corridor:** Deterministically extract and validate OSM walk, drive, tram (T1 + T2), ONCF rail, building (`code = 1500`), landuse (`OsmFeatureCodes` `7201–7220`), POI, car parking, bike rental, and multi-line transit station datasets covering **lon `[-7.685, -7.600]`, lat `[33.495, 33.582]`** (~8.0 × 9.6 km: Bouskoura Forest / Sidi Maârouf / Lissasfa in the south through L'Oasis / Maârif / Abdelmoumen in the north).
3. **Multi-line transit & live `Train`/`Tram` coexistence:**
   - **Tramway T1 & T2** on one connected `casablanca_tram_network.graphml` with a real shared interchange station at **Abdelmoumen** (`lines: "T1,T2"`), enabling native 2-leg `T1 ↔ T2` transfers via `WalkingTramDrivingMultimodalRoute`.
   - **Casabusway BW1** + **Casabus L300, L007, L036** on `BusLayer` with distance-calibrated inter-stop minutes (15–22 km/h urban bus, 20–26 km/h BW1 BRT — fixing the v1 flat-3-min 2.4 km/h bug).
   - **ONCF TNR** (`Gare Bouskoura / Ennassim ↔ Gare L'Oasis`) on a **topologically disjoint** `casablanca_oncf_rail.graphml` subgraph loaded into `TrainLayer`, proving `TrainDriver` and `TramDriver` coexist simultaneously without cross-routing.
   - **Private Cars** (`CapabilityDrivingWithProbability = 0.25`) using OSM `casablanca_car_parking.geojson` and `CarParkingLayer`.
4. **Hardened `TrainDriver` & `TrainSteeringHandle`:** Mirror our `TramDriver` thread-safety locks (`lock (Environment)`), `PassengerAmount` property export, and `TrainSteeringHandle` `tripTime <= 0` guard so bidirectional ONCF TNR departures never race or strand.
5. **Statistical rigor (3 replications per scenario):** Run **5 policy scenarios × 3 replications** (`seed_1`, `seed_2`, `seed_3` directory layout natively supported by `casablanca-eval compare`) with **1,000 citizens** (`07:00–10:00`, `deltaT = 1s`), reporting mean ± SD in `results/scenario_comparison.csv` / `.md` and the web workspace.
6. **Upgraded Web Visualization (`web/`):**
   - Add `Car` (`CarDriving` / `"D"`) and `ONCF Train` (`"R"` distinct from Tram `"T"`) modes + per-line transit filters (`T1`, `T2`, `BW1`, `L300`, `L007`, `L036`, `TNR`).
   - Add **Spatial Density / Corridor Demand Heatmap** toggle (canvas offscreen grid accumulated from active/windowed citizen & transit trajectories, zero external dependencies).
   - Add **Side-by-Side Scenario Compare** mode (synchronized clock, synced pan/zoom dual-canvas or split KPI + diff panel comparing any two of the 5 scenarios live).
   - Add **Academic Citation / BibTeX copy block** in `#methodology`.
   - Keep total `web/data/` payload **≤ 6 MB** (strict RFC 8259 JSON, zero external CDNs).

### Non-Goals
- Full Greater Casablanca metro expansion to Sidi Moumen / Ain Sebaâ / Sidi Bernoussi / T3 / T4 (Approach 3 — avoided to keep repo size, build time, and agent density tractable).
- GTFS real-time feeds or dynamic traffic-signal phase optimization.
- Backend servers, external JS/CSS CDNs, or Mapbox/Google Maps API keys.
- Touching or sending PRs to `MARS-Group-HAW/model-soh`.

### Anti-Goals
- **Broken cross-routing between ONCF heavy rail and Casatramway:** `casablanca_oncf_rail.graphml` and `casablanca_tram_network.graphml` must never share a graph node (both use `SpatialModalityType.TrainDriving`); transfers between `Gare L'Oasis` (ONCF) and `L'Oasis` (Tram T1) happen via walking.
- **Bloated Git repository:** Keep all new `.graphml` and `.geojson` inputs compact and pruned to the ~8 × 9.6 km corridor (no raw >20 MB simulation outputs committed; raw `*_trips.geojson` remain gitignored).
- **Unverified or fabricated station coordinates:** Every station coordinate must come from real OpenStreetMap Casablanca data fetched via Overpass, verified within corridor bounds and snapped to its graph within strict distance tolerances.

---

## 3. Approaches Considered

| Approach | Scope | Trade-offs | Decision |
| --- | --- | --- | --- |
| **1. Living Sidi Maârouf Hub** | Keep 7 × 7 km AOI; add BW1, L007, L036, ONCF Ennassim, cars | Fast & tiny repo, but cannot include Tram T2 or T1↔T2 interchange | Rejected (user wants multi-line Tramway + broader real Casablanca) |
| **2. South-Central Casablanca Corridor** | Expand AOI to ~8 × 9.6 km (`Sidi Maârouf → L'Oasis → Maârif / Abdelmoumen`); T1 + T2 (Abdelmoumen transfer) + BW1 + L300/L007/L036 + ONCF TNR + Cars + `.NET 10` + 3-rep eval + upgraded `web/` | Real multi-line Tramway transfers (`T1 ↔ T2`), BRT (`BW1`), heavy rail (`TNR`), and business+urban Casablanca fabric while staying self-contained & fast enough for 5×3 runs | **Selected by user** |
| **3. Greater Casablanca Metro** | ~16 × 14 km (T1–T4 + BW1–BW2) | Multi-hundred-MB graphs, slow MARS runs, very sparse agent density unless running 5,000+ citizens | Rejected (too heavy for self-contained GitHub repo/Pages) |

---

## 4. Technical Architecture & Detailed Design

### 4.0 Resolved Architectural Decisions (Builder Check Calls)
Four key engineering decisions surfaced during technical verification against `SOHModel` and are locked here (the user may override any of them on review):
1. **Realistic transit `ExpectedTravelTime` calibration (Our call):** Upstream `MultimodalRouteCommons.ExpectedTravelTime` currently omits `ModalChoice.Bus` and `ModalChoice.Train` from its `switch`, treating transit legs as 0-second instant travel. In v2, we add realistic commercial-speed + boarding-wait estimates (`Bus`: `18 km/h + 180 s`, `Tram` (`WalkingTramDrivingMultimodalRoute`): `20 km/h + 180 s`, `Train` (`WalkingTrainDrivingMultimodalRoute`): `50 km/h + 240 s`, `Ferry`: `18 km/h + 240 s`). This prevents transit from artificially starving private cars and bikes, allows `FindRailRoute` to genuinely prefer faster ONCF TNR over Tramway on longer hops, and preserves 100% of upstream `SOHTests` (no upstream test asserts 0s for transit).
2. **Replication strategy (Our call):** `Mars.Interfaces.Model.Globals` in 5.3.x exposes no config-level RNG seed and `DayPlanGenerator` uses `RandomHelper.Random`. We add an optional `--output-dir <path>` CLI override to `CasablancaBox/Program.cs` (and check if MARS 5.3.1 exposes a seed API; if not, run 3 independent process executions per scenario into `seed_1`, `seed_2`, `seed_3`). `casablanca-eval compare` already aggregates `seed_*` folders into mean ± SD automatically.
3. **Replace v1 resources cleanly after tagging `v1.0-sidi-maarouf` (Our call):** Tag current `main` (`ee95453`) as `v1.0-sidi-maarouf` so the original Sidi Maârouf release stays permanently reproducible in Git, then replace v1 resources, configs, and tests in-place with v2 South-Central Casablanca corridor assets. This keeps the repo compact and prevents doubling `<None Update="resources\**\*">` build copies.
4. **Overpass OSM transit fallback policy (Our call):** `build_corridor_v2.py` extracts real OSM `route=tram`, `route=train`, and `route=bus` relations first. If any named Casablanca bus/BRT corridor (`BW1`, `L300`, `L007`, `L036`) has an incomplete OSM route relation, the script assembles ordered stops strictly from real OSM `public_transport=platform` / `highway=bus_stop` nodes along that published corridor (zero fabricated coordinates). Downstream `metrics.py`, `web_export.py`, and `web/` line chips are data-driven from the actual exported lines.

### 4.1 Runtime & Framework Upgrade (`.NET 10` + `Mars.Life.Simulations 5.3.1`)
- Install `.NET 10` SDK locally to `$env:USERPROFILE\.dotnet` (via official `dotnet-install.ps1 -Channel 10.0`).
- Update `TargetFramework` from `net8.0` to `net10.0` in:
  - `SOHModel/SOHModel.csproj` (+ bump `Mars.Life.Simulations` to `5.3.1`)
  - `CasablancaBox/CasablancaBox.csproj`
  - `SOHTests/SOHTests.csproj`
- Update `.github/workflows/ci.yml` (`dotnet-version: "10.0.x"`) and `scripts/run_experiments.ps1` (`bin\Release\net10.0`).
- Harden `SOHModel/Train/`:
  - `TrainDriver.cs`: add `public int PassengerAmount => Train?.Passengers.Count ?? 0;` and `lock (Environment)` around `NearestNode`, `FindShortestRoute`, `Insert`, `Remove`, and `_steeringHandle.Move()` (matching `TramDriver` & `BusDriver`).
  - `TrainSteeringHandle.cs`: guard `tripTime <= 0` in `CalculateDrivingDistance` (matching `TramSteeringHandle`).
  - `CasablancaBox/Program.cs`: add `"TrainDriver_trips.geojson"` to `KnownTripOutputFiles` so ONCF TNR trajectories are cleaned/moved per scenario run.
  - Note on `CarDriving` telemetry: `Citizen_trips.geojson` already emits `ActiveCapability` and `RouteMainModality = "CarDriving"` when citizens drive own cars; no separate `CarDriver` agent is needed.

### 4.2 South-Central Casablanca Corridor Geospatial Pipeline
Build a single reproducible Python data-prep script (`CasablancaBox/resources/scripts/build_corridor_v2.py`, runnable via `uv`) that queries live OpenStreetMap Overpass API for the bounding box **`lon [-7.685, -7.600], lat [33.495, 33.582]`** and generates clean, BOM-free, `OsmFeatureCodes`-validated inputs:

1. **Corridor AOI (`casa_corridor_aoi.geojson`):** Polygon covering Sidi Maârouf, Lissasfa, Hay Nassim, Technopark, L'Oasis, Californie, Maârif, and Abdelmoumen.
2. **Spatial Graphs (single giant connected component each, verified by `test_geodata.py`):**
   - `casa_corridor_walk.graphml` + `casa_corridor_walk_graph.geojson` (pedestrian network; simplified/contracted degree-2 nodes via OSMnx or clean polyline simplification to keep `.graphml` compact, target ≤ 18 MB).
   - `casa_corridor_drive.graphml` + `casa_corridor_drive_graph.geojson` (drivable road network including Boulevards Sidi Maârouf, Al Qods, Panoramique, Abdelmoumen, Anoual, Ghandi, Route d'El Jadida; target ≤ 12 MB).
   - `casablanca_tram_network.graphml` + `casablanca_tram_network.geojson` (undirected `TrainDriving` graph connecting **Tram T1** from `Lissasfa Terminus` north through `Al Laymoun → Facultés → Gare Casa Sud → Zenith → Technopark → Panoramique → L'Oasis → Bachkou → Mekka → Abdelmoumen → Faculté de Médecine` AND **Tram T2** east–west through `Ghandi → Rivoli → Anoual → Abdelmoumen [shared T1/T2 node!] → El Fida`, using real OSM light-rail geometry).
   - `casablanca_oncf_rail.graphml` + `casablanca_oncf_rail.geojson` (undirected `TrainDriving` graph strictly **disjoint** from the tram graph, running along the real ONCF Casablanca–Marrakech/Airport railway corridor: `Gare Ennassim ↔ Gare L'Oasis ↔ Gare Mers Sultan`, with ≥ 50 m separation from any tram graph node).
3. **Transit Stations & Calibrated Schedules:**
   - **Tramway (`casablanca_tram_stations.geojson`, `tram_lines.csv`):**
     - `T1`: 11–12 real stations (`Lissasfa Terminus` ↔ `Abdelmoumen` / `Faculté de Médecine`)
     - `T2`: 6–8 real stations crossing the corridor (`Beauséjour / Ghandi` ↔ `Abdelmoumen` ↔ `Anoual / El Fida`)
     - Shared interchange at **Abdelmoumen** tagged `"lines": "T1,T2"` so `WalkingTramDrivingMultimodalRoute` automatically plans 2-leg `T1 ↔ T2` transfers!
     - Inter-stop minutes calibrated from real track distance at **20 km/h** average commercial speed (min 1 min, rounded).
   - **Bus & BRT (`casablanca_bus_stations.geojson`, `casablanca_bus_routes.geojson`, `bus_lines.csv`):**
     - **BW1 (Casabusway BRT):** Real stations across Sidi Maârouf & Californie (`Al Laymoun [T1]` ↔ `Sidi Maârouf` ↔ `Al Moustakbal` ↔ `Casanearshore` ↔ `Californie` ↔ `Taddart` ↔ `Hay Cherifa` ↔ `Inara`, ~22 km/h commercial speed, 6–8 min peak headway, articulated 140-pax capacity in `bus.csv` or distinct vehicle type `"Busway"`!).
     - **L300 (Suburban):** `Bouskoura / Forêt` ↔ `Sidi Maârouf` ↔ `Technopark` ↔ `Gare L'Oasis` ↔ `Abdelmoumen / Hôpitaux` (distance-calibrated at ~18 km/h — fixing the v1 flat-3-min 2.4 km/h anomaly!).
     - **L007 (Urban):** `Sidi Maârouf` ↔ `Californie` ↔ `Maârif / Ghandi` (~16 km/h).
     - **L036 (Urban Feeder):** `Hay Nassim / Gare Ennassim [TNR]` ↔ `Sidi Maârouf` ↔ `Facultés [T1]` (~16 km/h).
   - **ONCF TNR Rail (`casablanca_oncf_stations.geojson`, `train_tnr_line.csv`, `train.csv`):**
     - Real ONCF stations inside the corridor (`Gare Ennassim` ↔ `Gare L'Oasis` ↔ `Gare Mers Sultan`), Alstom Z2M / TNR kinematics in `train.csv` (`maxSpeed = 33.3 m/s`, `capacity = 600`), 15–20 min bidirectional peak headways.
4. **Urban Context Layers (100% `OsmFeatureCodes` compliant):**
   - `casa_corridor_buildings.geojson` (all tagged `"code": 1500`), `casa_corridor_landuse.geojson` (valid `7201–7220` codes), `casa_corridor_pois.geojson` (all valid `< 7200` codes covering `Eat`, `Errand`, `FreeTime`), `casa_corridor_car_parking.geojson` (OSM `amenity=parking` spaces with capacity for `CarParkingLayer`), and `casa_corridor_bike_hubs.geojson` (12 well-distributed shared bike hubs across Sidi Maârouf, Technopark, L'Oasis, Maârif, and Abdelmoumen with unique IDs and `"Anzahl": 12`).

*Builder decision left open:* Exact station count per line (within ±2 stations depending on exact Overpass coverage inside the bounding box) and degree-2 road simplification tolerance (`5–10 m`) to balance visual smoothness against `.graphml` file size.

### 4.3 Comparative Experiment Suite (5 Scenarios × 3 Replications, 1,000 Citizens)
All 5 scenarios run **1,000 citizens** (`07:00–10:00`, `deltaT = 1s`) across **3 replications** (`seed_1`, `seed_2`, `seed_3`), enabling mean ± SD statistics in `casablanca-eval compare`:

| Scenario | Policy Condition | Research Question |
| --- | --- | --- |
| `legacy_s1_minimal` | Single-direction `T1` + `L300` only (no `T2`, `BW1`, `L007`, `L036`, `TNR`), 25% car ownership | Quantifies the baseline gap before Casablanca's multi-line multimodal network |
| `baseline` | Full real South-Central Casablanca network: bidirectional `T1` + `T2` (8m), `BW1` (8m), `L300`/`L007`/`L036` (10–12m), `ONCF TNR` (20m), 12 bike hubs, 25% car ownership | Reference multimodal equilibrium across all 6 modes (Walk, Car, Bike, Bus/BRT, Tram, TNR Train) |
| `high_frequency` | Peak frequency boost: `T1`/`T2` (5m), `BW1` (5m), `L300`/`L007`/`L036` (6m), `TNR` (10m) | Measures car-to-transit mode shift and crowding relief under high-frequency investment |
| `no_shared_bikes` | Full transit + cars, `CapabilityCycling = false` | Measures last-mile accessibility loss and walk/car/bus fallback without micromobility |
| `tram_disruption` | `T1` & `T2` outage (`0` trams dispatched, `CapabilityTram = false`), `BW1` + Casabus + `ONCF TNR` + Bikes + Cars active | Tests corridor resilience when light rail fails and passengers divert to `BW1`, `TNR`, buses, bikes, and cars |

*(Note on `Citizen` rail/car taxonomy: `SOHModel` emits `ModalChoice.CarDriving` for private cars, and `ModalChoice.Train` for both Tramway and ONCF TNR on `Citizen_trips`. To distinguish Tram T1/T2 vs. ONCF TNR cleanly in `analysis/` and `web/`, `Citizen` or `web_export.py` can either add a read-only `ActiveRailKind` trip field (`"Tram"` / `"Train"` / `""`) on `MultiCapableAgent` — 3 lines of C#! — OR infer from vehicle telemetry. Adding a tiny `ActiveRailKind` trip property on `MultiCapableAgent` is 3 lines, zero breaking change, and gives 100% exact Tram vs. ONCF TNR modal split!)*

### 4.4 Python Evaluation & Web Export (`analysis/`)
- Extend `MODALITIES` in `metrics.py` cleanly to support **6 modes**: `Walking`, `CarDriving`, `Bus` (L300/L007/L036 + BW1), `CyclingRentalBike`, `Tram` (T1/T2), and `Train` (ONCF TNR) — using `ActiveRailKind` when present (falling back gracefully to `Train` for backwards-compatible v1 fixtures!).
- Break down `transit_occupancy` by **mode and line** (`T1`, `T2`, `TNR`, `BW1`, `L300`, `L007`, `L036`) with realistic per-vehicle capacities (`EvoBus = 105`, `Busway = 140`, `Citadis 302 = 256`, `ONCF Z2M = 600`).
- Enhance `compare_scenarios` to compute **mean ± SD** across `seed_1..seed_3` for total trips, mode shares, multimodal share, and peak loads, and export representative `seed_1` trajectories + 3-run aggregate stats to `web/data/`.
- Keep `web/data/` total size **≤ 6 MB** (adjusting citizen track cadence to `15s–20s` and capping rendered buildings to 1,400 largest footprints).

### 4.5 Interactive Web Workspace v2 (`web/`)
Keep the exact restrained scientific publication aesthetic (`sonobox-reconstruction-lab` / `ch-ips-viewer` tokens, zero external CDNs, HiDPI Canvas, Web Worker local GeoJSON import) and add four high-impact capabilities:
1. **6-Mode + Line-Level Filtering:** Distinct colorblind-safe tokens for Walking (`#4C78A8`), Private Car (`#79706E`), Bus/BW1 (`#F58518` / `#D95F02`), Shared Bike (`#54A24B`), Tram T1/T2 (`#E45756`), and ONCF TNR (`#9D755D` / `#7B5EA7`), plus clickable **line chips** (`T1`, `T2`, `BW1`, `L300`, `L007`, `L036`, `TNR`) to isolate any corridor on the map.
2. **Spatial Demand / Corridor Heatmap Layer:** Toggleable canvas heatmap rendered onto an offscreen grid (50 × 50 grid over the corridor bounds) accumulating either instantaneous window density or full-peak cumulative trajectory hits across active modes, drawn with a clean perceptually uniform warm ramp beneath stations & vehicles.
3. **Side-by-Side Scenario Comparison Mode:** A `Single | Compare` toggle in the map toolbar that splits the map canvas into synchronized **Left (Scenario A)** vs. **Right (Scenario B)** canvases sharing the exact same simulation clock, pan/zoom transform, mode filters, and heatmap toggle — with an inline live delta bar (`Δ Active Citizens`, `Δ Transit Vehicles`, `Δ Mode Split`).
4. **Academic Citation & BibTeX Block:** Clean copyable BibTeX card + thesis metadata block in `#methodology` (author: Yasser Ibourk, Bachelor Thesis, HAW Hamburg / MARS Group SOHModel attribution, CasablancaBox v2 corridor summary), plus `± SD` indicators in KPI cards and the comparison table.

---

## 5. Verification Plan

1. **`.NET 10` Build & Tests:** `dotnet build CasablancaThesis.sln -c Release` (`0 Error(s)`) and `dotnet test SOHTests/SOHTests.csproj -c Release` — all 321+ existing tests PLUS new unit tests verifying:
   - `T1 ↔ T2` multi-line transfer routing at Abdelmoumen (`WalkingTramDrivingMultimodalRoute`)
   - Disjoint ONCF TNR (`TrainLayer`) + Casatramway (`TramLayer`) coexistence without cross-routing
   - `TrainDriver` parallel bidirectional thread-safety & `PassengerAmount`
   - `CasablancaMediatorLayerTests` on the expanded South-Central Casablanca corridor datasets
   - `ActiveRailKind` telemetry distinction between `Tram` and `Train`
2. **Python `pytest`:** All existing tests + expanded `test_geodata.py` (validating all corridor graphs, 1 connected component each, disjoint tram vs. ONCF rail subgraphs, realistic bus/BRT/tram/rail implied speeds, valid `OsmFeatureCodes`, parking & bike hubs, zero UTF-8 BOMs) + multi-mode & mean±SD `metrics.py`/`web_export.py` tests.
3. **Node / Web Tests:** `node --check` on all ES modules + expanded `verify-data.mjs` & `verify-decoder.mjs` (validating 6 modes, line metadata, 3-rep summary stats, strict RFC 8259 JSON, ≤ 6 MB budget, and heatmap grid helpers).
4. **End-to-End 5 × 3 Scenario Execution:** Run all 15 simulation runs via `scripts/run_experiments.ps1`, regenerate `results/` + `web/data/`, update `README.md`, and verify GitHub Actions CI + GitHub Pages deploy green.
