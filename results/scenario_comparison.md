# CasablancaBox Scenario Comparison

| Scenario | Trips | Walking (%) | Bus L300 (%) | Shared Bike (%) | Tram T1 (%) | Multimodal (%) | Bus Dispatched / Peak Pax | Tram Dispatched / Peak Pax |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `legacy_unidirectional` | 629 | 48.8% | 25.0% | 24.8% | 1.4% | 51.2% | 17 / 9 (8.6%) | 17 / 1 (0.4%) |
| `baseline` | 666 | 47.3% | 28.5% | 22.4% | 1.8% | 52.7% | 34 / 10 (9.5%) | 34 / 2 (0.8%) |
| `high_frequency` | 702 | 43.3% | 29.2% | 26.2% | 1.3% | 56.7% | 70 / 7 (6.7%) | 70 / 1 (0.4%) |
| `no_shared_bikes` | 574 | 65.2% | 32.6% | 0.0% | 2.3% | 34.8% | 34 / 13 (12.4%) | 34 / 1 (0.4%) |
| `tram_disruption` | 683 | 46.3% | 28.3% | 25.5% | 0.0% | 53.7% | 34 / 11 (10.5%) | 0 / 0 (N/A) |

*Note: Tram T1 uses MARS `ModalChoice.Train` / `SpatialModalityType.TrainDriving` in raw outputs. Utilization is computed against EvoBus capacity (105) and Alstom Citadis 302 capacity (256).*
