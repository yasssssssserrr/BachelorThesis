# CasablancaBox v5 — 8-Mode Casablanca Corridor Comparison

| Scenario | Reps | Trips | Walk | Car | Petit Taxi | Grand Taxi | Bus/BW1–BW2 | Bike | Tram T1–T4 | ONCF TNR | Multimodal | Fleet (Bus/GT/Tram/TNR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_s1_minimal` | 3 | 1618.7 ± 35.0 | 51.1% ± 3.9 | 15.6% ± 0.3 | 12.1% ± 1.0 | 0.2% ± 0.2 | 13.0% ± 1.8 | 2.6% ± 0.1 | 5.4% ± 1.6 | 0.0% ± 0.0 | 48.9% ± 3.9 | 17 / 140 / 17 / 0 |
| `baseline` | 3 | 1828.7 ± 41.4 | 45.0% ± 2.4 | 13.5% ± 0.8 | 11.1% ± 1.2 | 2.8% ± 0.5 | 16.9% ± 1.6 | 1.6% ± 0.3 | 7.8% ± 0.8 | 1.3% ± 0.6 | 55.0% ± 2.4 | 186 / 450 / 160 / 18 |
| `high_frequency` | 3 | 1828.0 ± 10.4 | 45.2% ± 1.3 | 16.0% ± 1.8 | 9.8% ± 2.0 | 2.9% ± 0.5 | 15.8% ± 1.9 | 1.7% ± 0.6 | 7.4% ± 1.1 | 1.2% ± 0.3 | 54.8% ± 1.3 | 314 / 590 / 280 / 34 |
| `low_emission_zone` | 3 | 1744.7 ± 24.2 | 50.0% ± 0.8 | 6.2% ± 0.8 | 9.5% ± 0.3 | 3.6% ± 0.5 | 18.6% ± 1.4 | 2.4% ± 0.4 | 8.4% ± 0.9 | 1.4% ± 0.4 | 50.0% ± 0.8 | 314 / 590 / 280 / 34 |
| `no_shared_bikes` | 3 | 1815.3 ± 34.2 | 45.9% ± 1.2 | 13.7% ± 1.0 | 11.4% ± 1.2 | 3.6% ± 0.8 | 17.8% ± 0.9 | 0.0% ± 0.0 | 6.2% ± 1.0 | 1.3% ± 0.2 | 54.1% ± 1.2 | 186 / 450 / 160 / 18 |
| `tram_disruption` | 3 | 1815.3 ± 50.6 | 46.5% ± 1.4 | 14.5% ± 1.7 | 11.7% ± 1.5 | 4.2% ± 0.5 | 19.6% ± 0.8 | 2.0% ± 0.7 | 0.0% ± 0.0 | 1.4% ± 0.3 | 53.5% ± 1.4 | 186 / 450 / 0 / 18 |

*Note: 8-mode Casablanca taxonomy — Petit Taxi (Red, `CarRentalDriving`), Grand Taxi (White `GT1–GT4`, `ActiveBusKind=GrandTaxi`), Bus/BW1–BW2, Tram (`T1–T4`), and ONCF `TNR` (`ActiveRailKind`). Multi-seed runs report mean ± sample SD.*
