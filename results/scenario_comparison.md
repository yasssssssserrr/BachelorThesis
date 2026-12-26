# CasablancaBox Scenario Comparison

| Scenario | Trips | Walking (%) | Bus L300 (%) | Shared Bike (%) | Tram T1 (%) | Multimodal (%) | Bus Dispatched / Peak Pax | Tram Dispatched / Peak Pax |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_unidirectional` | 652 | 45.2% | 24.1% | 29.1% | 1.5% | 54.8% | 17 / 6 (5.7%) | 17 / 1 (0.4%) |
| `baseline` | 655 | 47.2% | 26.7% | 24.3% | 1.8% | 52.8% | 34 / 8 (7.6%) | 34 / 2 (0.8%) |
| `high_frequency` | 661 | 46.3% | 29.1% | 22.4% | 2.3% | 53.7% | 70 / 9 (8.6%) | 70 / 1 (0.4%) |
| `no_shared_bikes` | 566 | 67.0% | 29.7% | 0.0% | 3.4% | 33.0% | 34 / 9 (8.6%) | 34 / 2 (0.8%) |
| `tram_disruption` | 658 | 49.7% | 29.5% | 20.8% | 0.0% | 50.3% | 34 / 13 (12.4%) | 0 / 0 (N/A) |

*Note: Tram T1 uses MARS `ModalChoice.Train` / `SpatialModalityType.TrainDriving` in raw outputs. Utilization is computed against EvoBus capacity (105) and Alstom Citadis 302 capacity (256).*
