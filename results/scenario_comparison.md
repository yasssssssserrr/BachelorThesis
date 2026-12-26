# CasablancaBox v2 — Corridor Scenario Comparison

| Scenario | Reps | Trips | Walk | Car | Bus/BW1 | Bike | Tram T1/T2 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 2192.0 ± 43.3 | 26.2% ± 1.7 | 18.7% ± 2.0 | 11.8% ± 0.3 | 40.3% ± 1.6 | 3.0% ± 0.5 | 0.0% ± 0.0 | 73.8% ± 1.7 | 17 / 17 / 0 |
| `baseline` | 3 | 2260.7 ± 17.9 | 25.0% ± 0.8 | 17.7% ± 1.2 | 13.6% ± 1.1 | 39.4% ± 1.7 | 3.5% ± 0.6 | 0.6% ± 0.1 | 75.0% ± 0.8 | 140 / 92 / 18 |
| `high_frequency` | 3 | 2272.3 ± 38.0 | 26.0% ± 1.9 | 16.7% ± 2.5 | 12.8% ± 0.9 | 39.9% ± 3.5 | 4.0% ± 0.9 | 0.6% ± 0.2 | 74.0% ± 1.9 | 244 / 140 / 34 |
| `no_shared_bikes` | 3 | 1796.0 ± 43.3 | 46.0% ± 3.4 | 25.5% ± 1.5 | 20.9% ± 1.2 | 0.0% ± 0.0 | 6.3% ± 0.9 | 1.3% ± 0.6 | 54.0% ± 3.4 | 140 / 92 / 18 |
| `tram_disruption` | 3 | 2232.3 ± 8.6 | 26.6% ± 0.3 | 19.3% ± 1.8 | 14.9% ± 1.2 | 38.6% ± 2.0 | 0.0% ± 0.0 | 0.6% ± 0.3 | 73.4% ± 0.3 | 140 / 0 / 18 |

*Note: Tram (T1/T2) and ONCF Rail (TNR) both emit `ModalChoice.Train` in MARS and are disambiguated via `ActiveRailKind`. Multi-seed runs report mean ± sample SD across replications.*
