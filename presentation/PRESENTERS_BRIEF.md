# PRESENTER'S BRIEF — Warehouse Order Picking System (SENG 331, Project 5)

Read this once end-to-end. It explains **the whole project in plain language**, what every
slide means, and what to say. The deck is
`presentation/Warehouse_Order_Picking_Presentation.pptx` (14 slides, speaker notes on each).

---

## 0. The 30-second mental model (memorise this)

> "We simulate a warehouse where every order goes **picking → packing → QC**, each stage has a
> queue and a fixed number of workers, and orders arrive and get served at random. We run the
> simulation thousands of times-worth of orders across **6 scenarios** (3/4/5 pickers × two
> demand levels), measure the performance, and find **where the bottleneck is**. The headline:
> the 4th picker helps a lot; the 5th picker mostly just **moves the queue to packing**."

If you can say that sentence calmly, you already own the presentation.

---

## 1. What the project *is* (the concept)

This is a **discrete-event simulation (DES)**. The idea of DES:

- The world only changes at **discrete moments** (an order arrives, a worker starts, a worker
  finishes, an order departs). Nothing happens "in between."
- We jump from event to event. That's why it's fast — we don't simulate every tiny time step.
- **SimPy** is the Python library that manages the event calendar (the "clock" and the queue of
  scheduled events) for us.

Why simulate instead of just using a formula? Because the system is a **tandem queue with random
arrivals and random service times** and it runs at high load (ρ≈1). Closed-form queueing formulas
are unreliable there. Simulation gives us honest numbers.

---

## 2. The model (slide 2)

```
order arrives → [ PICKING: 4 workers ] → [ PACKING: 2 workers ] → [ QC: 1 inspector ] → departs
```

- Each stage: **one FIFO queue** + **identical workers**.
- An order visits all three stages, in that order, exactly once.
- When a worker finishes, the next waiting order starts **immediately** (zero transfer time).
- That's it. Simple system, subtle behaviour.

**Why it's interesting:** all three stages have the *same* nominal capacity (30/hour). So which one
is the bottleneck? The answer is not obvious — and it *changes* depending on staffing. That's the
whole point of the project.

---

## 3. The inputs (slide 3) — these are FIXED by the brief

| What | Distribution | Meaning |
|---|---|---|
| Order arrival | Exponential, mean **2 min** | Random gaps; 30 orders/hour on average |
| Picking time | Normal(8, 2) min | Mean 8, std 2 |
| Packing time | Uniform(3, 5) min | Anywhere 3–5 |
| QC time | Constant **2 min** | Always exactly 2 |

Plus our assumptions (state them if asked): a **480-minute shift** (8 hours) that starts empty,
then finishes the backlog as overtime; **30 replications** per scenario.

**Why exponential arrivals matter:** exponential gaps = a Poisson arrival process = the standard
"random customers" model. Sometimes 2 orders arrive back-to-back, sometimes there's a long gap. That
randomness is what creates queues even when capacity equals demand.

---

## 4. The event graph (slide 4) — Requirement 1

The event graph is the **blueprint** of a DES. It's a flowchart where:

- **Nodes (circles)** = events: *arrive*, *start service*, *end service*, *depart*.
- **Arrows** = what happens next, labelled with the **delay** before the next event and any
  **condition**.

Reading it: an order *arrives* at picking (queue +1). If a picker is free, it *starts* (queue −1,
busy +1) and after the Normal(8,2) delay it *ends* (busy −1). At the same instant it *arrives* at
packing. Etc. External arrivals keep coming until 480 min, then stop.

**Say:** "This is our event graph from class. Every stage has the same three-event pattern:
arrive → start → end, with the delay label showing that stage's distribution."

---

## 5. The SimPy implementation (slide 5) — Requirement 2

Map the event graph to SimPy vocabulary:

