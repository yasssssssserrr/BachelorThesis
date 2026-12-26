# CasablancaBox — Multimodal Urban Mobility Simulation (Bachelor Thesis)

An agent-based multimodal mobility simulation of **Sidi Maârouf (Casablanca, Morocco)** built on the **MARS / SmartOpenHamburg (`SOHModel`, .NET 8)** framework, paired with a 5-scenario comparative experiment suite, an automated Python evaluation pipeline (`casablanca-eval`), and an **[interactive web visualization workspace](https://yasssssssserrr.github.io/BachelorThesis/)** (`web/`).

Citizens execute daily morning-peak plans (`07:00–10:00`, 1-second resolution) across four transport modes:
- **Walking** — pedestrians on the Sidi Maârouf sidewalk network (`Walking`)
- **Bus (Line L300)** — `BusDriver` + `EvoBus` (capacity 105) on the road network (`CarDriving` + `Walking`)
- **Tram (Line T1)** — `TramDriver` + `Alstom Citadis 302` (capacity 256) on the Tramway T1 track (`TrainDriving` + `Walking`)
- **Shared Rental Bicycles** — `RentalBicycle` stations across Sidi Maârouf (`Cycling` + `Walking`)

> **MARS Modality Taxonomy Note:** The external `Mars.Life.Simulations` NuGet package defines `ModalChoice.Train` and `SpatialModalityType.TrainDriving` without a separate `Tram` enum member. `SOHModel` in this repository implements **non-breaking `Train` and `Tram` coexistence** via independent per-agent `CapabilityTrain` / `CapabilityTram` sub-capabilities, layer-aware route comparison, and active route-type boarding dispatch.

---

## Area of Interest — Sidi Maârouf, Casablanca

![Sidi Maârouf Area of Interest](assets/sidi_maarouf.png)

---

## System Architecture

```mermaid
flowchart LR
    OSM["OSM & Transit Inputs\n(.graphml, .geojson, .csv)"] --> SOH["SOHModel (.NET 8)\nNon-breaking Train/Tram Coexistence\nMultimodal Routing & Steering"]
    SOH --> BOX["CasablancaBox Runner\n5 Scenario Configs (07:00–10:00)\n400 Citizens, 1s Ticks"]
    BOX --> RAW["Trip Trajectories\nCitizen / BusDriver / TramDriver\n(.geojson)"]
    RAW --> EVAL["analysis/ (casablanca-eval)\nStreaming GeoJSON/CSV Loader\nMode Split, Transfers & Load"]
    EVAL --> OUT["results/\nSummary Tables, Markdown\n& Publication Charts"]
```

---

## Repository Layout

```text
BachelorThesis/
├── CasablancaThesis.sln         # Pruned .NET 8 solution (SOHModel + CasablancaBox + SOHTests)
├── SOHModel/                    # Hardened SOH simulation model with Tram subsystem & Train/Tram coexistence
├── CasablancaBox/               # Casablanca entry point, resources/, scenarios/, and OSM data-prep scripts
├── SOHTests/                    # Upstream + regression xUnit tests (Train, Tram, Ferry, Coexistence)
├── analysis/                    # CLI Python evaluation & comparison package (`casablanca-eval`) + pytest suite
├── scripts/
│   └── run_experiments.ps1      # One-command build, 5-scenario execution, evaluation & comparison runner
├── results/                     # Verified compact CSV/JSON/Markdown summaries & comparison charts
├── web/                         # Self-contained static research workspace (GitHub Pages: Canvas playback, SVG charts, local GeoJSON drop-in)
├── assets/
│   └── sidi_maarouf.png         # Area of Interest overview map
├── NOTICE.md                    # Upstream provenance & attribution (MARS-Group-HAW/model-soh)
└── .github/workflows/           # CI (.NET 8 + pytest + Node web checks) & GitHub Pages deployment
```

---

## Key Engineering Improvements Over the Prototype

1. **Non-breaking `Train` / `Tram` coexistence (`SOHModel`):** Removed the old `Train` override in `MultiCapableAgent`, `AbstractMultimodalLayer`, and `MultimodalRouteFinder`. Added independent `CapabilityTrain` / `CapabilityTram` properties (`IRailCapabilityAware`), fastest-rail route selection when both layers are present, and route-type boarding dispatch so co-located stations never board the wrong vehicle. Removed hardcoded `Bus`/`Tram` enables in `Citizen.Init()`.
2. **Tram routing, steering & telemetry fixes:**
   - Guarded `TramSteeringHandle.CalculateDrivingDistance` when `Minutes * 60 <= 2 * MinimumBoardingTimeInSeconds` (previously caused negative step distances that stranded reversed trams on 0-minute schedule entries).
   - Fixed `WalkingTramDrivingMultimodalRoute` to snap alternate stations on `SpatialModalityType.Walking` and reject disconnected/null rail segments cleanly.
   - Exposed `TramDriver.PassengerAmount` so `TramDriver_trips` records real passenger loads.
   - Added thread-safety locking around shared `SpatialGraphEnvironment` queries/mutations in `TramDriver` and `BusDriver` to eliminate intermittent `Parallel.ForEach` route-finding races under bidirectional departures.
3. **Bidirectional schedules & realistic kinematics:** Added reverse-direction (`reversedRoute = true`) departures for Tram T1 and Bus L300, populated `tram.csv` with Alstom Citadis 302 kinematics (`maxSpeed = 16.67 m/s`, `length = 32 m`, `mass = 40,000 kg`, `capacity = 256`), and added headless-console protection + automatic per-scenario output isolation in `CasablancaBox/Program.cs`.
4. **Automated evaluation without manual conversion (`analysis/`):** Replaced the old hardcoded-path `evaluate.py` workflow with `casablanca-eval`, which streams 200 MB+ MARS GeoJSON outputs directly (no manual GeoJSON→CSV conversion), computes mode split, multimodal transfer chains, route lengths, and transit occupancy, and generates cross-scenario comparisons.

---

## Active Agents, Entities & Layers

| Agent / Entity | Responsibility |
| --- | --- |
| `Citizen` | Executes a daily activity tour (`Home`, `Work`, `Eat`, `Errands`, `FreeTime`) and selects the fastest available multimodal route across enabled capabilities. |
| `BusDriver` / `TramDriver` | Operates a scheduled Bus (`L300`) or Tram (`T1`) along forward or reversed routes, dwelling at stations and exporting `StableId`, `Line`, and `PassengerAmount`. |
| `Bus` / `Tram` / `RentalBicycle` | Vehicle entities configured from `resources/bus.csv` (EvoBus, cap. 105), `resources/tram.csv` (Alstom Citadis 302, cap. 256), and `resources/bicycle.csv`. |

| Layer | Input File(s) | Responsibility |
| --- | --- | --- |
| `SpatialGraphMediatorLayer` | `casa_sidi_maarouf_walk.graphml`, `casablanca_tram_line.graphml`, `casa_sidi_maarouf_drive.graphml` | Multimodal spatial graph unifying `Walking`, `TrainDriving` (Tram T1), `CarDriving`, and `Cycling`. |
| `VectorBuildingsLayer` / `VectorLanduseLayer` / `VectorPoiLayer` | `casa_buildings.geojson`, `casa_landuse.geojson`, `casa_sidi_maarouf_pois_clean.geojson` | Static urban context mapped to citizen `TripReason` destinations via `MediatorLayer`. |
| `BicycleRentalLayer` | `bicycle_rental_sidi_maarouf.geojson` | Shared bicycle rental stations where citizens lease and return `RentalBicycle` entities. |
| `BusStationLayer` / `BusRouteLayer` / `BusLayer` / `BusSchedulerLayer` | `stations.geojson`, `bus_L300_line.csv`, `casa_sidi_maarouf_drive.graphml`, `bus_driver_schedule_*.csv` | Bus stops, L300 stop sequence, road graph, and departure timetable. |
| `TramStationLayer` / `TramRouteLayer` / `TramLayer` / `TramSchedulerLayer` | `casablanca_T1_stations.geojson`, `tram_t1_line.csv`, `casablanca_tram_line.graphml`, `tram_driver_schedule_*.csv` | Tramway T1 stops (5 stations in AOI), stop sequence, rail graph, and departure timetable. |

---

## Comparative Experiment Suite & Verified Results

All five scenarios simulate **400 citizens** from `citizen_init_10k.csv` over a **3-hour morning peak** (`2025-01-01 07:00:00` → `10:00:00`, `deltaT = 1s`):

| Scenario | Config | Policy / Experimental Condition |
| --- | --- | --- |
| `legacy_unidirectional` | `CasablancaBox/scenarios/config_legacy_unidirectional.json` | Original 10-min one-way schedules (`reversedRoute = false` only) |
| `baseline` | `CasablancaBox/scenarios/config_baseline.json` | Bidirectional 10-min headways on Tram T1 & Bus L300 + shared bikes + walking |
| `high_frequency` | `CasablancaBox/scenarios/config_high_frequency.json` | Bidirectional 5-min peak headways on Tram T1 & Bus L300 |
| `no_shared_bikes` | `CasablancaBox/scenarios/config_no_shared_bikes.json` | Bidirectional 10-min transit with `CapabilityCycling = false` |
| `tram_disruption` | `CasablancaBox/scenarios/config_tram_disruption.json` | True Tram T1 outage (`tram_driver_schedule_empty.csv`, `CapabilityTram = false`) |

### Empirical Comparison (`results/scenario_comparison.md`)

| Scenario | Trips | Walking (%) | Bus L300 (%) | Shared Bike (%) | Tram T1 (%) | Multimodal (%) | Bus Dispatched / Peak Pax | Tram Dispatched / Peak Pax |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_unidirectional` | 629 | 48.8% | 25.0% | 24.8% | 1.4% | 51.2% | 17 / 9 (8.6%) | 17 / 1 (0.4%) |
| `baseline` | 666 | 47.3% | 28.5% | 22.4% | 1.8% | 52.7% | 34 / 10 (9.5%) | 34 / 2 (0.8%) |
| `high_frequency` | 702 | 43.3% | 29.2% | 26.2% | 1.3% | 56.7% | 70 / 7 (6.7%) | 70 / 1 (0.4%) |
| `no_shared_bikes` | 574 | 65.2% | 32.6% | 0.0% | 2.3% | 34.8% | 34 / 13 (12.4%) | 34 / 1 (0.4%) |
| `tram_disruption` | 683 | 46.3% | 28.3% | 25.5% | 0.0% | 53.7% | 34 / 11 (10.5%) | 0 / 0 (N/A) |

![Modal Split Comparison Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

### Key Findings & Methodological Notes
- **Bidirectional service unlocks stranded demand:** Moving from `legacy_unidirectional` to `baseline` raised completed morning trips by **+5.9%** (629 → 666) and increased Bus L300 share by **+3.5 pp** (25.0% → 28.5%) and Tram T1 share by **+0.4 pp** (1.4% → 1.8%).
- **Higher frequency boosts multimodal throughput and relieves bus crowding:** Cutting headways from 10 to 5 minutes (`high_frequency`) produced the highest trip completion (**702 trips**, **56.7%** multimodal) while reducing peak Bus on-board load by **30%** (10 → 7 passengers).
- **Shared bikes drive accessibility and buffer transit:** Disabling shared bikes (`no_shared_bikes`) cut completed morning trips by **-13.8%** (666 → 574), pushing trips into walking (+17.9 pp) and raising peak Bus load to **13 passengers** (highest of all scenarios). Under `tram_disruption` (0 trams dispatched, 683 total trips vs. 666 in `baseline`), displaced trips shifted primarily to shared bikes (+3.1 pp / +25 trips), while Bus L300 recorded +3 trips (190 → 193, -0.2 pp share) and slightly higher peak load (10 → 11 pax) within single-run stochastic variation.
- **Limitations:** Tram T1 serves 5 stations along the northern edge of the Sidi Maârouf AOI, naturally bounding its intra-AOI share (~1.3–2.3%). Each scenario represents a single 3-hour morning run because `Mars.Life.Simulations 5.3.0` does not expose a config-level RNG seed in `Globals`; `casablanca-eval compare` natively supports multi-seed `seed_*` directories if upstream seeding is added later.

---

## Quickstart & Reproduction

### Prerequisites
- [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) (`net8.0`)
- [uv](https://docs.astral.sh/uv/) (manages Python 3.10+ and `analysis/` dependencies automatically)

### 1. Build & Run Unit Tests (.NET 8)
```powershell
dotnet build CasablancaThesis.sln -c Release
dotnet test SOHTests/SOHTests.csproj -c Release --no-build --filter "FullyQualifiedName~Tram|FullyQualifiedName~Train|FullyQualifiedName~Ferry"
```

### 2. Run Python Evaluation Tests
```powershell
uv run --directory analysis pytest -v
```

### 3. Reproduce All 5 Scenarios & Regenerate `results/`
```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_experiments.ps1
```

Or run a single scenario directly (from the build output directory so relative `resources/` paths resolve):
```powershell
dotnet build CasablancaBox/CasablancaBox.csproj -c Release
Push-Location CasablancaBox/bin/Release/net8.0
dotnet CasablancaBox.dll scenarios/config_baseline.json
Pop-Location
```

### Interactive Web Visualization (GitHub Pages & Local Preview)
- **Live site (once Pages is enabled on `main`):** https://yasssssssserrr.github.io/BachelorThesis/
- **Local preview:**
  ```powershell
  py -3 -m http.server --directory web 8080
  ```
  Then open `http://localhost:8080` to scrub `07:00–10:00` across all 5 verified runs, compare scenarios interactively, or drop your own local `*_trips.geojson` files directly in the browser.

### Visualization in kepler.gl
Load static layers from `CasablancaBox/resources/` together with the generated `Citizen_trips.geojson`, `BusDriver_trips.geojson`, and `TramDriver_trips.geojson` under `CasablancaBox/bin/Release/net8.0/results/<scenario>/` in [kepler.gl](https://kepler.gl/) for interactive temporal playback.

---

## Upstream Attribution & Contact

- **Upstream Framework:** `SOHModel/` and `SOHTests/` are derived from [MARS-Group-HAW/model-soh](https://github.com/MARS-Group-HAW/model-soh) (HAW Hamburg MARS Group, `CasablancaBox` branch, commit `a812e71cb409fea661312e82d2f24e737dd030f0`). See [NOTICE.md](NOTICE.md) for full provenance details.
- **Author:** Yasser Ibourk — ibourk2000@gmail.com
