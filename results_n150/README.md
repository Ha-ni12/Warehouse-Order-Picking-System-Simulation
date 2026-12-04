# Sensitivity: confidence intervals at 30 vs 150 replications

This folder (`results_n150/`) is an **additional** run of the same experiment with **150
replications** per scenario (instead of the 30 used in `results/`). It exists to satisfy the
brief's instruction to "adjust your confidence intervals according to the required number of
replications": it shows the intervals actually getting tighter when we run more replications.

- `results/` — the main 30-replication experiment (what the README and notebook report).
- `results_n150/` — the 150-replication confirmation of interval tightening.

The 30-replication results are **unchanged**; this is a separate, supplementary run.

## Half-width comparison (95% intervals on each queue delay)

`hw shrink` = (30-rep half-width) / (150-rep half-width). Theory for a 5× increase in
replications is √5 ≈ 2.24×; observed values sit around it, confirming the intervals shrink as
expected.

| Scenario | Metric | n=30 (mean ± hw) | n=150 (mean ± hw) | hw shrink |
|---|---|---|---|---|
| p3_ia2 | picking wait | 76.66 ± 7.50 | 80.04 ± 3.42 | 2.19× |
| p3_ia2 | packing wait | 0.41 ± 0.02 | 0.40 ± 0.01 | 2.14× |
| p3_ia2 | qc wait | 0.40 ± 0.01 | 0.40 ± 0.01 | 2.32× |
| p4_ia2 | picking wait | 13.25 ± 2.97 | 14.24 ± 1.59 | 1.87× |
| p4_ia2 | packing wait | 3.25 ± 0.67 | 3.31 ± 0.28 | 2.37× |
| p4_ia2 | qc wait | 1.32 ± 0.21 | 1.29 ± 0.07 | 2.86× |
| p5_ia2 | picking wait | 2.27 ± 0.49 | 2.32 ± 0.26 | 1.91× |
| p5_ia2 | packing wait | 11.62 ± 2.65 | 12.23 ± 1.34 | 1.98× |
| p5_ia2 | qc wait | 1.90 ± 0.40 | 1.82 ± 0.14 | 2.81× |
| p3_ia1.5 | picking wait | 179.51 ± 9.19 | 183.97 ± 4.00 | 2.30× |
| p3_ia1.5 | packing wait | 0.41 ± 0.02 | 0.41 ± 0.01 | 2.09× |
| p3_ia1.5 | qc wait | 0.39 ± 0.01 | 0.40 ± 0.01 | 2.22× |
| p4_ia1.5 | picking wait | 76.91 ± 6.60 | 79.78 ± 2.94 | 2.24× |
| p4_ia1.5 | packing wait | 5.40 ± 0.91 | 5.59 ± 0.44 | 2.06× |
| p4_ia1.5 | qc wait | 2.15 ± 0.31 | 1.97 ± 0.14 | 2.19× |
| p5_ia1.5 | picking wait | 21.29 ± 4.05 | 22.42 ± 1.91 | 2.11× |
| p5_ia1.5 | packing wait | 56.93 ± 2.97 | 57.62 ± 1.41 | 2.11× |
| p5_ia1.5 | qc wait | 3.08 ± 0.50 | 3.02 ± 0.24 | 2.05× |

The point estimates stay essentially the same (as they must — same model, same seeds for the
first 30 replications) while the half-widths roughly halve. The conclusions do not change; the
estimates are simply more precise.