| Event-graph idea | SimPy object |
|---|---|
| The clock | `simpy.Environment()` |
| The pool of N workers at a station | `simpy.Resource(env, capacity=N)` |
| One order's journey | `env.process(order_process(...))` |
| "service takes 8 min" | `yield env.timeout(8.0)` |
| "wait for a free worker, FIFO" | `with res.request() as req: yield req` |
| Record what happened | append to an event log |

Each order is a **coroutine** that pauses at each `yield`. SimPy runs them in time order. Every
state change is logged, and **the analysis and the 3D viewer both read that same log** — so a number
in a table and a box in the animation can never disagree.

**Robustness talking point:** 191 automated tests (a hand-calculated 2-order case, invariants like
"capacity never exceeded" and "queues never negative", and reproducibility with fixed seeds).

---

## 6. The six metrics (slide 6) — the outputs

1. **Average delay in each queue** — how long orders wait before being served, per stage.
2. **Average time in system** — cycle time: arrival → departure.
3. **Time-average number in each queue** — Q(t) averaged over the shift.
4. **Time-average number in system** — queue + in-service, summed over stages.
5. **Server utilization per stage** — fraction of time workers are busy.
6. **B(t) and Q(t) plots** — busy servers and queue length, drawn over time, per stage.

All are computed **from the event log**, not from hidden model variables — so they're auditable.

---

## 7. B(t) and Q(t) plots (slide 7)

- **B(t)** = "how many servers are busy at time t" (a step function). Capacity line shows the
  maximum. Flat at the top = saturated.
- **Q(t)** = "how many orders are waiting at time t" (a step function). Rising line = backlog
  building = trouble.

The slide shows picking; the same pair exists for packing and QC in `results/plots/timeseries/`.
These plots are how you *see* a bottleneck: the stage whose Q(t) climbs and whose B(t) is pinned at
capacity is the constraint.

---

## 8. The statistics (slide 8) — Requirement 3

Why 30 replications? Because **one run is one noisy sample**. We need many to put a confidence
interval on each average.

- **30 independent replications** per scenario, each with a different seed.
- **95% Student-t confidence interval** on the average delay, computed from the 30 replication means.
  (We never pool individual orders — orders within one run are correlated.)
- **Common random numbers:** every scenario uses the *same* seeds, so scenario *r* sees the *same
  random orders*. That makes pickers-comparisons **paired** and far more precise.
- **Required replications for error margin β:**
  `n* = ⌈(t·s/β)²⌉`, iterated to a fixed point (Law & Kelton). This is the "how many runs do I need
  for a given precision?" calculation the brief asks for. We report it per metric in
  `results/required_replications.csv`.

**If asked "did you actually re-run at n\*?"** — be honest: the report gives the projected
half-width at n*, and the required count; a full re-run to n* is future work.

---

## 9. Capacity check (slide 9) — why queues form at "balanced" load

Capacity per stage = workers × 60 / mean service time:

- Picking: 4 × 60/8 = **30/h**
- Packing: 2 × 60/4 = **30/h**
- QC: 1 × 60/2 = **30/h**

Demand at the baseline = **30/h**. So every stage has **ρ = 1** (offered load = capacity). Yet
queues still build — because of *randomness* (variability inflates queues near ρ = 1). This is why
we must read results as **one finite shift**, not a long-run steady state. At 40/h every stage is
overloaded (ρ = 1.33).

---

## 10. Results (slide 10) — the numbers

Cycle time (mean ± 95% half-width), baseline 4 pickers = **31.8 min**.

| Scenario | Cycle time | Pick wait | Pack wait | QC wait |
|---|---|---|---|---|
| 3 pickers, 30/h | 91.4 | 76.7 | 0.4 | 0.4 |
| **4 pickers, 30/h** | **31.8** | 13.3 | 3.3 | 1.3 |
| 5 pickers, 30/h | 29.8 | 2.3 | 11.6 | 1.9 |
| 3 pickers, 40/h | 194.3 | 179.5 | 0.4 | 0.4 |
| 4 pickers, 40/h | 98.5 | 76.9 | 5.4 | 2.2 |
| 5 pickers, 40/h | 95.3 | 21.3 | 56.9 | 3.1 |

