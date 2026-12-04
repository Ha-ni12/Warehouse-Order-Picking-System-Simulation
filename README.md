# Warehouse Order Picking System: SENG 331 Modeling and Simulation

A discrete-event simulation of a warehouse in which every order goes
**arrival → picking → packing → quality control (QC) → departure**. It comes with a
six-scenario experiment and an interactive 3D replay of the simulated events.

> **Research question.** Does adding a picker reduce total order cycle time, or does it
> mainly move the waiting line to packing or quality control?
>
> **Short answer (30 replications per scenario).** The 4th picker cuts mean cycle time by
> about an hour at 30 orders/h (91.4 → 31.8 min). The 5th picker mostly **moves the line to
> packing**: picking wait falls 11.0 min, packing wait rises 8.4 min, and cycle time improves by
> only 2.0 min (95% CI 1.6 to 2.5). At 40 orders/h the pattern is stronger: picking wait −55.6 min,
> packing wait +51.5 min, cycle time −3.2 min. Details in [Results](#results).

![3D viewer: baseline scenario, order #24 waiting at the head of the packing queue](docs/media/viewer-baseline.png)

*The 3D viewer replaying the baseline trace. Order #24 (marked) is first in the FIFO packing
queue. Every count, worker and time comes from the Python event log.*

![Demo: following order #24 from arrival to departure](docs/media/demo.gif)

*Recorded from the running viewer: order #24 arrives, waits, is picked, waits again for
packing, passes QC and ships (minutes 52 to 78 of the baseline run, at 2 simulated min/s).*

---

## Contents

1. [Quick start: open the 3D demo](#quick-start-open-the-3d-demo)
2. [Reproduce all results](#reproduce-all-results)
3. [What we modeled](#what-we-modeled)
4. [Repository layout](#repository-layout)
5. [The required Jupyter notebook](#the-required-jupyter-notebook)
6. [Architecture](#architecture)
7. [Event graph](#event-graph)
8. [One order, step by step](#one-order-step-by-step-order-24)
9. [Metrics and experiment design](#metrics-and-experiment-design)
10. [Capacity check before simulating](#capacity-check-before-simulating)
11. [Results](#results)
12. [Limitations](#limitations)
13. [Verification](#verification)
14. [How to present this in class](#how-to-present-this-in-class)

---

## Quick start: open the 3D demo

The repository already contains one real trace per scenario (`viewer/public/traces/`), so the
demo needs only Node.js (version 20 or newer; tested with Node 24.15). Python is not needed for it.

```bash
cd viewer
npm install
npm run dev
```

Open <http://localhost:5173>. Press **Space** to play, **→** to step one event, and click any box
to inspect that order. To jump straight to the worked example below:
<http://localhost:5173/?scenario=p4_ia2&t=55&order=24>

For a production build (what you would use on a classroom laptop):

```bash
cd viewer
npm run build
npm run preview        # serves the built app at http://localhost:4173
```

The built app runs offline. It downloads nothing at runtime: all geometry is generated in code,
and it uses system fonts.

## Reproduce all results

From the repository root (tested with Python 3.14.5; 3.12 also works):

```bash
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt

python -m warehouse_sim all            # experiment + plots + viewer traces (a few seconds)
python -m pytest                       # 191 model and analysis tests
```

`all` rewrites `results/` (CSVs, `summary.md`, `plots/`) and `viewer/public/traces/`. The seeds
are fixed, so you get the same numbers as below. Useful options:

```bash
python -m warehouse_sim experiment --replications 50 --window 600   # other settings
python -m warehouse_sim run --pickers 5 --mean-interarrival 1.5     # one run, printed
python -m warehouse_sim --help
```

Viewer checks (from `viewer/`): `npm test` (replays every trace through the playback engine),
`npm run build`, and `npm run check:browser` (drives the built app in headless Chromium; see
[docs/verification.md](docs/verification.md)).

## What we modeled

Every order visits the three stations once, in order. Each station has a single FIFO queue in
front of identical workers. When a worker finishes, the next waiting order starts with that
worker at the same moment.

| | Assignment input (from the brief) | Our modeling assumption |
|---|---|---|
| Route | Arrival → picking → packing → QC → departure; every order goes through QC | Zero transfer time between stations |
| Staff (baseline) | 4 pickers, 2 packers, 1 QC inspector | Workers are identical; the longest-idle worker takes the next order |
| Arrivals | Exponential interarrival time, mean 2 min | Rate = 1/mean = 0.5 orders/min (30/h), not 2 per minute; the first order arrives after one sampled gap |
| Picking | Normal(8, 2) min | 2 is the standard deviation; draws ≤ 0 are rejected and redrawn (probability ≈ 3×10⁻⁵; 0 rejections in all 180 runs) |
| Packing | Uniform(3, 5) min | none |
| QC | Exactly 2 min per order | none |
| Experiment | Pickers ∈ {3, 4, 5} × mean interarrival ∈ {2, 1.5} min; packing and QC unchanged | none |
| Shift | (not specified) | Start empty and idle; accept arrivals for **480 min** (configurable); then finish every accepted order and report the extra time as overtime |
| Queues | (not specified) | FIFO at every station, unlimited space |
| Replications | (not specified) | 30 independent replications per scenario, 95% Student-t intervals |

All times are in **minutes**. The routing, staffing and input distributions above are taken
directly from the official SENG 331 project brief (Project 5: Warehouse Order Picking System) and
are reproduced exactly by `ScenarioConfig`; the right-hand column records only the extra modeling
choices the brief leaves open (shift length, queue discipline, warm-up, replication count).

## Repository layout

```text
.
├── README.md                 you are here
├── simulation_notebook.ipynb THE REQUIRED DELIVERABLE: event graph + inline
│                             SimPy model + metrics + B(t)/Q(t) + CIs + n*
├── event_graph.py / .png     the team's event graph from class (kept unchanged)
├── requirements.txt          Python deps (simpy, numpy, scipy, matplotlib, pytest, jupyter)
├── pyproject.toml            package metadata and pytest settings
├── warehouse_sim/            Python package: the single source of truth
│   ├── __main__.py           command line: python -m warehouse_sim {all,experiment,traces,run}
│   ├── simulation/           WHAT HAPPENS: configuration, random inputs, SimPy model, event trace
│   │   ├── config.py         ScenarioConfig, the six scenarios, capacity arithmetic
│   │   ├── inputs.py         seeded random streams (and fixed inputs for tests)
│   │   ├── model.py          stations, order process, arrival process
│   │   └── trace.py          event recorder and versioned JSON format
│   └── analysis/             WHAT IT MEANS: metrics, replications, intervals, plots, exports
│       ├── metrics.py        cycle time, waits, time-average queues + number-in-system, utilization
│       ├── stats.py          Student-t / paired intervals AND required_replications() for beta
│       ├── experiment.py     6 scenarios × 30 replications → results/ (+ required_replications.csv)
│       ├── plots.py          figures incl. per-station B(t) and per-queue Q(t) time series
│       └── export.py         one JSON trace per scenario for the viewer
├── scripts/_build_notebook.py regenerates simulation_notebook.ipynb programmatically
├── tests/                    pytest verification (hand-calculated case, invariants, reproducibility)
├── results/                  generated experiment output (CSV, summary.md, plots/)
│   └── plots/timeseries/     B_t_*.png (utilization) and Q_t_*.png (queue length) per station
├── viewer/                   3D replay: React + TypeScript + Three.js (Vite)
│   ├── public/traces/        generated traces + index.json (committed so the demo works at once)
│   ├── src/trace/            trace types, loader, playback engine (+ vitest replay tests)
│   ├── src/scene/            procedural warehouse: layout, geometry, Three.js scene
│   ├── src/components/       scenario picker, status, event feed, order inspector, playback bar
│   └── scripts/              browser check and README media capture (Playwright)
└── docs/
    ├── presentation_guide.md step-by-step classroom demo
    ├── model_details.md      implementation notes (SimPy mapping, ties, random numbers, metrics)
    ├── trace_format.md       JSON trace schema
    ├── verification.md       every check and how to run it
    └── media/                screenshots and GIF captured from the running viewer
```

### The required Jupyter notebook

`simulation_notebook.ipynb` is the assignment's required deliverable and contains, in one
place: the **event graph**, a **self-contained SimPy model written inline** (validated to match
the package on the same seed), the **six required performance metrics**, the **B(t) and Q(t)**
plots for every station/queue, the **95% confidence intervals**, and the **required-replication
count n\*** for a target error margin β. Open it with `jupyter notebook simulation_notebook.ipynb`
(install the notebook extra: `pip install -r requirements.txt`).

## Architecture

The Python simulation is the only thing that decides what happens. It writes an event log.
The analysis code and the 3D viewer both read that same log, so a number in a table and a box
in the animation can never disagree.

```mermaid
flowchart LR
  subgraph SIM["Simulation · warehouse_sim/simulation"]
    CFG["config.py<br/>scenario settings"] --> MODEL["model.py<br/>SimPy processes"]
    RNG["inputs.py<br/>seeded random streams"] --> MODEL
    MODEL --> REC["trace.py<br/>event recorder"]
  end
  REC --> LOG[("Event log<br/>seq · t · type · order ·<br/>station · worker · q · busy")]
  LOG --> MET["analysis/metrics.py<br/>per-run measures"]
  MET --> EXP["analysis/experiment.py<br/>6 scenarios × 30 replications"]
  EXP --> OUT["results/<br/>CSV · summary.md · plots"]
  LOG --> EXPORT["analysis/export.py"]
  EXPORT --> JSON[("viewer/public/traces/*.json<br/>schema v1.0.0")]
  JSON --> PB["viewer playback engine<br/>replays events in seq order"]
  PB --> SCENE["Three.js scene + panels"]
```

- **Simulation** exists to produce correct, reproducible events. It knows nothing about plots or 3D.
- **Analysis** exists to turn events into the measures the question needs, with honest intervals.
- **Viewer** exists to make the events visible. It contains no random numbers and no service
  times of its own. It replays the log, checks it against the logged queue and busy counts,
  and draws the result.
- **Docs** explain each part. [docs/model_details.md](docs/model_details.md) has the implementation details.

## Event graph

The team's event graph from class ([event_graph.png](event_graph.png), drawn by
[event_graph.py](event_graph.py)) is the model:

![Event graph of the warehouse](event_graph.png)

The simulation records one extra step that the class graph folds into "End pick" and
"End pack". The **arrival at the next station** is its own event, at the same timestamp
(zero delay), so the trace shows exactly when each queue grows. Only the external arrival
schedules the next external arrival. Packing and QC arrivals come only from the end of the
previous stage, so a finished pick increments the packing queue exactly once.

```mermaid
flowchart TD
  RUN(["Run<br/>Q = 0, B = 0"]) -->|"Exp, mean 2 (first gap)"| A1
  A1["Arrive picking<br/>Q1 + 1"] -->|"Exp, mean 2<br/>(next external order)"| A1
  subgraph PICK["Picking · c1 = 3, 4 or 5 pickers"]
    A1 -->|"0 · if B1 #lt; c1"| S1["Start pick<br/>Q1 − 1, B1 + 1"]
    S1 -->|"Normal(8, 2)"| E1["End pick<br/>B1 − 1"]
    E1 -->|"0 · if Q1 #gt; 0"| S1
  end
  E1 -->|"0"| A2
  subgraph PACK["Packing · 2 packers"]
    A2["Arrive packing<br/>Q2 + 1"] -->|"0 · if B2 #lt; 2"| S2["Start pack<br/>Q2 − 1, B2 + 1"]
    S2 -->|"Uniform(3, 5)"| E2["End pack<br/>B2 − 1"]
    E2 -->|"0 · if Q2 #gt; 0"| S2
  end
  E2 -->|"0"| A3
  subgraph QCS["Quality control · 1 inspector"]
    A3["Arrive QC<br/>Q3 + 1"] -->|"0 · if B3 #lt; 1"| S3["Start QC<br/>Q3 − 1, B3 + 1"]
    S3 -->|"2"| E3["End QC<br/>B3 − 1"]
    E3 -->|"0 · if Q3 #gt; 0"| S3
  end
  E3 -->|"0"| D(["Depart<br/>cycle time recorded"])
```

Edge labels show the delay, then the condition, if any. `c1` is the number of pickers (3, 4 or 5).
`Q` counts orders **waiting**, not in service, and `B` counts busy workers. External arrivals stop
after 480 min. The run then continues until the last order departs.

## One order, step by step: order #24

These rows come straight from the baseline trace
(`viewer/public/traces/p4_ia2.json`: 4 pickers, mean interarrival 2 min, seed 331001,
replication 1). Open <http://localhost:5173/?scenario=p4_ia2&t=55&order=24> and press
**Step to #24's next event** to watch the same rows happen.

| seq | time (min) | event | station | worker | queue after | busy after |
|---:|---:|---|---|---|---:|---:|
| 185 | 55.9245 | arrive (external) | picking | | 2 | 4 / 4 |
| 198 | 58.7723 | start | picking | PICK-1 | 2 | 4 / 4 |
| 233 | 66.2836 | end | picking | PICK-1 | 2 | 3 / 4 |
| 234 | 66.2836 | arrive (from picking) | packing | | 2 | 2 / 2 |
| 245 | 69.6383 | start | packing | PACK-1 | 0 | 2 / 2 |
| 265 | 74.2654 | end | packing | PACK-1 | 1 | 1 / 2 |
| 266 | 74.2654 | arrive (from packing) | QC | | 1 | 1 / 1 |
| 271 | 74.7788 | start | QC | QC-1 | 0 | 1 / 1 |
| 284 | 76.7788 | end | QC | QC-1 | 0 | 0 / 1 |
| 285 | 76.7788 | depart | | | | |

Rows 233 and 234 share a timestamp. The sequence number shows the order: the pick ends, *then*
the order joins the packing queue. When #24 arrives, all 4 pickers are busy and order #23 is
ahead of it. PICK-4 frees up at 56.8597 and takes #23. PICK-1 frees up at 58.7723 and takes #24
at that same instant.

| | Arrive | Start | End | **Wait** = start − arrive | Service = end − start |
|---|---:|---:|---:|---:|---:|
| Picking | 55.9245 | 58.7723 | 66.2836 | **2.85** | 7.51 |
| Packing | 66.2836 | 69.6383 | 74.2654 | **3.35** | 4.63 |
| QC | 74.2654 | 74.7788 | 76.7788 | **0.51** | 2.00 |

**Cycle time** = QC end − external arrival = 76.7788 − 55.9245 = **20.85 min**
= 6.7159 min waiting + 14.1384 min service. The viewer rounds every number to 2 decimals on its
own, so a difference of two rounded numbers there can be off by 0.01.

Because all scenarios share the same random numbers (see below), **order #24 is the same order
in every scenario**, with the same arrival time and the same picking and packing times. That
makes it a clean comparison:

| Scenario (30 orders/h) | Wait for picking | Wait for packing | Wait for QC | Cycle time |
|---|---:|---:|---:|---:|
| 3 pickers (`p3_ia2`) | 7.06 | 1.80 | 0.00 | 22.99 |
| 4 pickers (`p4_ia2`) | 2.85 | 3.35 | 0.51 | 20.85 |
| 5 pickers (`p5_ia2`) | 0.94 | 5.27 | 0.51 | **20.85** |

With 5 pickers, order #24 finishes picking 1.9 min sooner but starts packing at *exactly the
same minute* (69.64). The picking wait it saved became packing wait.

## Metrics and experiment design

All formulas are computed from the event log ([analysis/metrics.py](warehouse_sim/analysis/metrics.py)).
W = 480 min is the arrival window and T_end is the last departure (or W, if later).

| Measure | Definition | Window |
|---|---|---|
| Order cycle time | QC end − external arrival | every order accepted in [0, W), followed to departure |
| Wait / service / time at a stage | start − arrive / end − start / end − arrive | same orders |
| Time-average queue length | Σ (orders waiting × duration) / W | shift [0, W] |
| **Time-average number in system** | Σ over stations of (queue-length × duration + busy-workers × duration) / W | shift [0, W] |
| Utilization | busy worker-minutes / (workers × W) | shift [0, W] (a whole-run version over [0, T_end] is also in the CSV) |
| Completed by closing | orders departed by W | at W |
| Remaining at closing | accepted − completed by closing | at W |
| Overtime | max(0, last departure − W) | after W |

The **time-average number in system** is a direct, trace-based measure (queue lengths plus busy
workers integrated over the shift), not a Little's-Law inference; by construction it agrees with
throughput × cycle time across the six scenarios.

**Required-replication analysis for an error margin β** ([analysis/stats.py](warehouse_sim/analysis/stats.py)
`required_replications`, [analysis/experiment.py](warehouse_sim/analysis/experiment.py)
`replication_requirements`): for each queue-delay measure we report the pilot replication count,
the pilot 95% half-width, a target β (default 10% of the mean), and `n* = ceil((t·s/β)²)` iterated
to a fixed point — the replication count that would shrink the half-width to β. Output:
`results/required_replications.csv` and a section in `results/summary.md`.

**Adjusting the intervals (sensitivity check).** To show the intervals actually tighten with more
replications — not just predict it — the experiment was re-run at **150 replications** into the
separate folder `results_n150/` (the main `results/` is untouched). Over 30→150 replications the
95% half-widths shrink by ≈2× (theory: √5 ≈ 2.24×) with unchanged point estimates; see
[results_n150/README.md](results_n150/README.md) for the full table.

**B(t) and Q(t) plots**: `analysis/plots.py` (`plot_station_timeseries`) writes one B(t) busy-server
step plot and one Q(t) queue-length step plot per station to `results/plots/timeseries/`.

**Experiment design** ([analysis/experiment.py](warehouse_sim/analysis/experiment.py)):

- 6 scenarios × **30 independent replications**. Replication *r* uses seed `331000 + r`
  (`results/seeds.csv`).
- **Common random numbers, paired by replication.** All six scenarios in replication *r* use the
  same seed. Separate streams for arrivals, picking and packing mean order *k* gets the same
  draws everywhere. At mean 1.5 every gap is exactly 0.75 × the gap at mean 2.
- Each replication gives one number per measure, for example its mean cycle time. Intervals are
  **95% Student-t intervals across the 30 replication values**. Individual orders are never
  pooled, because orders in one run are not independent.
- Paired comparisons (3→4, 4→5, 3→5 pickers at the same demand) use the 30 replication-level
  **differences** (`results/paired_differences.csv`).

Raw results: `results/replications.csv` (one row per scenario × replication).
Summary: `results/summary.csv` (mean, sd, half-width, CI per scenario × measure) and
[results/summary.md](results/summary.md).

## Capacity check before simulating

Nominal capacity = workers × 60 / mean service time.

| Stage | Baseline capacity | Demand at mean 2 min | Demand at mean 1.5 min |
|---|---|---|---|
| Picking (4 pickers, 8 min) | 4 × 60/8 = **30/h** (3 pickers: 22.5, 5 pickers: 37.5) | 30/h | 40/h |
| Packing (2 packers, mean 4 min) | 2 × 60/4 = **30/h** | 30/h | 40/h |
| QC (1 inspector, 2 min) | 1 × 60/2 = **30/h** | 30/h | 40/h |

In the baseline **all three stages have exactly the same nominal capacity, equal to demand**
(ρ = 1). The single QC inspector is not a bottleneck just because they work alone: they can
inspect as many orders per hour as the two packers can pack. At 40 orders/h every stage is
overloaded (ρ = 1.33) unless it gets more staff, and only picking does in this experiment.
With ρ ≥ 1 there is no long-run steady state. The results below describe **one 8-hour shift
starting empty** and should not be read as long-run averages.

## Results

All values are means over 30 replications ± the 95% half-width. Full tables:
[results/summary.md](results/summary.md).

> **Reading these numbers.** Every time-average below is over **one finite shift, [0, W] with
> W = 480 min**, starting empty — **not** a long-run steady state. Four of the six scenarios run at
> offered load **ρ ≥ 1.33** (picking or every stage overloaded), where no stationary distribution
> exists; their queues grow through the shift. Treat the figures as *"one 8-hour day"* averages, not
> long-run limits.

| Scenario | Mean cycle time (min) | Wait: picking | Wait: packing | Wait: QC | Done by closing | Overtime (min) |
|---|---:|---:|---:|---:|---:|---:|
| `p3_ia2`: 3 pickers, 30/h | 91.44 ± 7.51 | 76.66 ± 7.50 | 0.41 ± 0.02 | 0.40 ± 0.01 | 173.6 of 236.5 | 166.3 ± 13.6 |
| `p4_ia2`: 4 pickers, 30/h (baseline) | 31.79 ± 3.37 | 13.25 ± 2.97 | 3.25 ± 0.67 | 1.32 ± 0.21 | 217.4 of 236.5 | 38.5 ± 6.6 |
| `p5_ia2`: 5 pickers, 30/h | 29.76 ± 3.22 | 2.27 ± 0.49 | 11.62 ± 2.65 | 1.90 ± 0.40 | 218.8 of 236.5 | 35.2 ± 6.5 |
| `p3_ia1.5`: 3 pickers, 40/h | 194.30 ± 9.21 | 179.51 ± 9.19 | 0.41 ± 0.02 | 0.39 ± 0.01 | 175.2 of 316.8 | 376.7 ± 19.0 |
| `p4_ia1.5`: 4 pickers, 40/h | 98.45 ± 6.34 | 76.91 ± 6.60 | 5.40 ± 0.91 | 2.15 ± 0.31 | 227.8 of 316.8 | 179.3 ± 12.8 |
| `p5_ia1.5`: 5 pickers, 40/h | 95.28 ± 6.16 | 21.29 ± 4.05 | 56.93 ± 2.97 | 3.08 ± 0.50 | 229.7 of 316.8 | 173.9 ± 12.3 |

| Scenario | Time-avg queue, shift: picking / packing / QC | Utilization, shift: picking / packing / QC |
|---|---|---|
| `p3_ia2` | 28.64 / 0.15 / 0.14 | 98.4% / 73.0% / 72.5% |
| `p4_ia2` | 6.37 / 1.47 / 0.59 | 93.5% / 91.7% / 90.8% |
| `p5_ia2` | 1.12 / 5.41 / 0.85 | 77.6% / 92.5% / 91.3% |
| `p3_ia1.5` | 66.97 / 0.15 / 0.15 | 99.3% / 73.7% / 73.2% |
| `p4_ia1.5` | 38.14 / 2.33 / 0.91 | 98.7% / 96.3% / 95.1% |
| `p5_ia1.5` | 13.02 / 24.97 / 1.27 | 96.4% / 97.3% / 95.9% |

**Time-average number of orders in the system** over the shift [0, W] (queue + in service at all
three stations; a direct trace-based measure, agreeing with throughput × cycle time):

| Scenario | Time-avg orders in system |
|---|---:|
| `p3_ia2`: 3 pickers, 30/h | 34.07 ± 3.02 |
| `p4_ia2`: 4 pickers, 30/h (baseline) | 14.91 ± 1.78 |
| `p5_ia2`: 5 pickers, 30/h | 14.03 ± 1.70 |
| `p3_ia1.5`: 3 pickers, 40/h | 72.44 ± 3.57 |
| `p4_ia1.5`: 4 pickers, 40/h | 48.21 ± 3.33 |
| `p5_ia1.5`: 5 pickers, 40/h | 46.99 ± 3.26 |

**Paired differences when adding a picker** (mean change, 95% CI from the 30 paired
differences; every interval below excludes 0):

| Demand | Change | Cycle time | Picking wait | Packing wait | QC wait | Overtime |
|---|---|---:|---:|---:|---:|---:|
| 30/h | 3 → 4 | **−59.65** [−64.57, −54.73] | −63.41 | +2.84 | +0.92 | −127.84 |
| 30/h | 4 → 5 | **−2.04** [−2.51, −1.56] | −10.99 [−13.56, −8.41] | **+8.37** [+6.03, +10.71] | +0.58 | −3.28 |
| 40/h | 3 → 4 | **−95.85** [−99.25, −92.44] | −102.60 | +4.99 | +1.76 | −197.41 |
| 40/h | 4 → 5 | **−3.17** [−4.04, −2.30] | −55.63 [−58.87, −52.38] | **+51.53** [+48.63, +54.43] | +0.93 | −5.35 |

![Where an average order spends its time](results/plots/time_breakdown.png)

![Queue length over time, one replication per scenario](results/plots/queue_over_time.png)

More figures: [cycle time with CIs](results/plots/cycle_time_ci.png),
[time-average queues](results/plots/queue_avg_shift.png),
[utilization](results/plots/utilization_shift.png).

### What changes when a picker is added

**3 → 4 pickers at 30 orders/h: the delay really shrinks.** With 3 pickers, picking capacity
(22.5/h) is below demand (30/h). The picking queue grows all shift (57 orders waiting at closing
on average), pickers are 98% busy, and packers and QC are starved at 73%. The 4th picker removes
that shortfall. Mean cycle time falls by 59.7 min and overtime by 128 min. Packing and QC waits
rise by only 2.8 and 0.9 min.

**4 → 5 pickers at 30 orders/h: the delay mostly moves.** With 4 pickers every stage is at
capacity. The 5th picker shortens the *picking* queue (−5.3 orders on average, wait −11.0 min)
but packing now receives orders faster than two packers can always clear them. The packing
queue grows (+3.9 orders, wait +8.4 min). The net gain in *total* cycle time is 2.0 min (6%).
It is statistically real thanks to the paired design, but small. Note that the two unpaired
intervals (31.79 ± 3.37 and 29.76 ± 3.22) overlap. Only the paired comparison shows the
difference is not zero.

**3 → 4 pickers at 40 orders/h:** the largest gain (−95.9 min). Picking is still overloaded with
4 pickers (ρ = 1.33): 38 orders wait at picking on average and 77 at closing.

**4 → 5 pickers at 40 orders/h: the line moves almost one-for-one to packing.** Picking wait
falls 55.6 min and packing wait rises 51.5 min. The packing queue at closing jumps from 3.8 to
52.6 orders. Cycle time improves by only 3.2 min, and orders completed by closing rise by only
1.9. Five pickers can pick 37.5 orders/h, but packing can still handle only 30/h.

### Where the bottleneck is

Queue growth, waits and utilization together point to **picking** with 3 pickers, and with 4
pickers at 40/h. They point to **packing** once there are 5 pickers. QC is never where the line
builds. Its utilization tracks packing's (91–96% with 4 or 5 pickers) because it has the same
30/h capacity and is fed by packing's output, which can never exceed 30/h. Its service time is constant, so its
queue stays short: the mean QC wait is at most 3.1 min in every scenario.

In the baseline the picking queue is still the longest, even though all capacities are equal.
Picking is the most variable stage (random arrivals plus Normal(8, 2) service, versus the narrow
Uniform(3, 5) at packing and a constant 2 min at QC), and variability is what builds queues
when ρ is near 1.

### Answer

Adding a picker reduces total cycle time **only while picking is the binding constraint**. The
4th picker does that. The 5th picker mainly **moves the waiting line from picking to packing**,
not to QC: at 30/h it saves 11.0 min of picking wait but adds 8.4 min of packing wait, and at
40/h it saves 55.6 but adds 51.5. A shorter picking queue is not the same as a shorter cycle
time. The model points to packing as the next constraint, but we did not simulate extra packers.

## Limitations

- One shift that starts empty, with no warm-up period. Many scenarios run at ρ ≥ 1, so the
  numbers depend on the 480-minute window (our assumption). A longer window gives larger queues.
- No travel or transfer time, no batching, breaks, absences or failures. Workers are identical,
  queues are unlimited and FIFO, and picking time does not depend on order size.
- Normal(8, 2) is truncated at zero. This is harmless in practice: no draw was rejected in any
  of the 180 runs.
- Intervals rely on the replication means being approximately normal (30 replications).
- The six viewer traces are single replications (seed 331001). They illustrate the behavior.
  The conclusions come from the 30-replication experiment.

## Verification

Full list and instructions: [docs/verification.md](docs/verification.md).

- **Hand-calculated case** (`tests/test_deterministic.py`): one worker per stage, orders at 0 and 1,
  durations 8/4/2. Order A departs at 14; order B waits 7 min for picking and departs at 22
  (cycle 21). The model, the exact event sequence and the exported JSON all agree.
- **Invariants on 20 random runs** (`tests/test_invariants.py`): capacity never exceeded, queues
  never negative, logged q/busy equal the rebuilt state, a worker never serves two orders,
  every order visits each stage exactly once in route order, FIFO, no waiting while a worker
  is idle, and every accepted order departs.
- **Reproducibility** (`tests/test_reproducibility.py`): the same seed gives the identical trace,
  common random numbers hold, and the committed viewer traces equal freshly generated ones.
- **Metric identities** (`tests/test_inputs_and_metrics.py`): Little's-law area identity,
  queue area = total wait, input distributions, t-intervals and paired intervals.
- **Viewer**: `npm test` replays all six traces through the playback engine (19 tests).
  `npm run check:browser` drives the built app in Chromium: stepping, pause, scenario switching,
  click-to-inspect, cameras, simple mode, and final counts for all six scenarios (19 checks).

Results of this run: 191 pytest tests passed, 19 vitest tests passed, production build OK,
19 browser checks passed.

## How to present this in class

A five-minute script with exact links is in
[docs/presentation_guide.md](docs/presentation_guide.md). In short:

1. **Open the baseline** (`p4_ia2`) and point out the five areas, the colour per stage, and the
   live counts on the right.
2. **Follow one order:** type `24` in *Find order* and use *Step to #24's next event*. Pause
   when it waits at picking (2.85 min) and again at packing (3.35 min). Point at the event feed
   to show that "end pick" and "arrive packing" share a timestamp but keep their logged order.
3. **Compare 3 versus 5 pickers at the same demand:** switch scenarios with the clock unchanged.
   The same order #24 waits 7.06 min at picking with 3 pickers, but 0.94 min at picking and
   5.27 min at packing with 5. Its cycle time does not change from 4 to 5 pickers.
4. **Show the big picture** at 40/h, minute 470: 3 pickers gives 153 orders waiting at picking
   and an idle QC desk. 5 pickers gives 40 at picking and 57 at packing.
5. **Answer the question** with the paired table above: the delay did not disappear. It moved
   to packing.

| 3 pickers, 40 orders/h, minute 470 | 5 pickers, 40 orders/h, minute 470 |
|---|---|
| ![3 pickers: long picking queue, QC idle](docs/media/compare-p3-40h.png) | ![5 pickers: the line has moved to packing](docs/media/compare-p5-40h.png) |
