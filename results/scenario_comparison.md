# CasablancaBox v3 — Corridor Scenario Comparison

| Scenario | Reps | Trips | Walk | Car | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Transit Dispatched (Bus/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1669.3 ± 6.8 | 51.4% ± 1.1 | 23.4% ± 2.1 | 17.8% ± 1.2 | 1.9% ± 0.3 | 5.6% ± 0.5 | 0.0% ± 0.0 | 48.6% ± 1.1 | 17 / 17 / 0 |
| `baseline` | 3 | 1803.7 ± 65.8 | 47.4% ± 3.6 | 22.0% ± 1.1 | 19.7% ± 2.9 | 2.3% ± 0.7 | 7.6% ± 0.3 | 1.0% ± 0.3 | 52.6% ± 3.6 | 186 / 160 / 18 |
| `high_frequency` | 3 | 1814.0 ± 40.0 | 45.3% ± 0.4 | 20.7% ± 1.9 | 24.0% ± 0.5 | 2.1% ± 0.3 | 6.3% ± 1.3 | 1.7% ± 0.2 | 54.7% ± 0.4 | 314 / 280 / 34 |
| `low_emission_zone` | 3 | 1689.3 ± 26.4 | 52.5% ± 0.5 | 8.9% ± 1.4 | 24.6% ± 1.4 | 3.3% ± 1.2 | 9.3% ± 1.0 | 1.4% ± 0.9 | 47.5% ± 0.5 | 314 / 280 / 34 |
| `no_shared_bikes` | 3 | 1751.3 ± 63.1 | 49.1% ± 2.9 | 21.4% ± 0.7 | 22.6% ± 1.7 | 0.0% ± 0.0 | 5.6% ± 1.2 | 1.3% ± 0.2 | 50.9% ± 2.8 | 186 / 160 / 18 |
| `tram_disruption` | 3 | 1726.7 ± 11.0 | 50.0% ± 1.8 | 24.1% ± 2.5 | 22.2% ± 1.4 | 2.6% ± 1.0 | 0.0% ± 0.0 | 1.2% ± 0.3 | 50.0% ± 1.9 | 186 / 0 / 18 |

*Note: Tram (T1–T4) and ONCF Rail (TNR) both emit `ModalChoice.Train` in MARS and are disambiguated via `ActiveRailKind`. Multi-seed runs report mean ± sample SD across replications.*
