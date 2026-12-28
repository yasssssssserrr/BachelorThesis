# CasablancaBox v4 — Calibrated 2025/2026 Casablanca Multimodal Mobility & Policy Simulation (Bachelor Thesis)

An agent-based multimodal urban mobility simulation of **South-Central & Downtown Casablanca** (`Sidi Maârouf → Technopark → L'Oasis → Maârif → Abdelmoumen → Parc de la Ligue Arabe → Mers Sultan → Habous → Derb Sultan → Casa Voyageurs`, Morocco) built on **MARS 5.3.1 / SmartOpenHamburg (`SOHModel`, .NET 10)**, paired with a **6-scenario × 3-replication (18-run)** comparative & policy experiment suite, **2024 vs. 2030 Morocco Renewables CO₂e & operational energy accounting**, **6/6 empirical validation against Casa Transports / PDU / ONCF benchmarks (MAE = 1.79 pp)**, an automated Python evaluation pipeline (`casablanca-eval`), and an **[interactive web visualization workspace](https://yasssssssserrr.github.io/BachelorThesis/)** (`web/`).

**1,000 simulated citizens** (plus a ready-to-run `5,000`-citizen crowding stress-test config `config_peak_5k.json`) execute morning-peak activity tours (`07:00–10:00`, 1-second resolution) across **6 transport modes** and the **complete 2025/2026 Casa Transports rapid transit network**:
- **Walking** — pedestrians on the 30,181-node Casablanca sidewalk graph (`Walking`)
- **Private Car** — calibrated 30% car access (`CapabilityDrivingWithProbability = 0.30`) across 80 real OSM parking hubs (`CarDriving` + `Walking`)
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

## Comparative Experiment Suite & Verified Results (6 Scenarios × 3 Replications)

All six scenarios simulate **1,000 citizens** over the **3-hour morning peak** (`2025-01-01 07:00:00` → `10:00:00`, `deltaT = 1s`) across **3 stochastic replications** (`seed_1..seed_3`, 18 runs total; calibrated `CapabilityDrivingWithProbability = 0.30`, reduced to `0.12` under the Low-Emission Zone policy):

| Scenario | Config | Policy / Experimental Condition |
| --- | --- | --- |
| `legacy_s1_minimal` | `CasablancaBox/scenarios/config_legacy_s1_minimal.json` | Minimal v1-style unidirectional T1 + L300 only (no T2–T4, no BW1/BW2, no ONCF TNR) |
| `baseline` | `CasablancaBox/scenarios/config_baseline.json` | Full 2025/2026 network: T1–T4 (8–10m), ONCF TNR (20m), BW1/BW2 (8m), L300/L7/L9E (10–12m), 30% car access, 12 bike hubs |
| `high_frequency` | `CasablancaBox/scenarios/config_high_frequency.json` | Peak headway intensification: T1–T4 (5m), BW1/BW2 (5m), buses (6m), ONCF TNR (10m) |
| `low_emission_zone` | `CasablancaBox/scenarios/config_low_emission_zone.json` | Car-restraint Low-Emission Zone (`12%` car access) paired with high-frequency transit supply |
| `no_shared_bikes` | `CasablancaBox/scenarios/config_no_shared_bikes.json` | Full baseline transit + private cars with `CapabilityCycling = false` |
| `tram_disruption` | `CasablancaBox/scenarios/config_tram_disruption.json` | Complete Tramway T1–T4 outage (`tram_schedule_empty.csv`, `CapabilityTram = false`) |

*(A 5,000-citizen peak crowding stress-test configuration is also included at `CasablancaBox/scenarios/config_peak_5k.json`.)*

### Empirical Comparison (`results/scenario_comparison.md`)

| Scenario | Reps | Trips | Walk | Car | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1669.3 ± 6.8 | 51.4% ± 1.1 | 23.4% ± 2.1 | 17.8% ± 1.2 | 1.9% ± 0.3 | 5.6% ± 0.5 | 0.0% ± 0.0 | 48.6% ± 1.1 | 17 / 17 / 0 |
| `baseline` | 3 | 1803.7 ± 65.8 | 47.4% ± 3.6 | 22.0% ± 1.1 | 19.7% ± 2.9 | 2.3% ± 0.7 | 7.6% ± 0.3 | 1.0% ± 0.3 | 52.6% ± 3.6 | 186 / 160 / 18 |
| `high_frequency` | 3 | 1814.0 ± 40.0 | 45.3% ± 0.4 | 20.7% ± 1.9 | 24.0% ± 0.5 | 2.1% ± 0.3 | 6.3% ± 1.3 | 1.7% ± 0.2 | 54.7% ± 0.4 | 314 / 280 / 34 |
| `low_emission_zone` | 3 | 1689.3 ± 26.4 | 52.5% ± 0.5 | 8.9% ± 1.4 | 24.6% ± 1.4 | 3.3% ± 1.2 | 9.3% ± 1.0 | 1.4% ± 0.9 | 47.5% ± 0.5 | 314 / 280 / 34 |
| `no_shared_bikes` | 3 | 1751.3 ± 63.1 | 49.1% ± 2.9 | 21.4% ± 0.7 | 22.6% ± 1.7 | 0.0% ± 0.0 | 5.6% ± 1.2 | 1.3% ± 0.2 | 50.9% ± 2.8 | 186 / 160 / 18 |
| `tram_disruption` | 3 | 1726.7 ± 11.0 | 50.0% ± 1.8 | 24.1% ± 2.5 | 22.2% ± 1.4 | 2.6% ± 1.0 | 0.0% ± 0.0 | 1.2% ± 0.3 | 50.0% ± 1.9 | 186 / 0 / 18 |

![Modal Split Comparison Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

### Operational CO₂e & Energy Accounting (`results/emissions_comparison.md`)

Comparing Morocco's **2024 ONEE grid** (`577 g CO₂e/kWh`, Ember 2024: Tram `41 g/pkm`, ONCF TNR `28 g/pkm`) against **Morocco's 2030 52% Renewables target** (`300 g CO₂e/kWh`: Tram `21.3 g/pkm`, ONCF TNR `19.8 g/pkm`), urban diesel bus/BRT (`82 g/pkm`), and private car (`171 g/pkm`):

| Scenario | Total pkm | CO₂e 2024 (kg) | g CO₂e/pkm (2024) | g CO₂e/pkm (2030 52% RE) | Energy (kWh) | Car / Bus / Rail CO₂e (kg) | Intensity vs. Legacy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 4006 | 362.0 ± 9.9 | 90.4 | 87.5 | 1362.5 | 216.0 / 122.4 / 23.6 | +0.0% |
| `baseline` | 4757 | 410.4 ± 39.8 | 86.2 | 82.3 | 1514.9 | 228.8 / 140.1 / 41.5 | **-4.7%** |
| `high_frequency` | 4921 | 409.6 ± 10.7 | 83.2 | 80.1 | 1521.3 | 203.9 / 170.0 / 35.6 | **-8.0%** |
| `low_emission_zone` | 4374 | 288.6 ± 3.5 | 66.1 | 60.9 | 1009.5 | 87.2 / 151.4 / 49.9 | **-26.9%** |
| `no_shared_bikes` | 4585 | 418.1 ± 68.3 | 90.8 | 87.9 | 1569.2 | 237.3 / 150.4 / 30.5 | +0.4% |
| `tram_disruption` | 4571 | 402.4 ± 31.4 | 88.1 | 87.7 | 1559.6 | 245.0 / 150.5 / 6.8 | -2.5% |

![CO2e Emissions and Carbon Intensity Comparison](results/emissions_comparison.png)

### Empirical Validation vs. Casa Transports / PDU / ONCF (`results/empirical_validation.md`)

Comparing calibrated `baseline` shares against published PDU Grand Casablanca & Casa Transports 2024/2025 corridor ranges achieves **6 / 6 modes within empirical range** with **MAE = 1.79 pp**:
- `Walking` **47.4%** (range `38–48%`), `Private Car` **22.0%** (`18–28%`, `|err| = 1.0 pp`), `Bus & BW1/BW2` **19.7%** (`16–25%`, `|err| = 0.8 pp`), `Shared Bike` **2.3%** (`0–12%`), `Casa Tramway T1–T4` **7.6%** (`4–12%`, `|err| = 0.4 pp`), and `ONCF TNR` **1.0%** (`0.4–3.5%`, `|err| = 0.5 pp`).

### Key Findings
- **Full 4-line Tramway (`T1–T4`) + 2-line Busway (`BW1–BW2`) expansion (`legacy_s1_minimal` → `baseline`):** Increased morning trips by **+134.4** (`1669.3 → 1803.7`), expanded mobility served by **+18.7%** (`4,006 → 4,757 pkm`), cut Private Car share by **-1.4 pp** (`23.4% → 22.0%`), lifted Tram share to **7.6%** and Bus/BRT to **19.7%**, and cut carbon intensity by **-4.7%** (`90.4 → 86.2 g CO₂e/pkm`; `82.3 g/pkm` under 2030 52% renewables).
- **Peak frequency intensification (`high_frequency`):** Cut Private Car share further to **20.7%**, raised Bus/BRT to **24.0%** and ONCF TNR to **1.7%**, and reduced carbon intensity by **-8.0%** vs. legacy (`83.2 g CO₂e/pkm`).
- **Low-Emission Zone (`low_emission_zone`):** Combining car restraint (`12%` car access) with peak rapid transit cut Private Car share to **8.9%**, lifted Tram `T1–T4` to **9.3%** and Bus/BRT to **24.6%**, slashed total CO₂e by **-29.7%** vs. baseline (`410.4 → 288.6 kg`), and cut carbon intensity by **-26.9%** vs. legacy (`66.1 g CO₂e/pkm`, dropping to **60.9 g/pkm** under Morocco's 2030 52% renewables grid).
- **Electrified rail outage (`tram_disruption`):** Removing `T1–T4` pushed displaced riders into Private Cars (`24.1%`, raising car CO₂e to **245.0 kg**) and Bus/BRT (`22.2%`), erasing rail decarbonization gains (`88.1 g CO₂e/pkm`).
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
