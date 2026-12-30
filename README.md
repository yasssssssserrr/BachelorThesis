<p align="center">
  <img src="assets/logo.png" alt="CasablancaBox Logo" width="136" />
</p>

<h1 align="center">CasablancaBox</h1>

<p align="center">
  <strong>Agent-Based 8-Mode Urban Mobility Simulation &amp; Policy Lab for Casablanca, Morocco</strong><br />
  Built on <strong>MARS 5.3.1 / SmartOpenHamburg (<code>SOHModel</code>, .NET 10)</strong> · Empirical PDU Fit <strong>MAE = 0.99 pp</strong>
</p>

<p align="center">
  <a href="https://github.com/yasssssssserrr/BachelorThesis/actions/workflows/ci.yml"><img src="https://github.com/yasssssssserrr/BachelorThesis/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://yasssssssserrr.github.io/BachelorThesis/"><img src="https://img.shields.io/badge/Live%20Workspace-GitHub%20Pages-0D9488?style=flat&logo=githubpages&logoColor=white" alt="Live Workspace" /></a>
  <img src="https://img.shields.io/badge/.NET-10.0-512BD4?style=flat&logo=dotnet&logoColor=white" alt=".NET 10" />
  <img src="https://img.shields.io/badge/Python-3.12%20%7C%20uv-3776AB?style=flat&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/Modes-8%20Authentic%20Casablanca-DC2626?style=flat" alt="8 Modes" />
  <img src="https://img.shields.io/badge/Bachelor%20Thesis-HAW%20Hamburg%202024-1E293B?style=flat" alt="Bachelor Thesis 2024" />
</p>

<p align="center">
  <a href="https://yasssssssserrr.github.io/BachelorThesis/"><strong>Explore Live Interactive Map →</strong></a>
  &nbsp;·&nbsp;
  <a href="#empirical-comparison-6-scenarios--3-replications">Results</a>
  &nbsp;·&nbsp;
  <a href="#co2e--energy-accounting-2024-vs-2030-renewables">CO₂e Accounting</a>
  &nbsp;·&nbsp;
  <a href="#empirical-validation-official-pdu-grand-casablanca">Validation</a>
  &nbsp;·&nbsp;
  <a href="#quickstart--reproduction">Quickstart</a>
</p>

---

## Overview

**CasablancaBox** is a self-contained, reproducible agent-based multimodal urban mobility simulation of **South-Central & Downtown Casablanca** (`Sidi Maârouf → Technopark → L'Oasis → Maârif → Abdelmoumen → Parc de la Ligue Arabe → Mers Sultan → Habous → Derb Sultan → Casa Voyageurs`, `[-7.685, -7.580] × [33.495, 33.595]`).

Originally developed as a **2024 Bachelor Thesis at HAW Hamburg** on top of the MARS Group's SmartOpenHamburg (`SOHModel`) framework and hardened into a full reproducible research suite, **1,000 simulated citizens** (plus a `5,000`-citizen peak crowding config) execute morning-peak activity tours (`07:00–10:00`, `1 s` ticks) across **8 authentic Casablanca transport modes**:

