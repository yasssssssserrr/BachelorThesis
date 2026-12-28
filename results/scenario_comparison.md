# CasablancaBox v3 — Corridor Scenario Comparison

| Scenario | Reps | Trips | Walk | Car | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1601.3 ± 19.6 | 53.6% ± 1.2 | 19.0% ± 1.4 | 18.5% ± 2.1 | 2.7% ± 0.3 | 6.2% ± 0.1 | 0.0% ± 0.0 | 46.4% ± 1.3 | 17 / 17 / 0 |
| `baseline` | 3 | 1759.3 ± 42.2 | 48.7% ± 1.8 | 16.4% ± 0.3 | 22.6% ± 2.3 | 3.4% ± 0.9 | 8.3% ± 0.3 | 0.7% ± 0.5 | 51.3% ± 1.8 | 186 / 160 / 18 |
| `high_frequency` | 3 | 1738.7 ± 29.9 | 49.0% ± 2.1 | 16.9% ± 1.1 | 23.6% ± 1.0 | 3.0% ± 0.6 | 6.8% ± 1.7 | 0.8% ± 0.6 | 51.0% ± 2.1 | 314 / 280 / 34 |
| `no_shared_bikes` | 3 | 1730.7 ± 33.5 | 51.1% ± 2.0 | 17.5% ± 0.6 | 21.9% ± 1.7 | 0.0% ± 0.0 | 8.0% ± 1.0 | 1.5% ± 0.5 | 48.9% ± 2.0 | 186 / 160 / 18 |
| `tram_disruption` | 3 | 1680.3 ± 25.1 | 52.5% ± 2.3 | 18.6% ± 2.7 | 24.5% ± 1.4 | 2.9% ± 0.7 | 0.0% ± 0.0 | 1.4% ± 0.3 | 47.5% ± 2.3 | 186 / 0 / 18 |

*Note: Tram (T1–T4) and ONCF Rail (TNR) both emit `ModalChoice.Train` in MARS and are disambiguated via `ActiveRailKind`. Multi-seed runs report mean ± sample SD across replications.*
