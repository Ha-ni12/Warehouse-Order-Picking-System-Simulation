# Presenting the project in class (about 5 minutes)

This is a script for a live demo of the 3D viewer. Every number quoted here comes from the
committed traces (seed 331001, replication 1) or from `results/summary.md` (30 replications).

## Before class

```bash
cd viewer
npm install            # once
npm run build
npm run preview        # http://localhost:4173 (works offline)
```

- Use a full-screen browser window. Press **H** to hide the side panels when you want the
  warehouse as large as possible, and **H** again to bring them back.
- On an older laptop, tick **Simple mode** (no shadows or decorations, lower resolution, 30 fps).
- Keep [results/plots/time_breakdown.png](../results/plots/time_breakdown.png) and the paired
  table in the README open in another tab.

Handy links (replace 4173 with 5173 if you use `npm run dev`):

| Moment | Link |
|---|---|
| Baseline, start | <http://localhost:4173/?scenario=p4_ia2> |
| Order #24 just before it arrives | <http://localhost:4173/?scenario=p4_ia2&t=55&order=24> |
| Same order, 3 pickers | <http://localhost:4173/?scenario=p3_ia2&t=55&order=24> |
| Same order, 5 pickers | <http://localhost:4173/?scenario=p5_ia2&t=55&order=24> |
| Heavy demand, 3 pickers, near closing | <http://localhost:4173/?scenario=p3_ia1.5&t=470> |
| Heavy demand, 5 pickers, near closing | <http://localhost:4173/?scenario=p5_ia1.5&t=470> |

## 1. Open the baseline (30 s)

Open the baseline link and point out:

- Left to right: **receiving** (grey), **picking** aisles (green), **packing** benches (violet),
  **QC** desk (orange), **dispatch** pallets (blue). The colours match the event graph.
- Each box is one order. A light box is waiting in a queue; a strong colour means it is being
  served. The arrow on the floor points from the head of each queue to its station.
- On the right: active scenario and **seed**, the simulation clock, queue and busy counts, and
  the line **"✓ Trace check"**. That line means the viewer rebuilt every queue from the events
  and got the same counts the simulation logged.
- Say it plainly: *the animation does not simulate anything. It replays the Python event log.
  Walking between stations is decoration and takes 0 simulated minutes.*

## 2. Follow one order (90 s)

Open the order #24 link. In the inspector, click **Step to #24's next event** repeatedly:

1. **55.92 min:** #24 arrives. All 4 pickers are busy and #23 is ahead of it, so it waits
   (position 2 in the picking queue).
2. **58.77 min:** PICK-1 finishes another order and starts #24 at the same instant. Its picking
   wait was **2.85 min**. Pause here and show the picker walking its aisle. The walk is timed
   from the trace's start and end times.
3. **66.28 min:** two events with the *same* timestamp: `#233 end pick` then
   `#234 arrive packing`. Point at the sequence numbers in the event feed: equal times keep
   the order the simulation logged.
4. **66.28 → 69.64 min:** both packers are busy, so #24 waits **3.35 min** at the head of the
   packing queue. Pause while it waits.
5. **74.27 min:** it reaches QC and waits **0.51 min**, then is inspected for exactly 2 min.
6. **76.78 min:** it departs. Cycle time = 76.78 − 55.92 = **20.85 min**.

Use **←** to step back if someone asks you to repeat a step.

## 3. Compare 3 versus 5 pickers at the same demand (60 s)

Keep order #24 selected and click **3 pickers** in the top row (same demand). The clock stays
where it was, and #24 is the same order (same arrival time and service times) because all
scenarios share random numbers. Then click **5 pickers**.

| Order #24 | 3 pickers | 4 pickers | 5 pickers |
|---|---:|---:|---:|
| Wait for picking | 7.06 | 2.85 | 0.94 |
| Wait for packing | 1.80 | 3.35 | 5.27 |
| Wait for QC | 0.00 | 0.51 | 0.51 |
| Cycle time | 22.99 | 20.85 | 20.85 |

Ask the class: *did the 5th picker help order #24?* It reached packing 1.9 min earlier but
started packing at the same minute (69.64). The wait moved; it did not disappear.

## 4. The big picture at 40 orders per hour (45 s)

Open the two heavy-demand links (minute 470, just before closing):

- **3 pickers:** 153 orders waiting at picking, 0 at packing, QC idle. Picking is the bottleneck.
- **5 pickers:** 40 waiting at picking, **57 at packing**. The line has moved downstream.

## 5. Answer the question with the experiment (60 s)

Show the paired table in the README (30 replications per scenario):

- 3 → 4 pickers, 30/h: cycle time **−59.7 min** [−64.6, −54.7]. Picking was the bottleneck.
- 4 → 5 pickers, 30/h: picking wait −11.0 min, packing wait **+8.4 min**, cycle time only
  **−2.0 min** [−2.5, −1.6].
- 4 → 5 pickers, 40/h: picking wait −55.6 min, packing wait **+51.5 min**, cycle time
  **−3.2 min**.

Close with: *adding a picker cuts cycle time only while picking is the bottleneck; after that
the line moves to packing. QC is not the bottleneck even with one worker: it has the same
capacity as packing (30/h) and constant service times, so its queue stays short.*

## Likely questions

- **Why is the 4-picker baseline still queueing if capacity equals demand?** With ρ = 1 and
  random arrivals and service times, queues build up. Picking is the most variable stage.
- **Is 480 minutes from the assignment?** No, it is our assumption (one 8-hour shift).
  Arrivals stop at 480 and the remaining orders are finished as overtime. It is configurable:
  `python -m warehouse_sim experiment --window 600`.
- **Why 30 replications and Student-t?** One replication gives one value per measure. Orders
  within a run are correlated, so we never treat them as independent observations.
- **Why can the 4 vs 5 intervals overlap but the difference still be significant?** The
  scenarios are paired by seed (common random numbers). The interval for the paired
  differences is much narrower: [−2.51, −1.56] min.
