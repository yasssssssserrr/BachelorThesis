# Upstream Attribution & Notice

This repository contains the self-contained Bachelor Thesis implementation of **CasablancaBox** (multimodal urban mobility simulation for Sidi Maârouf, Casablanca) by **Yasser Ibourk** (`yasssssssserrr`).

## Upstream Framework Provenance

The base simulation model (`SOHModel/`) and base test suite (`SOHTests/`) are derived from the **SmartOpenHamburg (SOH)** model developed by the **MARS Group at HAW Hamburg**:

- **Upstream Repository:** https://github.com/MARS-Group-HAW/model-soh
- **Source Branch:** `CasablancaBox`
- **Snapshot Commit SHA:** `a812e71cb409fea661312e82d2f24e737dd030f0`
- **Upstream Website:** https://www.mars-group.org

At the time of snapshot import, `MARS-Group-HAW/model-soh` did not include a `LICENSE` file in its repository. All original SmartOpenHamburg framework code remains the work of its respective authors at HAW Hamburg (MARS Group).

## Thesis Contributions

- `SOHModel/Tram/` & non-breaking `Train`/`Tram` multimodal coexistence and routing/steering hardening
- `CasablancaBox/` scenario modeling, Sidi Maârouf geospatial data preparation scripts, bidirectional transit schedules, and 5-scenario comparative experiments
- `SOHTests/TramModelTests/`, `WalkingTramDrivingMultimodalRouteTests.cs`, and `TrainTramCoexistenceTests.cs`
- `analysis/` automated Python evaluation and multi-scenario comparison package (`casablanca-eval`)
- `scripts/run_experiments.ps1`, verified comparative results (`results/`), and CI workflow
