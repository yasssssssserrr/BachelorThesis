# CasablancaBox v2 — South-Central Casablanca Corridor Mobility Simulation (Bachelor Thesis)

An agent-based multimodal urban mobility simulation of the **South-Central Casablanca Corridor** (`Sidi Maârouf → Technopark → L'Oasis → Maârif → Abdelmoumen`, Morocco) built on **MARS 5.3.1 / SmartOpenHamburg (`SOHModel`, .NET 10)**, paired with a **5-scenario × 3-replication (15-run)** comparative experiment suite, an automated Python evaluation pipeline (`casablanca-eval`), and an **[interactive web visualization workspace](https://yasssssssserrr.github.io/BachelorThesis/)** (`web/`).

**1,000 simulated citizens** execute morning-peak activity tours (`07:00–10:00`, 1-second resolution) across **6 transport modes**:
- **Walking** — pedestrians on the 22,366-node South-Central Casablanca sidewalk graph (`Walking`)
- **Private Car** — 25% car ownership (`CapabilityDrivingWithProbability = 0.25`) across 80 real OSM parking hubs (`CarDriving` + `Walking`)
- **Casabusway BW1 & Casabus (L300, L7, L9E)** — 4 real Alsa/Casabusway lines (`BW1` cap. 140, `L300/L7/L9E` cap. 105) across 61 shared bus stops (`Bus` + `Walking`)
- **Shared Rental Bicycles** — 12 Casablanca bike-share hubs (`Anzahl = 12` bikes/hub, `CapabilityCyclingWithProbability = 0.20`, calibrated `15 km/h` + `60 s` unlock/docking overhead)
- **Tramway T1 & T2** — 13 `T1` stops + 17 `T2` stops sharing the **Abdelmoumen** interchange (`T1 ↔ T2` live transfers, Alstom Citadis 302 cap. 256)
- **ONCF TNR Commuter Rail** — 4 heavy-rail stations (`Sidi Maârouf`, `Gare Ennassim`, `Facultés`, `Mers Sultan`) on a strictly disjoint heavy-rail graph (`Z2M-TNR` cap. 600)

> **MARS Modality Taxonomy Note:** `Mars.Life.Simulations 5.3.1` emits `ModalChoice.Train` for both Tramway (`T1/T2`) and ONCF heavy rail (`TNR`). `SOHModel` in this repository provides **non-breaking `Train` / `Tram` coexistence** via `IRailCapabilityAware`, calibrated transit travel-time estimation, and `MultiCapableAgent.ActiveRailKind` (`"Tram" | "Train" | ""`) so downstream analysis and visualization disambiguate all 6 modes cleanly.

---

## Area of Interest — South-Central Casablanca Corridor

![Sidi Maârouf & Corridor Overview](assets/sidi_maarouf.png)

---

## System Architecture

```mermaid
flowchart LR
    OSM["OSM Overpass Extractor\nbuild_corridor_v2.py\n(Walk, Drive, T1+T2, ONCF TNR,\nBW1+L300+L7+L9E, Parking, 12 Bike Hubs)"] --> SOH["SOHModel (.NET 10 / MARS 5.3.1)\nTrain/Tram Coexistence + ActiveRailKind\nCalibrated Transit ExpectedTravelTime"]
    SOH --> BOX["CasablancaBox Runner\n5 Scenarios × 3 Seeds (15 Runs)\n1,000 Citizens, 07:00–10:00, 1s Ticks"]
    BOX --> RAW["Trip Trajectories\nCitizen / BusDriver / TramDriver / TrainDriver\n(.geojson)"]
    RAW --> EVAL["analysis/ (casablanca-eval)\n6-Mode Streaming Loader\nMulti-Seed Mean ± SD & Web Export"]
    EVAL --> OUT["results/ & web/data/\nSummary Tables, Charts & ≤6 MB\nStrict-JSON Playback Bundles"]
```

---

## Repository Layout

```text
BachelorThesis/
├── CasablancaThesis.sln         # Pruned .NET 10 solution (SOHModel + CasablancaBox + SOHTests)
├── SOHModel/                    # Hardened SOH simulation model (Train/Tram coexistence, ActiveRailKind, routing fixes)
├── CasablancaBox/               # Entry point (--output-dir), corridor v2 resources/, 5 scenario configs, Overpass script
├── SOHTests/                    # Upstream + regression xUnit tests (325+ passing on net10.0)
├── analysis/                    # CLI Python evaluation, comparison & web-export package (`casablanca-eval`) + pytest
├── scripts/
│   └── run_experiments.ps1      # One-command build, 5×3 parallel/resumable runner, evaluation & web export
├── results/                     # Verified 5×3 CSV/JSON/Markdown summaries (mean ± SD) & publication charts
├── web/                         # Static GitHub Pages workspace (6 modes, line chips, heatmap, dual-canvas compare, BibTeX)
├── docs/superpowers/specs/      # Approved Corridor v2 design specification
├── NOTICE.md                    # Upstream provenance & attribution (MARS-Group-HAW/model-soh)
└── .github/workflows/           # CI (.NET 10 + pytest + Node web checks) & GitHub Pages deployment
```

---

## Key Engineering Highlights (v1 → Corridor v2)

1. **Runtime parity with upstream `MARS-Group-HAW/model-soh@master`:** Upgraded all projects, CI, and scripts to **`.NET 10` (`net10.0`)** and **`Mars.Life.Simulations 5.3.1`**, with all 325+ `SOHTests` passing.
2. **Simultaneous Multi-Line Rail (`T1/T2` + `ONCF TNR`) & Calibrated Routing (`SOHModel`):**
   - Added `MultiCapableAgent.ActiveRailKind` (`"Tram" | "Train" | ""`), `Citizen.CapabilityCyclingWithProbability`, `TrainDriver.PassengerAmount` + `lock (Environment)`, `TrainSteeringHandle` `tripTime <= 0` guard, `TrainStation`/`TramStation.Find` null guards, and `Vehicle._passengersLock` thread-safety synchronization.
   - Calibrated `MultimodalRouteCommons.ExpectedTravelTime` with realistic urban transit & bike-share speeds and overheads (`CyclingRentalBike` 15 km/h + 60s docking, `Bus` 18 km/h + 180s, `Tram` 20 km/h + 180s, `Train` 50 km/h + 240s, `Ferry` 18 km/h + 240s).
   - Hardened `WalkingDrivingMultimodalRoute` and `WalkingBusDrivingMultimodalRoute` snapping on separated walk/drive graphs without breaking upstream `MultimodalRouteFinderTests`.
3. **Real Overpass OSM Corridor Datasets (`build_corridor_v2.py`):** Extracted verified South-Central Casablanca corridor layers (`[-7.685, -7.600] × [33.495, 33.582]`): Tramway `T1` (13 stops) + `T2` (17 stops) unified at the **Abdelmoumen** interchange (`id=92999`, verified live 2-leg transfer in `CasablancaMultiLineRailTests`), strictly disjoint ONCF `TNR` heavy rail (4 stations), Casabusway `BW1` + Casabus `L300`/`L7`/`L9E` (61 shared stops), 80 OSM parking hubs, and 12 shared-bike hubs.
4. **6-Mode Multi-Seed Evaluation (`analysis/`):** `casablanca-eval` streams 450 MB+ GeoJSON outputs directly, resolves all 6 modes (with backward-compatible v1 fallback), computes line-specific capacities and multi-seed `mean ± SD`, and exports strict-JSON browser bundles under 6 MB (`5,850.8 KB`).
5. **Interactive Web Workspace (`web/`):** Zero-CDN static app with 6-mode filtering, clickable transit line chips (`T1`, `T2`, `BW1`, `L300`, `L7`, `L9E`, `TNR`), offscreen **Spatial Demand / Corridor Heatmap**, synchronized **Side-by-Side Scenario Compare** dual canvas with live delta bar, `± SD` comparison table, client-side Web Worker GeoJSON import, and copyable BibTeX citation.

---

## Comparative Experiment Suite & Verified Results (5 Scenarios × 3 Replications)

All five scenarios simulate **1,000 citizens** over the **3-hour morning peak** (`2025-01-01 07:00:00` → `10:00:00`, `deltaT = 1s`) across **3 stochastic replications** (`seed_1..seed_3`, 15 runs total):

| Scenario | Config | Policy / Experimental Condition |
| --- | --- | --- |
| `legacy_s1_minimal` | `CasablancaBox/scenarios/config_legacy_s1_minimal.json` | Minimal v1-style unidirectional T1 + L300 only (no T2, no BW1, no ONCF TNR) |
| `baseline` | `CasablancaBox/scenarios/config_baseline.json` | Full 2025 corridor: T1+T2 (8–10m), ONCF TNR (20m), BW1 (8m), L300/L7/L9E (10–15m), 25% cars, 12 bike hubs |
| `high_frequency` | `CasablancaBox/scenarios/config_high_frequency.json` | Peak headway intensification: T1/T2 (4–5m), BW1 (4m), buses (6–8m), ONCF TNR (10m) |
| `no_shared_bikes` | `CasablancaBox/scenarios/config_no_shared_bikes.json` | Full baseline transit + private cars with `CapabilityCycling = false` |
| `tram_disruption` | `CasablancaBox/scenarios/config_tram_disruption.json` | Complete Tramway T1+T2 outage (`tram_schedule_empty.csv`, `CapabilityTram = false`) |

### Empirical Comparison (`results/scenario_comparison.md`)

| Scenario | Reps | Trips | Walk | Car | Bus/BW1 | Bike | Tram T1/T2 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1761.7 ± 26.8 | 45.4% ± 1.4 | 26.2% ± 2.7 | 14.8% ± 2.3 | 10.3% ± 0.2 | 3.3% ± 1.6 | 0.0% ± 0.0 | 54.6% ± 1.4 | 17 / 17 / 0 |
| `baseline` | 3 | 1878.3 ± 10.7 | 42.1% ± 0.8 | 23.3% ± 3.4 | 19.4% ± 2.9 | 10.0% ± 0.3 | 4.8% ± 1.0 | 0.5% ± 0.2 | 57.9% ± 0.8 | 140 / 92 / 18 |
| `high_frequency` | 3 | 1883.0 ± 6.2 | 42.5% ± 0.2 | 21.3% ± 0.5 | 20.8% ± 1.0 | 10.1% ± 0.8 | 4.8% ± 0.9 | 0.5% ± 0.2 | 57.5% ± 0.2 | 244 / 140 / 34 |
| `no_shared_bikes` | 3 | 1796.0 ± 43.3 | 46.0% ± 3.4 | 25.5% ± 1.5 | 20.9% ± 1.2 | 0.0% ± 0.0 | 6.3% ± 0.9 | 1.3% ± 0.6 | 54.0% ± 3.4 | 140 / 92 / 18 |
| `tram_disruption` | 3 | 1848.7 ± 41.9 | 43.6% ± 1.7 | 23.0% ± 1.9 | 21.0% ± 0.6 | 11.0% ± 0.6 | 0.0% ± 0.0 | 1.4% ± 0.5 | 56.4% ± 1.7 | 140 / 0 / 18 |

![Modal Split Comparison Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

### Key Findings
- **Realistic Casablanca modal split & distance stratification (`baseline`):** Calibrating bike-share adoption (`20%` membership, `15 km/h` + `60 s` docking) produces a realistic corridor split: **42.1% Walking** (mean `0.57 km`), **23.3% Private Car** (`3.06 km`), **19.4% Bus/BW1** (`4.17 km`), **10.0% Shared Bike** (`4.40 km`), **4.8% Tram T1/T2** (`2.77 km`, including live `T1 ↔ T2` Abdelmoumen transfers), and **0.5% ONCF TNR** (`5.14 km`, longest corridor trips).
- **Multi-line corridor expansion (`legacy_s1_minimal` → `baseline`):** Adding bidirectional `T1+T2`, `ONCF TNR`, `BW1`, and `L7`/`L9E` increased completed morning trips by **+116.6** (`1761.7 → 1878.3`), cut Private Car share by **-2.9 pp** (`26.2% → 23.3%`), and lifted Bus/BW1 (**+4.6 pp**), Tram (**+1.5 pp**), and ONCF TNR (**+0.5 pp**).
- **Peak frequency intensification (`high_frequency`):** Halving transit headways achieved the highest trip completion (**1,883.0 ± 6.2**), cut Private Car share another **-2.0 pp** (`23.3% → 21.3%`, `-4.9 pp` vs. legacy), and lifted Bus/BW1 to **20.8%**.
- **Shared bike removal (`no_shared_bikes`):** Disabling the 12 bike-share hubs reduced completed trips by **-4.4%** (`1878.3 → 1796.0`), shifting trips into Walking (**+3.9 pp**), Private Car (**+2.2 pp**), Bus/BW1 (**+1.5 pp**), Tram (**+1.5 pp** to `6.3%`), and ONCF TNR (**+0.8 pp** to `1.3%`).
- **Tramway T1+T2 outage (`tram_disruption`):** Under 0-tram service, riders shifted strongly onto **ONCF TNR** (nearly tripling from `0.5%` to **1.4%**, `+0.9 pp`), **Bus/BW1** (`+1.6 pp` to **21.0%**), Walking (`+1.5 pp`), and Shared Bikes (`+1.0 pp`), demonstrating multi-layer public transit resilience.
- **Methodological note on RNG seeding:** Binary inspection of `Mars.Life.Simulations 5.3.1` confirms no public RNG seed setter is exposed in `Globals` or `RandomHelper`; therefore each scenario is evaluated across 3 independent stochastic replications (`mean ± SD` and `95% CI`).

---

## Quickstart & Reproduction

### Prerequisites
- [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0) (`net10.0`)
- [uv](https://docs.astral.sh/uv/) (manages Python 3.12 and `analysis/` dependencies)
- [Node.js 20+](https://nodejs.org/) (for `web/tests/` verification)

### 1. Build & Run Unit Tests (.NET 10)
```powershell
dotnet build CasablancaThesis.sln -c Release
dotnet test SOHTests/SOHTests.csproj -c Release --no-build
```

### 2. Run Python & Web Verification Tests
```powershell
uv run --directory analysis pytest -v
node --test web/tests/verify-data.mjs web/tests/verify-decoder.mjs
```

### 3. Reproduce All 5 Scenarios × 3 Replications & Regenerate `results/` + `web/data/`
```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_experiments.ps1 -Replications 3 -MaxParallel 3
```
*(Add `-Resume` to skip already-completed `seed_*` runs.)*

### 4. Interactive Web Visualization (GitHub Pages & Local Preview)
- **Live site:** https://yasssssssserrr.github.io/BachelorThesis/
- **Local preview:**
  ```powershell
  py -3 -m http.server --directory web 8080
  ```

---

## Citation

```bibtex
@thesis{ibourk2026casablancabox,
  author  = {Ibourk, Yasser},
  title   = {CasablancaBox v2: Multi-Modal Agent-Based Mobility Simulation of the South-Central Casablanca Corridor},
  school  = {HAW Hamburg},
  year    = {2026},
  url     = {https://github.com/yasssssssserrr/BachelorThesis}
}
```

## Upstream Attribution & Contact

- **Upstream Framework:** `SOHModel/` and `SOHTests/` are derived from [MARS-Group-HAW/model-soh](https://github.com/MARS-Group-HAW/model-soh) (HAW Hamburg MARS Group, `CasablancaBox` branch, commit `a812e71cb409fea661312e82d2f24e737dd030f0`). See [NOTICE.md](NOTICE.md) for full provenance details.
- **Author:** Yasser Ibourk — ibourk2000@gmail.com
