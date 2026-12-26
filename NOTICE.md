# Upstream Attribution & Notice

This repository contains the self-contained Bachelor Thesis implementation of **CasablancaBox** (multimodal urban mobility simulation for Sidi Maârouf, Casablanca) by **Yasser Ibourk** (`yasssssssserrr`).

## Upstream Framework Provenance

The base simulation model (`SOHModel/`) and base test suite (`SOHTests/`) are derived from the **SmartOpenHamburg (SOH)** model developed by the **MARS Group at HAW Hamburg**:

- **Upstream Repository:** https://github.com/MARS-Group-HAW/model-soh
- **Source Branch:** `CasablancaBox`
- **Snapshot Commit SHA:** `a812e71cb409fea661312e82d2f24e737dd030f0`
- **Selective Upstream Fixes Cherry-Picked from `master`:**
  - `2d59584` (PR #22): Fix duplicate `Layer` property on `Bus`, `Ferry`, and `Train` (mirrored onto `Tram.TramLayer`)
  - `45309e9` (PR #23): Harden six brittle `SOHTests` CI assertions
- **Upstream Website:** https://www.mars-group.org

At the time of snapshot import, `MARS-Group-HAW/model-soh` did not include a `LICENSE` file in its repository. All original SmartOpenHamburg framework code remains the work of its respective authors at HAW Hamburg (MARS Group).

## Thesis Contributions

- `SOHModel/Tram/` & non-breaking `Train`/`Tram` multimodal coexistence and routing/steering hardening
- `CasablancaBox/` scenario modeling, Sidi Maârouf geospatial data preparation & `OsmFeatureCodes` repairs, bidirectional transit schedules, and 5-scenario comparative experiments
- `SOHTests/TramModelTests/`, `WalkingTramDrivingMultimodalRouteTests.cs`, `TrainTramCoexistenceTests.cs`, and `CasablancaMediatorLayerTests.cs`
- `analysis/` automated Python evaluation, comparison, and web-bundle export package (`casablanca-eval`)
- `web/` static interactive visualization workspace (GitHub Pages: HiDPI Canvas playback, SVG charts, local GeoJSON Web Worker)
- `scripts/run_experiments.ps1`, verified comparative results (`results/`), and CI/Pages workflows
