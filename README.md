# CasablancaBox v3 — Full 2025/2026 Casa Transports Multimodal Mobility Simulation (Bachelor Thesis)

An agent-based multimodal urban mobility simulation of **South-Central & Downtown Casablanca** (`Sidi Maârouf → Technopark → L'Oasis → Maârif → Abdelmoumen → Parc de la Ligue Arabe → Mers Sultan → Habous → Derb Sultan → Casa Voyageurs`, Morocco) built on **MARS 5.3.1 / SmartOpenHamburg (`SOHModel`, .NET 10)**, paired with a **5-scenario × 3-replication (15-run)** comparative experiment suite, **CO₂e & operational energy accounting**, **empirical validation against Casa Transports / PDU / ONCF benchmarks**, an automated Python evaluation pipeline (`casablanca-eval`), and an **[interactive web visualization workspace](https://yasssssssserrr.github.io/BachelorThesis/)** (`web/`).

**1,000 simulated citizens** execute morning-peak activity tours (`07:00–10:00`, 1-second resolution) across **6 transport modes** and the **complete 2025/2026 Casa Transports rapid transit network**:
- **Walking** — pedestrians on the 30,181-node Casablanca sidewalk graph (`Walking`)
- **Private Car** — 25% car ownership (`CapabilityDrivingWithProbability = 0.25`) across 80 real OSM parking hubs (`CarDriving` + `Walking`)
- **Casabusway BW1 & BW2 + Casabus (L300, L7, L9E)** — 2 BRT lines (`BW1` 13 stops, `BW2` 8 stops, cap. 140) + 3 Alsa bus lines (`L300/L7/L9E`, cap. 105) across 79 shared stops (`Bus` + `Walking`)
- **Shared Rental Bicycles** — 12 Casablanca bike-share hubs (`Anzahl = 12` bikes/hub, `CapabilityCyclingWithProbability = 0.20`, calibrated `15 km/h` + `60 s` unlock/docking overhead)
- **Tramway T1, T2, T3 & T4** — all 4 Casa Tramway lines (`T1` 22 stops, `T2` 21 stops, `T3` 11 stops, `T4` 8 stops; 57 unified stations) connected via **5 real multi-line interchanges** (`Abdelmoumen T1/T2`, `Mohamed Diouri T1/T3`, `Derb Sultan T2/T3`, `Derb Milan T2/T4`, `Place de la Victoire T3/T4`; Alstom Citadis cap. 256–600)
- **ONCF TNR Commuter Rail** — 5 heavy-rail stations (`Sidi Maârouf`, `Gare Ennassim`, `Facultés`, `Mers Sultan`, `Casa Voyageurs`) on a strictly disjoint heavy-rail graph (`Z2M-TNR` cap. 600)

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

| Scenario | Reps | Trips | Walk | Car | Bus/BW1/BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1601.3 ± 19.6 | 53.6% ± 1.2 | 19.0% ± 1.4 | 18.5% ± 2.1 | 2.7% ± 0.3 | 6.2% ± 0.1 | 0.0% ± 0.0 | 46.4% ± 1.3 | 17 / 17 / 0 |
| `baseline` | 3 | 1759.3 ± 42.2 | 48.7% ± 1.8 | 16.4% ± 0.3 | 22.6% ± 2.3 | 3.4% ± 0.9 | 8.3% ± 0.3 | 0.7% ± 0.5 | 51.3% ± 1.8 | 186 / 160 / 18 |
| `high_frequency` | 3 | 1738.7 ± 29.9 | 49.0% ± 2.1 | 16.9% ± 1.1 | 23.6% ± 1.0 | 3.0% ± 0.6 | 6.8% ± 1.7 | 0.8% ± 0.6 | 51.0% ± 2.1 | 314 / 280 / 34 |
| `no_shared_bikes` | 3 | 1730.7 ± 33.5 | 51.1% ± 2.0 | 17.5% ± 0.6 | 21.9% ± 1.7 | 0.0% ± 0.0 | 8.0% ± 1.0 | 1.5% ± 0.5 | 48.9% ± 2.0 | 186 / 160 / 18 |
| `tram_disruption` | 3 | 1680.3 ± 25.1 | 52.5% ± 2.3 | 18.6% ± 2.7 | 24.5% ± 1.4 | 2.9% ± 0.7 | 0.0% ± 0.0 | 1.4% ± 0.3 | 47.5% ± 2.3 | 186 / 0 / 18 |

![Modal Split Comparison Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

### Operational CO₂e & Energy Accounting (`results/emissions_comparison.md`)

Using Morocco's ONEE electricity grid intensity (`577 g CO₂e/kWh`, Ember 2024) for electrified Tramway `T1–T4` (`41 g/pkm`), ONCF's renewable-blended rail traction (`28 g/pkm`), urban diesel bus/BRT (`82 g/pkm`), and private car (`171 g/pkm`):

| Scenario | Total pkm | Total CO₂e (kg) | g CO₂e / trip | g CO₂e / pkm | Energy (kWh) | Car / Bus / Rail CO₂e (kg) | Intensity vs. Legacy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3799 | 314.6 ± 12.5 | 196.5 | 82.8 | 1170.7 | 168.0 / 121.5 / 25.2 | +0.0% |
| `baseline` | 4613 | 360.6 ± 32.1 | 204.8 | 78.2 | 1317.6 | 163.2 / 158.5 / 38.9 | **-5.6%** |
| `high_frequency` | 4864 | 382.6 ± 40.4 | 219.8 | 78.6 | 1400.2 | 169.4 / 172.9 / 40.3 | **-5.1%** |
| `no_shared_bikes` | 4662 | 374.9 ± 34.6 | 216.4 | 80.7 | 1357.3 | 173.0 / 153.7 / 48.3 | -2.5% |
| `tram_disruption` | 4192 | 353.3 ± 34.2 | 210.1 | 84.1 | 1361.0 | 185.7 / 159.9 / 7.7 | **+1.6%** |

![CO2e Emissions and Carbon Intensity Comparison](results/emissions_comparison.png)

### Empirical Validation vs. Casa Transports / PDU / ONCF (`results/empirical_validation.md`)

Comparing simulated `baseline` shares against published PDU Grand Casablanca & Casa Transports 2024/2025 corridor ranges yields **MAE = 3.03 pp** with **100% of public transit modes (`Bus/BW1/BW2`, `Tram T1–T4`, `ONCF TNR`) and `Shared Bike` within range** (`Tram T1–T4` = `8.3%` vs. `8.0%` midpoint, `|error| = 0.3 pp`).

### Key Findings
- **Full 4-line Tramway (`T1–T4`) + 2-line Busway (`BW1–BW2`) expansion (`legacy_s1_minimal` → `baseline`):** Adding `T2/T3/T4` (5 interchanges), `BW1/BW2`, `L7/L9E`, and 5-station `ONCF TNR` increased morning trips by **+158.0** (`1601.3 → 1759.3`), expanded mobility served by **+21.4%** (`3,799 → 4,613 pkm`), cut Private Car share by **-2.6 pp** (`19.0% → 16.4%`), raised Tram share to **8.3%** (`+2.1 pp`) and Bus/BRT to **22.6%** (`+4.1 pp`), and reduced carbon intensity by **-5.6%** (`82.8 → 78.2 g CO₂e/pkm`).
- **Electrified rail outage (`tram_disruption`):** Removing `T1–T4` pushed displaced riders into Private Cars (**+2.2 pp**, raising car CO₂e by **+13.8%** from `163.2 → 185.7 kg`), Bus/BRT (**+1.9 pp** to `24.5%`), and **ONCF TNR** (doubling from `0.7%` to **1.4%**), driving carbon intensity to its worst level across all scenarios (**84.1 g CO₂e/pkm**).
- **Shared bike removal (`no_shared_bikes`):** Disabling the 12 bike-share hubs shifted riders into Walking (`+2.4 pp`), Private Car (`+1.1 pp`), and ONCF TNR (`+0.8 pp`), lifting carbon intensity from `78.2` to `80.7 g CO₂e/pkm`.
- **Methodological note on RNG seeding:** Binary inspection of `Mars.Life.Simulations 5.3.1` confirms no public RNG seed setter is exposed in `Globals` or `RandomHelper`; therefore each scenario is evaluated across 3 independent stochastic replications (`mean ± SD`, `95% CI`, and ready-to-paste LaTeX in `results/scenario_comparison.tex`).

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
