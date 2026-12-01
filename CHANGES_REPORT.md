# Change Report — Warehouse Order-Picking Simulation

**Date:** 2026-12-01 · **Repo:** `D:\my_project\warehouse-order-picking-sim` · **Status:** all deliverables complete, 191/191 tests pass

---

## What was missing (before)

Auditing the repo against both the assignment brief and your scenario spec revealed **3 gaps** plus 1 fixed bug:

| # | Gap | Severity |
|---|---|---|
| 1 | No Jupyter notebook (explicitly required deliverable) | 🔴 Critical |
| 2 | No "required replications for error margin β" analysis | 🔴 Required by brief |
| 3 | No per-station **B(t)** / per-queue **Q(t)** time-series plots | 🟡 Required by brief |
| 4 | CLI crashed on Windows cp720 consoles (`UnicodeEncodeError` on `ρ`/`±`) | 🟡 Bug (fixed earlier) |

Everything else (event graph, SimPy model, 6 metrics, CIs, factor study, 3D bonus) was already present and correct.

---

## What I changed

### A. Jupyter notebook — `simulation_notebook.ipynb` (NEW)
- 18 cells (10 markdown, 8 code), **executes end-to-end with 0 errors** (verified via nbclient).
- Contains: event graph image → setup → commented SimPy walkthrough → one-run metrics → **B(t)/Q(t) plots** → 95% CIs + **required replications** → CI-vs-n adjustment → scenario comparison → conclusion.
- Imports the real `warehouse_sim` package, so numbers match the CLI exactly.
- Generator script kept at `scripts/_build_notebook.py` (regenerate anytime).

### B. Required-replications analysis (NEW)
- `analysis/stats.py`: added `required_replications()` — Law & Kelton iterative formula `n* = ⌈(t·s/β)²⌉`.
- `analysis/experiment.py`: added `replication_requirements()`; now writes **`results/required_replications.csv`** and a new **summary.md** section (β = 10% of mean).
- Verified: β=2→119, β=0.5→1863, zero-variance→2.

### C. B(t) and Q(t) plots (NEW)
- `analysis/plots.py`: added `plot_station_timeseries()` + `_station_state_series()`.
- Produces **`results/plots/timeseries/B_t_{picking,packing,qc}.png`** and **`Q_t_{picking,packing,qc}.png`** (6 figures, baseline run).
- Wired into `make_all_plots()` so `python -m warehouse_sim experiment` generates them automatically.

### D. Windows console fix (earlier this session)
- `__main__.py`: `_harden_stdio_encoding()` forces UTF-8 stdio → no more cp720 crash.

---

## Verification (actual results)

| Check | Result |
|---|---|
| Full test suite | **191 passed** |
| Notebook execution | **0 errors**, 18 cells |
| Experiment pipeline | Runs clean, writes all CSVs + plots |
| Required-replications math | Correct (spot-checked) |
| Console encoding | Fixed (τ/±/β render, exit 0) |

---

## Spec compliance (your scenario description)

| Item | Value in code | ✓ |
|---|---|---|
| Stages | picking → packing → qc | ✅ |
| Staffing | 4 pickers / 2 packers / 1 QC | ✅ |
| Arrival | exponential, mean 2 min | ✅ |
| Picking | Normal(8, 2) | ✅ |
| Packing | Uniform(3, 5) | ✅ |
| QC | constant 2 min | ✅ |
| Metrics | cycle time, per-stage time, bottleneck, time-avg queues | ✅ |
| Factors | pickers {3,4,5} × interarrival {2, 1.5} | ✅ |

**Full compliance.** All original deliverables + all 3 gap items + bug fix are done.

---

## Files touched

| File | Type |
|---|---|
| `simulation_notebook.ipynb` | NEW |
| `scripts/_build_notebook.py` | NEW (generator) |
| `warehouse_sim/analysis/stats.py` | edited (added `required_replications`) |
| `warehouse_sim/analysis/experiment.py` | edited (added `replication_requirements` + wires) |
| `warehouse_sim/analysis/plots.py` | edited (added B(t)/Q(t) functions) |
| `warehouse_sim/__main__.py` | edited (UTF-8 hardening + message) |
| `results/required_replications.csv` | NEW (generated) |
| `results/plots/timeseries/*.png` | NEW (6, generated) |

---

## What to do next

1. **Open the notebook** to confirm it renders: `jupyter notebook simulation_notebook.ipynb` (dependencies `nbclient/nbformat/ipykernel` were installed in `.venv`).
2. **Nothing is committed/pushed** — all changes are local working-tree only.
3. To commit + push for the team, say the word; I'll do it cleanly.
4. Note: `.venv/` I created is local-only (untracked). The notebook generator `scripts/_build_notebook.py` is a helper — keep or delete as you prefer.