**Read one column down** (30/h): as pickers go 3→4→5, picking wait **falls** (76.7→13.3→2.3) but
packing wait **rises** (0.4→3.3→11.6). The cycle time drops sharply 3→4 then almost flattens 4→5.
That's the bottleneck moving.

---

## 11. The key finding (slide 11) — your punchline

- **3 → 4 pickers (30/h):** picking was the bottleneck → cycle time **−59.7 min** [−64.6, −54.7].
  Big, real win.
- **4 → 5 pickers (30/h):** picking wait −11.0, but packing wait **+8.4** → cycle time only
  **−2.0 min** [−2.5, −1.6]. Real but tiny.
- **4 → 5 pickers (40/h):** picking wait −55.6, packing wait **+51.5** → cycle time −3.2. The line
  moved almost one-for-one to packing.
- **QC is never the bottleneck** — one inspector has the same 30/h capacity and constant service,
  so its queue stays short.

**The one sentence:** *"A shorter picking queue is not the same as a shorter cycle time — past the
picking constraint, the wait just moves to packing."*

---

## 12. The 3D bonus (slide 12)

React + Three.js viewer that **replays the real event log** (it simulates nothing itself). You can
play, step event-by-event, click any order to inspect it, and switch scenarios live. It makes the
invisible visible: you *see* order #24 wait at picking, then at packing.

**Demo if you can:** open the viewer, press Space, click a box. If you can't demo live, the
screenshot + GIF in the repo tell the story.

---

## 13. Limitations (slide 13) — say these yourself, it wins marks

- One finite 8-hour shift, starts empty, no warm-up period.
- Scenarios with ρ ≥ 1 have no steady state — results are finite-shift, not long-run.
- No travel time, batching, breaks, or machine failures.
- Normal(8,2) truncated at zero (negligible — zero draws rejected in 180 runs).

Being upfront about limitations signals maturity. Don't hide them.

---

## 14. The five questions you WILL be asked (slide 14 — for you, don't show)

1. **Why queue at baseline if capacity = demand?**
   → ρ = 1 with random arrivals/service → queues grow. Picking is the most variable stage.
2. **Is 480 min from the brief?**
   → No, our assumption (one shift). Configurable: `--window 600`.
3. **Why 30 replications?**
   → Pilot size; orders in a run are correlated, so we use replication means, not pooled orders.
4. **Overlapping CIs but still a significant difference?**
   → Common random numbers → paired differences; that interval is narrow ([−2.5, −1.6]).
5. **Why is QC never the bottleneck?**
   → Same 30/h capacity as packing + constant 2-min service → short queue.

---

## 15. Timing plan (≈ 8–10 minutes)

| Time | Slides | Do |
|---|---|---|
| 0:00–0:40 | 1–2 | Title, the system and route |
| 0:40–2:00 | 3–5 | Inputs, event graph, SimPy mapping |
| 2:00–3:30 | 6–7 | The six metrics + B(t)/Q(t) |
| 3:30–5:00 | 8–9 | Statistics (reps, CIs, n*), capacity check |
| 5:00–7:00 | 10–11 | Results table + the bottleneck finding |
| 7:00–8:00 | 12 | 3D bonus demo |
| 8:00–9:00 | 13 | Limitations + conclusions |
| Q&A | 14 (in head) | Answer the five |

---

## 16. Pre-class checklist

- [ ] Open `presentation/Warehouse_Order_Picking_Presentation.pptx` and skim speaker notes.
- [ ] (Optional live demo) `cd viewer && npm run build && npm run preview` → http://localhost:4173
- [ ] Keep `results/plots/time_breakdown.png` and the results table open in a tab.
- [ ] Know your **one-sentence summary** cold.
- [ ] Rehearse the 5 Q&A answers out loud once.

You're ready. The project is solid — you just need to tell its story confidently.
