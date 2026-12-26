# Upstream Attribution & Notice

This repository contains the self-contained Bachelor Thesis implementation of **CasablancaBox v2** (multimodal urban mobility simulation for the South-Central Casablanca Corridor) by **Yasser Ibourk** (`yasssssssserrr`).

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

## Thesis Contributions (v1 & Corridor v2)

- `SOHModel/Tram/`, `TrainDriver`/`TrainSteeringHandle` hardening, non-breaking `Train`/`Tram` coexistence (`ActiveRailKind`), calibrated transit `ExpectedTravelTime`, and multimodal snapping fixes
- `CasablancaBox/` South-Central Casablanca Corridor OSM extractor (`build_corridor_v2.py`), multi-line Tramway T1 + T2 (Abdelmoumen interchange), disjoint ONCF TNR commuter rail, Casabusway BW1 + Casabus L300/L7/L9E, 80 OSM parking hubs, 12 bike-share hubs, and 5×3 comparative experiments
- `SOHTests/` Tram, Train hardening, ExpectedTravelTime, MultiLineRail transfer, and MediatorLayer tests
- `analysis/` automated 6-mode Python evaluation, multi-seed (± SD) comparison, and web-bundle export package (`casablanca-eval`)
- `web/` static interactive visualization workspace (GitHub Pages: 6-mode Canvas playback, spatial demand heatmap, per-line filter chips, dual-canvas synchronized scenario compare, SVG charts, local GeoJSON Web Worker, and BibTeX citation)
- `scripts/run_experiments.ps1`, verified comparative results (`results/`), and CI/Pages workflows
