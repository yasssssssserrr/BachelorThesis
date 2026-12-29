# CasablancaBox v5 — 8-Mode Authentic Casablanca Mobility Simulation (incl. Red Petits Taxis & White Grands Taxis)

An agent-based multimodal urban mobility simulation of **South-Central & Downtown Casablanca** (`Sidi Maârouf → Technopark → L'Oasis → Maârif → Abdelmoumen → Parc de la Ligue Arabe → Mers Sultan → Habous → Derb Sultan → Casa Voyageurs`, Morocco) built on **MARS 5.3.1 / SmartOpenHamburg (`SOHModel`, .NET 10)**, paired with a **6-scenario × 3-replication (18-run)** comparative & policy experiment suite, **2024 vs. 2030 Morocco Renewables CO₂e & operational energy accounting**, **8-mode empirical validation against the official Grand Casablanca PDU / Casa Transports / ONCF household survey (MAE = 0.99 pp!)**, an automated Python evaluation pipeline (`casablanca-eval`), and an **[interactive web visualization workspace](https://yasssssssserrr.github.io/BachelorThesis/)** (`web/`).

**1,000 simulated citizens** (plus a ready-to-run `5,000`-citizen crowding stress-test config `config_peak_5k.json`) execute morning-peak activity tours (`07:00–10:00`, 1-second resolution) across **8 authentic Casablanca transport modes**:
- **Walking** — pedestrians on the 30,181-node Casablanca sidewalk graph (`Walking`)
- **Private Car** — calibrated to official PDU share (`~13.5%` vs. PDU `14.5%`) across 80 real OSM parking hubs (`CarDriving` + `Walking`)
- **Petit Taxi (Red)** — **160 roaming red Dacia Logan cabs** (max 3 pax) seeded across **20 real Casablanca stands** (`Maârif Twin Center`, `Sidi Maârouf`, `Technopark`, `L'Oasis`, `Casa Voyageurs`, `Abdelmoumen`, `Derb Sultan`, `Mers Sultan`, `Habous`, `Lissasfa`), picking up & dropping off point-to-point via hardened `CarRentalLayer` + `ModalChoice.CarRentalDriving` (`11.1%` vs. PDU `10.3%`)
- **Grand Taxi (White)** — **5 fixed-corridor collective Dacia Lodgy lines (`GT1`–`GT5`, cap. 6 pax)** running every 3–5 min across South-Central & Downtown Casablanca boulevards via `BusLayer` + `ActiveBusKind = "GrandTaxi"` (`2.8%` baseline, surging **+50% to 4.2%** during Tramway outages!)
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

| Scenario | Reps | Trips | Walk | Car | Petit Taxi (Red) | Grand Taxi (White) | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Fleet (Bus/GT/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1618.7 ± 35.0 | 51.1% ± 3.9 | 15.6% ± 0.3 | 12.1% ± 1.0 | 0.2% ± 0.2 | 13.0% ± 1.8 | 2.6% ± 0.1 | 5.4% ± 1.6 | 0.0% ± 0.0 | 48.9% ± 3.9 | 17 / 140 / 17 / 0 |
| `baseline` | 3 | 1828.7 ± 41.4 | 45.0% ± 2.4 | 13.5% ± 0.8 | 11.1% ± 1.2 | 2.8% ± 0.5 | 16.9% ± 1.6 | 1.6% ± 0.3 | 7.8% ± 0.8 | 1.3% ± 0.6 | 55.0% ± 2.4 | 186 / 450 / 160 / 18 |
| `high_frequency` | 3 | 1828.0 ± 10.4 | 45.2% ± 1.3 | 16.0% ± 1.8 | 9.8% ± 2.0 | 2.9% ± 0.5 | 15.8% ± 1.9 | 1.7% ± 0.6 | 7.4% ± 1.1 | 1.2% ± 0.3 | 54.8% ± 1.3 | 314 / 590 / 280 / 34 |
| `low_emission_zone` | 3 | 1744.7 ± 24.2 | 50.0% ± 0.8 | 6.2% ± 0.8 | 9.5% ± 0.3 | 3.6% ± 0.5 | 18.6% ± 1.4 | 2.4% ± 0.4 | 8.4% ± 0.9 | 1.4% ± 0.4 | 50.0% ± 0.8 | 314 / 590 / 280 / 34 |
| `no_shared_bikes` | 3 | 1815.3 ± 34.2 | 45.9% ± 1.2 | 13.7% ± 1.0 | 11.4% ± 1.2 | 3.6% ± 0.8 | 17.8% ± 0.9 | 0.0% ± 0.0 | 6.2% ± 1.0 | 1.3% ± 0.2 | 54.1% ± 1.2 | 186 / 450 / 160 / 18 |
| `tram_disruption` | 3 | 1815.3 ± 50.6 | 46.5% ± 1.4 | 14.5% ± 1.7 | 11.7% ± 1.5 | 4.2% ± 0.5 | 19.6% ± 0.8 | 2.0% ± 0.7 | 0.0% ± 0.0 | 1.4% ± 0.3 | 53.5% ± 1.4 | 186 / 450 / 0 / 18 |

![Modal Split Comparison Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

### Operational CO₂e & Energy Accounting (`results/emissions_comparison.md`)

Comparing Morocco's **2024 ONEE grid** (`577 g CO₂e/kWh`: Tram `41 g/pkm`, ONCF TNR `28 g/pkm`) against **Morocco's 2030 52% Renewables target** (`300 g CO₂e/kWh`: Tram `21.3 g/pkm`, ONCF TNR `19.8 g/pkm`), **White Grand Taxi** (`48 g/pkm`, 6-seat Dacia Lodgy), **Diesel Bus/BRT** (`82 g/pkm`), **Red Petit Taxi** (`135 g/pkm`, Dacia Logan), and **Private Car** (`171 g/pkm`):

| Scenario | Total pkm | CO₂e 2024 (kg) | g CO₂e/pkm (2024) | g CO₂e/pkm (2030 52% RE) | Energy (kWh) | Car / Taxi / Bus / Rail CO₂e (kg) | Intensity vs. Legacy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 4058 | 367.0 ± 35.1 | 90.6 | 88.0 | 1386.0 | 155.4 / 94.6 / 94.8 / 22.2 | +0.0% |
| `baseline` | 5198 | 429.1 ± 20.8 | 82.6 | 79.1 | 1588.1 | 147.6 / 117.9 / 122.9 / 40.7 | **-8.8%** |
| `high_frequency` | 5200 | 432.0 ± 20.8 | 83.1 | 79.4 | 1593.4 | 167.7 / 101.0 / 119.1 / 44.1 | **-8.3%** |
| `low_emission_zone` | 5325 | 378.4 ± 17.0 | 71.2 | 67.5 | 1374.6 | 66.1 / 108.8 / 160.5 / 43.0 | **-21.4%** |
| `no_shared_bikes` | 5243 | 446.7 ± 14.3 | 85.2 | 82.4 | 1669.0 | 143.9 / 128.0 / 140.7 / 34.1 | -6.0% |
| `tram_disruption` | 5434 | 453.7 ± 34.5 | 83.4 | 83.0 | 1752.0 | 157.3 / 130.6 / 158.3 / 7.5 | -8.0% |

![CO2e Emissions and Carbon Intensity Comparison](results/emissions_comparison.png)

### Empirical Validation vs. Official PDU Grand Casablanca / Casa Transports / ONCF (`results/empirical_validation.md`)

Comparing 8-mode `baseline` shares against the official **Grand Casablanca PDU (*Enquête Ménages Déplacements*)** & Casa Transports 2024/2025 ranges achieves **MAE = 0.99 pp** across all 8 modes (**7/8 in range**, with White Grand Taxi at `2.8%` vs. `3.0%` lower bound and surging to `3.6–4.2%` under LEZ/outage policies):
- `Walking` **45.0%** (mid `45.5%`, `|err| 0.5 pp`), `Private Car` **13.5%** (PDU `14.5%`, `|err| 1.0 pp`), **`Petit Taxi (Red)` 11.1%** (PDU `10.3%`, `|err| 0.8 pp`), **`Grand Taxi (White)` 2.8%** (PDU `5.2%`), `Bus & BW1/BW2` **16.9%** (`16.0%`, `|err| 0.9 pp`), `Shared Bike` **1.6%**, `Casa Tramway T1–T4` **7.8%** (`8.0%`, `|err| 0.2 pp`), and `ONCF TNR` **1.3%** (`1.5%`, `|err| 0.2 pp`).

### Key Findings
- **Casablanca's Red & White Taxis exceed Private Cars (`13.9%` vs. `13.5%`):** Modeling 160 roaming Red Petits Taxis (`11.1%`) and 5 collective White Grand Taxi corridors (`2.8%`) reproduces Casablanca's real PDU modal balance (`MAE = 0.99 pp`), fixing the Private Car over-estimation of European-style 6-mode models.
- **Taxis as Casablanca's shock absorber (`tram_disruption`):** During a full Tramway `T1–T4` outage, **White Grands Taxis surge +50% (`2.8% → 4.2%`)** alongside Red Petits Taxis (`11.7%`) and Bus/BW (`19.6%`) — combined taxis reach **15.9%** of all trips.
- **Low-Emission Zone (`low_emission_zone`):** Restricting Private Cars (`13.5% → 6.2%`) shifts commuters into Tram `T1–T4` (`8.4%`), Bus/BW (`18.6%`), and low-carbon collective **White Grands Taxis (`3.6%`, +29% at `48 g/pkm`)**, slashing carbon intensity by **-21.4%** vs. legacy (`71.2 g/pkm`, and **`67.5 g/pkm`** under Morocco's 2030 52% renewables grid).
- **Full network expansion (`legacy_s1_minimal` → `baseline`):** Adding `T2–T4`, `BW1–BW2`, `ONCF TNR`, and `GT3–GT5` lifted completed morning trips by **+210.0** (`1618.7 → 1828.7`), expanded mobility served by **+28.1%** (`4,058 → 5,198 pkm`), and cut carbon intensity by **-8.8%** (`90.6 → 82.6 g CO₂e/pkm`).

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
