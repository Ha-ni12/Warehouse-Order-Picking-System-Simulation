# Verification

How we checked that the model, the analysis and the viewer are right, and how to re-run each
check. All commands run from the repository root unless noted.

| Check | Command | Last result |
|---|---|---|
| Model and analysis tests | `python -m pytest` | 191 passed (Python 3.14.7; also 3.12.15) |
| Experiment runs end to end | `python -m warehouse_sim all` | about 3 s (first run longer while matplotlib builds its font cache); outputs in `results/` and `viewer/public/traces/` |
| Viewer playback tests | `cd viewer && npm test` | 19 passed |
| Viewer type check + production build | `cd viewer && npm run build` | OK |
| Viewer in a real browser | `cd viewer && npm run build && npm run check:browser` | 19 checks passed |

## 1. Hand-calculated case (`tests/test_deterministic.py`)

One worker per stage. Order A arrives at minute 0 and order B at minute 1. Both take 8 min
picking, 4 min packing and 2 min QC.

| | Picking | Packing | QC | Departs | Cycle |
|---|---|---|---|---|---|
| A | 0 → 8 | 8 → 12 | 12 → 14 | **14** | 14 |
| B | waits 1 → 8 (**7 min**), 8 → 16 | 16 → 20 | 20 → 22 | **22** | **21** |

The tests check:

- the model's order timelines (A departs at 14, B waits 7 and departs at 22, cycle 21);
- the **exact event sequence** (time, type, order, station, worker, q, busy for all 20 order events);
- the **exported JSON trace**: written to disk, read back bit-identically, gives the same numbers
  and the same summary (mean cycle time 17.5, mean picking wait 3.5);
- the time-weighted metrics: picking queue area 7 min, picker busy 16 min, packer 8, QC 4.

## 2. Invariants on random runs (`tests/test_invariants.py`)

Twenty runs: all six scenarios × three seeds, one overloaded stress case (2 pickers, 1 packer,
1 inspector, one order a minute) and one short 60-minute window. For each trace:

- `seq` runs 0…n−1 and time never decreases; the run starts with `run_start` and ends with `run_end`;
- the logged `q` and `busy` equal the state rebuilt from event types; **busy never exceeds the
  number of workers and queues never go negative**;
- a worker never starts an order while serving another, and only ends the order it is serving;
- **every accepted order visits picking, packing and QC exactly once, in that order**
  (arrive → start → end at each), arrives at the next station at the same time as it ends the
  previous one, and departs once, at its QC end time;
- every external arrival is before the window closes, and the first arrives after time 0;
- queues are FIFO (start order equals arrival order at every station);
- after all events at one timestamp, no order waits while a worker of that station is idle;
- **all accepted orders depart**, and the run ends at max(last departure, W).

## 3. Reproducibility (`tests/test_reproducibility.py`)

- The same seed gives an identical trace; a different seed gives a different one.
- Common random numbers: with the same seed, 3, 4 and 5 pickers see the same arrivals and
  service times per order; at mean 1.5 every arrival time is 0.75 × the mean-2 arrival time.
- The six committed viewer traces equal freshly generated traces event for event. If you
  change the model or the window and forget to re-export, this test fails with
  "run `python -m warehouse_sim traces`".

## 4. Inputs, metrics and statistics (`tests/test_inputs_and_metrics.py`)

- Rate = 1/mean (mean 2 → 0.5/min = 30/h); baseline capacity 30/h at every stage.
- 100,000 interarrival draws average the configured mean (within 5 standard errors).
- Picking draws are positive with mean ≈ 8 and SD ≈ 2; packing in [3, 5]; QC exactly 2.
- With a deliberately bad Normal(1, 2), thousands of draws are redrawn and none is ≤ 0.
- Little's-law identity and queue area = total wait / busy area = total service for every scenario.
- Student-t interval on known numbers; the paired interval equals the interval of the differences.
- A small 3-replication experiment writes every output file, uses the same seed in every
  scenario of a replication, and its reported paired difference equals the mean of the
  per-replication differences.

## 5. Viewer (`viewer/src/trace/playback.test.ts`, `viewer/scripts/browser-check.mjs`)

`npm test` replays each committed trace through the same `Playback` class the UI uses:

- no disagreement with the logged `q`/`busy` on any event; FIFO head check on every start;
- the run finishes with every accepted order departed and empty queues; the worker counts match
  the scenario;
- seeking to closing time gives the same state as stepping there, and the queue lengths and
  completed count at closing match the Python summary;
- stepping forward then back restores the exact state.

`npm run check:browser` builds nothing itself (run `npm run build` first). It serves `dist/`,
opens it in headless Chromium and checks:

1. the baseline loads by default with 4 pickers and seed 331001 shown;
2. **Step** applies exactly one event per click and the feed shows it first; **Previous event** undoes one;
3. **Play** advances the clock; **Pause** freezes the clock and the event cursor;
4. **clicking an order** in the 3D view opens it in the inspector;
5. **switching scenario** loads the right worker count, keeps the clock and keeps the selected order;
6. camera presets and simple mode run without errors;
7. for **all six scenarios**, jumping to the end shows `Completed N / N`, empty queues and
   "✓ Trace check";
8. no console errors or page errors anywhere.

If neither Playwright's Chromium nor Google Chrome is installed, run
`npx playwright-core install chromium` once.

## What we did not verify

- No assignment rubric was available, so the assumptions in the README table could not be
  checked against the instructor's expectations.
- The browser check uses headless Chromium with software WebGL. We did not test Safari or
  Firefox, a projector, or frame rates on a slow laptop.
