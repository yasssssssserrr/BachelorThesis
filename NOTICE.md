# Upstream Attribution & Notice

This repository contains the self-contained **2024 Bachelor Thesis** implementation and subsequent extensions of **CasablancaBox** (8-mode multimodal urban mobility simulation of Casablanca, Morocco) by **Yasser Ibourk** (`yasssssssserrr`, HAW Hamburg).

## Upstream Framework Provenance

The base simulation model (`SOHModel/`) and base test suite (`SOHTests/`) are derived from the **SmartOpenHamburg (SOH)** model developed by the **MARS Group at HAW Hamburg**:

- **Upstream Repository:** https://github.com/MARS-Group-HAW/model-soh
- **Source Branch:** `CasablancaBox`
- **Snapshot Commit SHA:** `a812e71cb409fea661312e82d2f24e737dd030f0`
- **Selective Upstream Updates Aligned with `master`:**
  - `2d59584` (PR #22): Fix duplicate `Layer` property on `Bus`, `Ferry`, and `Train` (mirrored onto `Tram.TramLayer`)
  - `45309e9` (PR #23): Harden six brittle `SOHTests` CI assertions
  - Runtime parity upgrade to `.NET 10` (`net10.0`) and `Mars.Life.Simulations 5.3.1`
- **Upstream Website:** https://www.mars-group.org

At the time of snapshot import, `MARS-Group-HAW/model-soh` did not include a `LICENSE` file in its repository. All original SmartOpenHamburg framework code remains the work of its respective authors at HAW Hamburg (MARS Group).

## Thesis & Research Contributions

- **`SOHModel/`**: Non-breaking `Train`/`Tram` coexistence (`IRailCapabilityAware`, `ActiveRailKind`), `Bus`/`GrandTaxi` disambiguation (`ActiveBusKind`), atomic roaming `CarRentalLayer` for Casablanca Red Petits Taxis, calibrated multimodal `ExpectedTravelTime`, `Vehicle._passengersLock`, and multimodal snapping guards
- **`CasablancaBox/`**: OSM Overpass corridor extractor (`build_corridor_v2.py`), Casablanca Red & White Taxi builder (`build_taxis_casablanca.py`), full 4-line Tramway (`T1–T4`, 5 interchanges), disjoint ONCF `TNR` commuter rail, Casabusway `BW1/BW2`, Casabus `L300/L7/L9E`, 5 White Grand Taxi lines (`GT1–GT5`), 20 Red Petit Taxi stands (160 cabs), 80 OSM parking hubs, 12 bike-share hubs, and 6×3 policy experiments
- **`SOHTests/`**: Tram, Train, Taxi, ExpectedTravelTime, MultiLineRail transfer, and MediatorLayer xUnit regression tests
- **`analysis/`**: Automated 8-mode Python evaluation, multi-seed (± SD) comparison, 2024 vs. 2030 CO₂e accounting, official PDU Grand Casablanca empirical validation (`MAE = 0.99 pp`), and ≤6 MiB web-bundle exporter (`casablanca-eval`)
- **`web/`**: Zero-CDN static interactive GitHub Pages workspace (8-mode Canvas playback, Red/White Taxi visuals, spatial demand heatmap, per-line filter chips, dual-canvas synchronized compare, SVG charts, local GeoJSON Web Worker, and BibTeX citation)
- **`scripts/run_experiments.ps1`**, verified comparative results (`results/`), data-driven cartographic figures (`assets/`), and CI/Pages workflows
