# Trace format (schema `warehouse-order-picking-trace`, version 1.0.0)

The simulation writes one JSON file per run; the viewer reads only these files. Generate them
with `python -m warehouse_sim traces` (or `all`). Writer: `warehouse_sim/simulation/trace.py`
and `warehouse_sim/analysis/export.py`. Reader: `viewer/src/trace/load.ts`.

## File layout

```jsonc
{
  "schema": "warehouse-order-picking-trace",
  "schema_version": "1.0.0",          // the viewer accepts any 1.x
  "generator": { "package": "warehouse_sim", "version": "1.0.0", "simpy": "4.1.2", "python": "3.14.7" },
  "time_unit": "minutes",
  "scenario": {                        // ScenarioConfig.to_dict()
    "scenario_id": "p4_ia2", "label": "...",
    "pickers": 4, "packers": 2, "qc_inspectors": 1,
    "mean_interarrival_min": 2.0, "arrival_rate_per_min": 0.5, "arrival_rate_per_hour": 30.0,
    "arrival_window_min": 480.0,
    "pick_mean_min": 8.0, "pick_sd_min": 2.0, "pack_min_min": 3.0, "pack_max_min": 5.0, "qc_time_min": 2.0
  },
  "run": {
    "seed": 331001, "replication": 1,
    "arrival_window_min": 480.0, "end_time_min": 530.87, "orders_accepted": 248,
    "rejected_pick_draws": 0,
    "initial_state": "empty system, all workers idle",
    "first_arrival": "after one sampled interarrival time",
    "queue_discipline": "FIFO at every station",
    "transfer_time_min": 0.0,
    "worker_choice": "the worker who has been idle longest takes the next order",
    "picking_nonpositive_draws": "rejected and redrawn (truncated normal)"
  },
  "stations": [
    { "id": "picking", "label": "Picking", "workers": ["PICK-1", "PICK-2", "PICK-3", "PICK-4"] },
    { "id": "packing", "label": "Packing", "workers": ["PACK-1", "PACK-2"] },
    { "id": "qc", "label": "Quality control", "workers": ["QC-1"] }
  ],
  "event_types": ["run_start", "arrive", "start", "end", "depart", "arrivals_closed", "run_end"],
  "event_fields": { "seq": "...", "t": "...", "...": "..." },   // the descriptions below
  "events": [ /* see below */ ],
  "summary": { /* run_metrics() for this run; for display only */ }
}
```

## Events

Events are stored in the exact order SimPy executed them. `seq` is the array index.

| Field | Meaning |
|---|---|
| `seq` | 0, 1, 2, …, strictly increasing. **Breaks ties between events with the same `t`.** |
| `t` | Simulation time in minutes (full float precision, so files round-trip exactly) |
| `type` | `run_start`, `arrive`, `start`, `end`, `depart`, `arrivals_closed`, `run_end` |
| `order` | Order ID (1, 2, …, in external-arrival order); `null` for run-level events |
| `station` | `picking`, `packing`, `qc`; `null` for `depart` and run-level events |
| `worker` | `PICK-n`, `PACK-n`, `QC-n` for `start` and `end`; otherwise `null` |
| `source` | For `arrive`: `external`, `picking` or `packing` (where the order came from) |
| `q` | Orders **waiting** in this station's queue right after the event |
| `busy` | Busy workers at this station right after the event |

State changes:

| type | effect on the station |
|---|---|
| `arrive` | q + 1 (the order joins the FIFO queue once) |
| `start` | q − 1, busy + 1 (leaves the queue, takes one worker) |
| `end` | busy − 1 (worker released; the order moves on at the same `t`) |
| `depart` | none (the order leaves the system after QC) |

Example: order #24 moving from picking to packing in the baseline trace:

```json
{"seq":233,"t":66.28358229469083,"type":"end","order":24,"station":"picking","worker":"PICK-1","source":null,"q":2,"busy":3}
{"seq":234,"t":66.28358229469083,"type":"arrive","order":24,"station":"packing","worker":null,"source":"picking","q":2,"busy":2}
```

## Rebuilding the state

Apply events in `seq` order, starting from empty queues and idle workers. After event *n* the
rebuilt queue length and busy count at `station` must equal `q` and `busy`. The viewer checks
this for every event (the "✓ Trace check" line), and so does
`tests/test_invariants.py::test_logged_state_matches_rebuilt_state_and_capacity`.

## `index.json`

`viewer/public/traces/index.json` lists the available traces (scenario ID, file, staffing,
mean interarrival, seed, replication, number of orders and events) and the default scenario.

## Compatibility

Any change that would break an older reader bumps the major version. The viewer refuses files
with another major version, or with `time_unit` other than `minutes`.