| Mode | Representation in `SOHModel` | Real-World Casablanca Fleet & Network |
| :--- | :--- | :--- |
| **Walking** | `Walking` on 30,181-node OSM sidewalk graph | Urban pedestrian trips across 10+ corridor districts |
| **Private Car** | `CarDriving` + `CarParkingLayer` | 80 real OSM parking hubs, calibrated to official PDU share (`13.5%` vs. `14.5%`) |
| **Petit Taxi (Red)** | `CarRentalDriving` + hardened `CarRentalLayer` | **160 roaming red Dacia Logan cabs** (max 3 pax) seeded across 20 real stands (`11.1%` vs. PDU `10.3%`) |
| **Grand Taxi (White)** | `BusLayer` + `ActiveBusKind = "GrandTaxi"` | **5 collective arterial corridors (`GT1–GT5`)**, 6-seat Dacia Lodgy (`48 g CO₂e/pkm`), 3–5 min headway |
| **Bus & Casabusway** | `BusLayer` (`EvoBus` 105 / `Busway` 140) | **Casabusway `BW1` (13) & `BW2` (8)** + **Casabus `L300`, `L7`, `L9E`** across 96 shared stops |
| **Shared Bike** | `CyclingRentalBike` + `BicycleRentalLayer` | 12 Casablanca bike-share hubs (`12` bikes/hub, `15 km/h` + `60 s` dock overhead) |
| **Casa Tramway** | `TramLayer` + `ActiveRailKind = "Tram"` | All **4 lines (`T1` 22, `T2` 21, `T3` 11, `T4` 8 stops; 57 stations)** connected at **5 multi-line interchanges** |
| **ONCF TNR Rail** | `TrainLayer` + `ActiveRailKind = "Train"` | **5 heavy-rail stations** (`Sidi Maârouf` → `Casa Voyageurs`, `Z2M-TNR` cap. 600) on a strictly disjoint graph |

---

## Study Area & 8-Mode Network Topology

![CasablancaBox 8-Mode Network Map](assets/casablanca_network_map.png)

---

## System Architecture

```mermaid
flowchart LR
    OSM["OSM & Taxi Builders\nbuild_corridor_v2.py\nbuild_taxis_casablanca.py"] --> SOH["SOHModel (.NET 10 / MARS 5.3.1)\nTrain/Tram & Bus/GrandTaxi Disambiguation\nReusable Roaming Red Petits Taxis"]
    SOH --> BOX["CasablancaBox Runner\n6 Scenarios × 3 Seeds (18 Runs)\n1,000 Citizens · 07:00–10:00 · 1s Ticks"]
    BOX --> RAW["Trip Trajectories\nCitizen / BusDriver / TramDriver / TrainDriver\n(.geojson)"]
    RAW --> EVAL["analysis/ (casablanca-eval)\n8-Mode Streaming Metrics · PDU Validation\n2024 vs. 2030 CO₂e · ≤6 MiB Web Export"]
    EVAL --> OUT["results/ & web/data/\nTables, LaTeX, Charts & Live GitHub Pages"]
```

---

## Key Engineering Highlights

