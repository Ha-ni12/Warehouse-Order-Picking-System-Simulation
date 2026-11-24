# Model implementation notes

These notes explain *how* the code implements the model. The README explains *what* was
modeled and what the results mean.

## SimPy structure (`warehouse_sim/simulation/model.py`)

| Concept | Code |
|---|---|
| Station queue + workers | `Station`: a `simpy.Store` holding the IDs of **free** workers, plus counters `queue_length` (Q) and `busy` (B) |
| An order's journey | `WarehouseModel.order_journey`: one SimPy process per order |
| External arrivals | `WarehouseModel.external_arrivals`: one process that creates orders |
| Closing the window | `WarehouseModel.close_arrivals`: logs `arrivals_closed` at W |
| Event log | `TraceRecorder` in `trace.py` |

For each station an order does:

```python
station.queue_length += 1;  log("arrive")          # Q += 1
worker = yield station.free_workers.get()           # wait (maybe 0 min) for a free worker
station.queue_length -= 1; station.busy += 1; log("start")
yield env.timeout(service_time)
station.busy -= 1; log("end")
station.free_workers.put(worker)                    # hand the worker back
```

**Why a `Store` of worker IDs instead of `simpy.Resource`?** The viewer needs to know *which*
worker serves an order. SimPy serves pending `get()` requests strictly in the order they were
made, so the queue is FIFO. A worker that is put back is handed to the first waiting order
**at the same simulation time**. That is the `{Q > 0}` edge from "End" back to "Start" in the
event graph. Free workers are reused in the order they became free, so the longest-idle worker
goes first.

**Only external arrivals schedule the next external arrival.** `external_arrivals` is the only
code that creates orders. Packing and QC arrivals are the next lines of `order_journey` after
`end`, so a finished pick produces exactly one packing arrival.

### Ties at the same timestamp

Many events share a time. For example, when a pick ends while another order is waiting:

```
seq n    end    picking  order A  PICK-1      (B1 − 1)
seq n+1  arrive packing  order A              (Q2 + 1)
seq n+2  start  packing  order A  PACK-x      (only if a packer is free)
seq n+3  start  picking  order B  PICK-1      (Q1 − 1, B1 + 1)
```

The exact interleaving is SimPy's event order. It does not change any time or measure, and it
is always recorded in `seq`. The viewer and the metrics replay events in `seq` order, never by
time alone.

### Arrival window and draining

The arrival process draws the next gap. It stops if `now + gap ≥ W`, so only orders arriving
strictly before W are accepted. `env.run()` has no time limit: the run ends when the last
accepted order departs. `run_end` is logged at `max(last departure, W)`.

## Random numbers (`warehouse_sim/simulation/inputs.py`)

- `numpy.random.SeedSequence(seed).spawn(3)` gives three independent PCG64 streams: arrivals,
  picking and packing. QC is constant and uses no stream.
- An order's picking and packing times are drawn **once, when it arrives**, in arrival order.
  Order *k* therefore always gets the *k*-th draw of each stream.
- `rng.exponential(scale=mean)` uses the **mean** (1/rate). numpy computes it as
  mean × standard exponential, so the 1.5-minute scenarios use exactly 0.75 × the 2-minute gaps.
- Picking: `normal(8, 2)`, redrawn while ≤ 0 (a truncated normal). `rejected_pick_draws`
  counts redraws; it was 0 in all 180 experiment runs.
- `FixedInputs` replaces the random streams with explicit arrival times and durations for the
  hand-calculated test.

### Common random numbers

Replication *r* uses seed `base_seed × 1000 + r` (default base seed 331) in **all six
scenarios**. Within one demand level, order *k* has the same arrival time and the same service
times whether there are 3, 4 or 5 pickers. That is why order #24 can be followed across
scenarios in the viewer. Pairing removes most run-to-run noise from scenario differences, so
the paired intervals in `results/paired_differences.csv` are much narrower than the gap
between two unpaired intervals would suggest. Different replications use different seeds and
are independent.

## Metrics (`warehouse_sim/analysis/metrics.py`)

Everything is computed from the event list:

- `order_timelines(events)` rebuilds each order's arrive/start/end times per station.
- `time_weighted_totals(events, t0, t1)` walks the events in `seq` order and integrates the
  number waiting and the number busy at each station over [t0, t1]. The state is rebuilt from
  event *types*, not from the logged `q`/`busy` columns, which gives an independent check of
  those columns.
- `run_metrics(events, config)` returns all replication-level measures with explicit windows:
  `_shift` means [0, W]; `_run` means [0, T_end]; order-based measures use every accepted order.

Identities checked by the tests:

- Area under the number-in-system curve over [0, T_end] = sum of all cycle times (Little's law
  for a finite run that starts and ends empty).
- Area under the queue curve at a station = sum of waits there; area under the busy curve =
  sum of service times.

## Statistics (`warehouse_sim/analysis/stats.py`)

`t_interval(values)`: mean ± t(0.975, n−1) · s/√n over replication values.
`paired_difference_interval(a, b)`: the same interval applied to `b − a` replication by
replication.

## Viewer (`viewer/src`)

| File | Responsibility |
|---|---|
| `trace/load.ts` | fetch and validate a trace (schema, major version, minutes, seq order) |
| `trace/playback.ts` | `Playback`: rebuilds queues, worker assignments and order status by applying events; `stepForward`, `stepBack`, `advanceTo(t)`, `seekTime(t)`; cross-checks every event against the logged `q`/`busy` |
| `scene/layout.ts` | floor plan: zones, racks, benches, FIFO queue slots, pallet slots |
| `scene/builders.ts` | procedural geometry (racks, benches, desk, pallets, trucks, people) |
| `scene/WarehouseScene.ts` | Three.js renderer, cameras, labels; each frame it moves boxes toward where the playback state says they belong |
| `components/*` | scenario picker, config card, status, event feed, order inspector, playback bar |

The display clock moves at *speed* simulated minutes per real second. Speed changes only how
fast the clock moves on screen, never the event times. Box movement between stations is a
display tween and adds no simulated time. A picker's walk into the aisle is a function of
(clock − start) / (end − start) taken from the trace. Seeking backwards replays the events from
the start, which takes a few milliseconds for 3,400 events.

`window.__warehouseViewer` exposes the playback engine and scene read-only, for the automated
browser check.
