# CasablancaBox v2 — Corridor Scenario Comparison

| Scenario | Reps | Trips | Walk | Car | Bus/BW1 | Bike | Tram T1/T2 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1761.7 ± 26.8 | 45.4% ± 1.4 | 26.2% ± 2.7 | 14.8% ± 2.3 | 10.3% ± 0.2 | 3.3% ± 1.6 | 0.0% ± 0.0 | 54.6% ± 1.4 | 17 / 17 / 0 |
| `baseline` | 3 | 1878.3 ± 10.7 | 42.1% ± 0.8 | 23.3% ± 3.4 | 19.4% ± 2.9 | 10.0% ± 0.3 | 4.8% ± 1.0 | 0.5% ± 0.2 | 57.9% ± 0.8 | 140 / 92 / 18 |
| `high_frequency` | 3 | 1883.0 ± 6.2 | 42.5% ± 0.2 | 21.3% ± 0.5 | 20.8% ± 1.0 | 10.1% ± 0.8 | 4.8% ± 0.9 | 0.5% ± 0.2 | 57.5% ± 0.2 | 244 / 140 / 34 |
| `no_shared_bikes` | 3 | 1796.0 ± 43.3 | 46.0% ± 3.4 | 25.5% ± 1.5 | 20.9% ± 1.2 | 0.0% ± 0.0 | 6.3% ± 0.9 | 1.3% ± 0.6 | 54.0% ± 3.4 | 140 / 92 / 18 |
| `tram_disruption` | 3 | 1848.7 ± 41.9 | 43.6% ± 1.7 | 23.0% ± 1.9 | 21.0% ± 0.6 | 11.0% ± 0.6 | 0.0% ± 0.0 | 1.4% ± 0.5 | 56.4% ± 1.7 | 140 / 0 / 18 |

*Note: Tram (T1/T2) and ONCF Rail (TNR) both emit `ModalChoice.Train` in MARS and are disambiguated via `ActiveRailKind`. Multi-seed runs report mean ± sample SD across replications.*
