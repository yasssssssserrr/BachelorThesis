# Empirical Validation — `baseline` vs. Casa Transports / PDU / ONCF Benchmarks

- **Modes within published corridor range:** 7 / 8
- **Mean Absolute Error (MAE vs. midpoint):** 0.99 percentage points

| Mode | Simulated (%) | Empirical Range (%) | Midpoint (%) | |Error| (pp) | Status | Benchmark Source |
| --- | --- | --- | --- | --- | --- | --- |
| Walking | 45.0% | 38.0–53.0% | 45.5% | 0.5 | PASS (in range) | PDU Grand Casablanca EMD household survey (~53% citywide, ~42–50% transit corridor) |
| Private Car | 13.5% | 11.0–18.0% | 14.5% | 1.0 | PASS (in range) | PDU Grand Casablanca EMD official private-car share (~14.5%) |
| Petit Taxi (Red) | 11.1% | 7.0–14.0% | 10.3% | 0.8 | PASS (in range) | PDU Grand Casablanca EMD (~10.3% urban red metered taxi share, ~8,500 cabs) |
| Grand Taxi (White) | 2.8% | 3.0–8.0% | 5.2% | 2.4 | OUTSIDE | PDU Grand Casablanca EMD (~5.2% collective white taxi share, 6-seat Dacia Lodgy) |
| Bus & Casabusway (BW1/BW2) | 16.9% | 11.0–21.0% | 16.0% | 0.9 | PASS (in range) | Alsa Casabus + Casa Transports Casabusway BW1/BW2 corridor share |
| Shared Bike (Pilot) | 1.6% | 0.0–8.0% | 3.5% | 1.9 | PASS (in range) | Casablanca two-wheeler / bike-share pilot sensitivity |
| Casa Tramway (T1–T4) | 7.8% | 4.0–12.0% | 8.0% | 0.2 | PASS (in range) | Casa Transports / RATP Dev 2024–2025 (T1/T2 ~250k+/day + T3/T4 >20M/yr target) |
| ONCF TNR (Al Bidaoui) | 1.3% | 0.4–3.5% | 1.5% | 0.2 | PASS (in range) | ONCF suburban commuter rail share across South-Central Casablanca stations |