1. **Runtime Parity & Thread-Safe `SOHModel` (.NET 10 / MARS 5.3.1):** Non-breaking `Train` / `Tram` coexistence (`IRailCapabilityAware`, `ActiveRailKind`), `Bus` / `GrandTaxi` disambiguation (`ActiveBusKind`), atomic roaming `CarRentalLayer.TryRentNearest` + drop-off return for Red Petits Taxis, calibrated multimodal `ExpectedTravelTime`, `Vehicle._passengersLock`, and `WalkingDrivingMultimodalRoute` / `WalkingCarDrivingRentalMultimodalRoute` null-snap guards.
2. **Verified OpenStreetMap & Casablanca Paratransit Geodata:** Single-component walk (`30,181` nodes) and drive (`22,961` nodes) graphs, strictly disjoint Tramway (`T1–T4`, 5 interchanges) and ONCF `TNR` rail graphs, Casabusway `BW1/BW2` + Casabus `L300/L7/L9E`, 20 snapped Red Petit Taxi stands (160 cabs), 5 collective White Grand Taxi corridors (`GT1–GT5`), 80 OSM parking hubs, and 12 shared-bike hubs — all validated by automated geospatial pytest assertions.
3. **8-Mode Evaluation, Emissions & Empirical Validation (`analysis/`):** `casablanca-eval` streams 450 MB+ GeoJSON outputs, computes multi-seed `mean ± SD` and LaTeX `booktabs` tables (`results/scenario_comparison.tex`), evaluates 2024 ONEE vs. 2030 Morocco 52% Renewables CO₂e intensity, validates against official PDU Grand Casablanca benchmarks, and exports strict-JSON browser bundles (`5.68 MiB` ≤ 6 MiB budget).
4. **Interactive Zero-CDN Web Workspace (`web/`):** Live on [GitHub Pages](https://yasssssssserrr.github.io/BachelorThesis/) with 8-mode filtering, clickable line chips (`T1–T4`, `TNR`, `BW1/BW2`, `GT1–GT5`, `L300/L7/L9E`), crimson-red roaming Petits Taxis, white-pill Grands Taxis with live `0..6` passenger badges, spatial demand heatmap, synchronized side-by-side scenario comparison, client-side Web Worker GeoJSON drop, and copyable BibTeX.

---

## Empirical Comparison (6 Scenarios × 3 Replications)

All six scenarios simulate **1,000 citizens** across **3 stochastic replications** (`seed_1..seed_3`, 18 runs total). A 5,000-citizen crowding stress-test configuration is also provided at [`CasablancaBox/scenarios/config_peak_5k.json`](CasablancaBox/scenarios/config_peak_5k.json).

| Scenario | Policy / Experimental Condition |
| :--- | :--- |
| `legacy_s1_minimal` | Pre-expansion baseline: unidirectional `T1` + `L300` + `GT1–GT2` + Red Taxis (no `T2–T4`, `BW1/BW2`, `ONCF TNR`) |
| `baseline` | Complete 2025/2026 network: `T1–T4` (8–10m), `BW1/BW2` (8m), `GT1–GT5` (4m), `L300/L7/L9E`, `ONCF TNR` (20m), 160 Red Taxis |
| `high_frequency` | Peak headway intensification: `T1–T4` (5m), `BW1/BW2` (5m), `GT1–GT5` (3m), buses (6m), `ONCF TNR` (10m) |
| `low_emission_zone` | Downtown car-restraint policy (`9%` car access) paired with high-frequency rapid transit and shared taxis |
| `no_shared_bikes` | Full baseline network with shared rental bicycles disabled (`CapabilityCycling = false`) |
| `tram_disruption` | Complete Tramway `T1–T4` outage (`0` trams dispatched) measuring resilience via taxis, Bus/BRT, and ONCF TNR |

### Cross-Scenario Modal Split ([`results/scenario_comparison.md`](results/scenario_comparison.md))

| Scenario | Trips | Walk | Car | Petit Taxi (Red) | Grand Taxi (White) | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Fleet (Bus/GT/Tram/TNR) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `legacy_s1_minimal` | 1618.7 ± 35.0 | 51.1% ± 3.9 | 15.6% ± 0.3 | 12.1% ± 1.0 | 0.2% ± 0.2 | 13.0% ± 1.8 | 2.6% ± 0.1 | 5.4% ± 1.6 | 0.0% ± 0.0 | 48.9% ± 3.9 | 17 / 140 / 17 / 0 |
| `baseline` | 1828.7 ± 41.4 | 45.0% ± 2.4 | 13.5% ± 0.8 | 11.1% ± 1.2 | 2.8% ± 0.5 | 16.9% ± 1.6 | 1.6% ± 0.3 | 7.8% ± 0.8 | 1.3% ± 0.6 | 55.0% ± 2.4 | 186 / 450 / 160 / 18 |
| `high_frequency` | 1828.0 ± 10.4 | 45.2% ± 1.3 | 16.0% ± 1.8 | 9.8% ± 2.0 | 2.9% ± 0.5 | 15.8% ± 1.9 | 1.7% ± 0.6 | 7.4% ± 1.1 | 1.2% ± 0.3 | 54.8% ± 1.3 | 314 / 590 / 280 / 34 |
| `low_emission_zone` | 1744.7 ± 24.2 | 50.0% ± 0.8 | 6.2% ± 0.8 | 9.5% ± 0.3 | 3.6% ± 0.5 | 18.6% ± 1.4 | 2.4% ± 0.4 | 8.4% ± 0.9 | 1.4% ± 0.4 | 50.0% ± 0.8 | 314 / 590 / 280 / 34 |
| `no_shared_bikes` | 1815.3 ± 34.2 | 45.9% ± 1.2 | 13.7% ± 1.0 | 11.4% ± 1.2 | 3.6% ± 0.8 | 17.8% ± 0.9 | 0.0% ± 0.0 | 6.2% ± 1.0 | 1.3% ± 0.2 | 54.1% ± 1.2 | 186 / 450 / 160 / 18 |
| `tram_disruption` | 1815.3 ± 50.6 | 46.5% ± 1.4 | 14.5% ± 1.7 | 11.7% ± 1.5 | 4.2% ± 0.5 | 19.6% ± 0.8 | 2.0% ± 0.7 | 0.0% ± 0.0 | 1.4% ± 0.3 | 53.5% ± 1.4 | 186 / 450 / 0 / 18 |

![8-Mode Split Across Scenarios](results/mode_share_comparison.png)

![Transit Supply and Peak Load Comparison](results/transit_load_comparison.png)

---

## CO₂e & Energy Accounting (2024 vs. 2030 Renewables)

Comparing Morocco's **2024 ONEE electricity grid** (`577 g CO₂e/kWh`, Ember 2024: Tram `41 g/pkm`, ONCF TNR `28 g/pkm`) against **Morocco's 2030 52% Renewables target** (`300 g CO₂e/kWh`: Tram `21.3 g/pkm`, ONCF TNR `19.8 g/pkm`), **White Grand Taxi** (`48 g/pkm`, 6-seat Dacia Lodgy), **Diesel Bus/BRT** (`82 g/pkm`), **Red Petit Taxi** (`135 g/pkm`, Dacia Logan), and **Private Car** (`171 g/pkm`):

| Scenario | Total pkm | CO₂e 2024 (kg) | g CO₂e/pkm (2024) | g CO₂e/pkm (2030 52% RE) | Energy (kWh) | Car / Taxi / Bus / Rail CO₂e (kg) | Intensity vs. Legacy |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `legacy_s1_minimal` | 4058 | 367.0 ± 35.1 | 90.6 | 88.0 | 1386.0 | 155.4 / 94.6 / 94.8 / 22.2 | +0.0% |
| `baseline` | 5198 | 429.1 ± 20.8 | 82.6 | 79.1 | 1588.1 | 147.6 / 117.9 / 122.9 / 40.7 | **-8.8%** |
| `high_frequency` | 5200 | 432.0 ± 20.8 | 83.1 | 79.4 | 1593.4 | 167.7 / 101.0 / 119.1 / 44.1 | **-8.3%** |
| `low_emission_zone` | 5325 | 378.4 ± 17.0 | 71.2 | 67.5 | 1374.6 | 66.1 / 108.8 / 160.5 / 43.0 | **-21.4%** |
| `no_shared_bikes` | 5243 | 446.7 ± 14.3 | 85.2 | 82.4 | 1669.0 | 143.9 / 128.0 / 140.7 / 34.1 | -6.0% |
| `tram_disruption` | 5434 | 453.7 ± 34.5 | 83.4 | 83.0 | 1752.0 | 157.3 / 130.6 / 158.3 / 7.5 | -8.0% |

![CO2e Emissions and Carbon Intensity Comparison](results/emissions_comparison.png)

---

## Empirical Validation (Official PDU Grand Casablanca)

Comparing simulated `baseline` shares against the official **Grand Casablanca PDU (*Enquête Ménages Déplacements*)** and Casa Transports 2024/2025 benchmarks yields **MAE = 0.99 percentage points** across all 8 modes:

- **Walking:** `45.0%` vs. `45.5%` midpoint (`|err| = 0.5 pp`) · **Private Car:** `13.5%` vs. PDU `14.5%` (`1.0 pp`)
- **Petit Taxi (Red):** `11.1%` vs. PDU `10.3%` (`0.8 pp`) · **Grand Taxi (White):** `2.8%` in baseline, surging **+50% to `4.2%`** during Tramway outages
- **Bus & BW1/BW2:** `16.9%` vs. `16.0%` (`0.9 pp`) · **Casa Tramway T1–T4:** `7.8%` vs. `8.0%` (`0.2 pp`) · **ONCF TNR:** `1.3%` vs. `1.5%` (`0.2 pp`) · **Shared Bike:** `1.6%`

### Key Takeaways
- **Red & White Taxis surpass Private Cars (`13.9%` vs. `13.5%`):** Explicitly modeling roaming Red Petits Taxis and collective White Grands Taxis reproduces Casablanca's true urban mobility balance (`MAE = 0.99 pp`).
- **Taxis as Casablanca's shock absorber (`tram_disruption`):** Removing `T1–T4` drives a **+50% surge in White Grand Taxi share (`2.8% → 4.2%`)** and pushes combined taxi ridership to **15.9%**.
- **Low-Emission Zone (`low_emission_zone`):** Pairing downtown car restraint (`6.2%` car share) with rapid transit and collective White Grands Taxis (`48 g/pkm`) cuts carbon intensity by **-21.4%** vs. legacy (`71.2 g/pkm`, and **`67.5 g/pkm`** under Morocco's 2030 52% renewables target).

---

## Repository Structure

```text
BachelorThesis/
├── CasablancaThesis.sln         # Pruned .NET 10 solution (SOHModel + CasablancaBox + SOHTests)
├── SOHModel/                    # Hardened MARS 5.3.1 / SOH model (Tram/Train, Red/White Taxis, routing fixes)
├── CasablancaBox/               # Entry point (--output-dir), OSM & taxi builders, 6+1 scenario configs
├── SOHTests/                    # Upstream + Casablanca, Tram, Train & Taxi regression tests (net10.0)
├── analysis/                    # Python 3.12 CLI (`casablanca-eval`) for 8-mode metrics, CO₂e, PDU validation & web export
├── scripts/run_experiments.ps1  # End-to-end parallel/resumable 6×3 runner, evaluator & web exporter
├── results/                     # Verified 6×3 CSV/JSON/Markdown/LaTeX summaries & publication charts
├── web/                         # Zero-CDN static GitHub Pages interactive visualization workspace
├── assets/                      # CasablancaBox logo & data-driven 8-mode Casablanca network map
├── NOTICE.md                    # Upstream provenance & attribution (MARS-Group-HAW/model-soh)
└── .github/workflows/           # CI (.NET 10 + pytest + Node) & GitHub Pages deployment
```

---

## Quickstart & Reproduction

### Prerequisites
- [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0) (`net10.0`)
- [uv](https://docs.astral.sh/uv/) (Python 3.12 environment for `analysis/`)
- [Node.js 20+](https://nodejs.org/) (for `web/tests/` checks)

```powershell
# 1. Build & run .NET 10 unit tests
dotnet build CasablancaThesis.sln -c Release
dotnet test SOHTests/SOHTests.csproj -c Release --no-build

# 2. Run Python & Web verification tests
uv run --directory analysis pytest -v
node --test web/tests/verify-data.mjs web/tests/verify-decoder.mjs

# 3. Reproduce all 6 scenarios × 3 replications & regenerate results/ + web/data/
powershell -ExecutionPolicy Bypass -File scripts/run_experiments.ps1 -Replications 3 -MaxParallel 3

# 4. Preview the interactive web workspace locally
py -3 -m http.server --directory web 8080
```

---

## Citation

```bibtex
@thesis{ibourk2024casablancabox,
  author  = {Ibourk, Yasser},
  title   = {CasablancaBox: Multi-Modal Agent-Based Mobility Simulation of Casablanca},
  school  = {HAW Hamburg},
  year    = {2024},
  url     = {https://github.com/yasssssssserrr/BachelorThesis}
}
```

## Upstream Attribution & Contact

- **Upstream Framework:** `SOHModel/` and `SOHTests/` are derived from [MARS-Group-HAW/model-soh](https://github.com/MARS-Group-HAW/model-soh) (HAW Hamburg MARS Group, `CasablancaBox` branch, commit `a812e71cb409fea661312e82d2f24e737dd030f0`). See [NOTICE.md](NOTICE.md) for full provenance details.
- **Author:** Yasser Ibourk — ibourk2000@gmail.com
