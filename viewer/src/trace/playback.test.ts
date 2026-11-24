// Replays every committed trace through the viewer's playback engine and checks
// that the state the viewer would draw agrees with what the simulation logged.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { validateTrace } from "./load";
import { Playback } from "./playback";
import { STATIONS, type TraceDocument, type TraceIndex } from "./types";

const traceDir = join(dirname(fileURLToPath(import.meta.url)), "../../public/traces");
const index = JSON.parse(readFileSync(join(traceDir, "index.json"), "utf8")) as TraceIndex;
const load = (file: string) =>
  validateTrace(JSON.parse(readFileSync(join(traceDir, file), "utf8")) as TraceDocument, file);

function snapshot(pb: Playback) {
  return JSON.stringify({
    cursor: pb.cursor,
    queues: pb.queues,
    assignment: [...pb.assignment.entries()],
    status: [...pb.status.entries()],
    departed: pb.departed,
  });
}

describe("committed traces", () => {
  it("cover all six scenarios", () => {
    expect(index.traces).toHaveLength(6);
    const combos = index.traces.map((t) => `${t.pickers}/${t.mean_interarrival_min}`).sort();
    expect(combos).toEqual(["3/1.5", "3/2", "4/1.5", "4/2", "5/1.5", "5/2"]);
  });

  for (const entry of index.traces) {
    describe(entry.scenario_id, () => {
      const doc = load(entry.file);

      it("replays without disagreeing with the logged queue and busy counts", () => {
        const pb = new Playback(doc);
        let maxBusy = { picking: 0, packing: 0, qc: 0 };
        while (pb.stepForward()) {
          for (const s of STATIONS) {
            const b = pb.busyCount(s);
            expect(b).toBeLessThanOrEqual(pb.workers[s].length);
            maxBusy[s] = Math.max(maxBusy[s], b);
          }
        }
        expect(pb.issues).toEqual([]);
        expect(pb.finished).toBe(true);
        expect(pb.accepted).toBe(doc.run.orders_accepted);
        expect(pb.departed).toHaveLength(doc.run.orders_accepted);
        for (const s of STATIONS) expect(pb.queues[s]).toEqual([]);
        expect(pb.workers.picking).toHaveLength(doc.scenario.pickers);
        expect(pb.workers.packing).toHaveLength(2);
        expect(pb.workers.qc).toHaveLength(1);
      });

      it("reaches the same state by seeking as by stepping", () => {
        const stepped = new Playback(doc);
        const seeked = new Playback(doc);
        const t = doc.run.arrival_window_min; // check at closing time
        while (stepped.nextEvent && stepped.nextEvent.t <= t) stepped.stepForward();
        seeked.seekTime(t + 50);
        seeked.seekTime(t); // a backwards seek replays from the start
        expect(snapshot(seeked)).toEqual(snapshot(stepped));
        // queue counts at closing agree with the Python summary
        expect(seeked.queues.picking.length).toBe(doc.summary.picking_queue_at_close);
        expect(seeked.queues.packing.length).toBe(doc.summary.packing_queue_at_close);
        expect(seeked.queues.qc.length).toBe(doc.summary.qc_queue_at_close);
        expect(seeked.departed.length).toBe(doc.summary.orders_completed_by_close);
      });

      it("step back undoes exactly one event", () => {
        const pb = new Playback(doc);
        pb.seekToCursor(500);
        const before = snapshot(pb);
        pb.stepForward();
        pb.stepBack();
        expect(snapshot(pb)).toEqual(before);
      });
    });
  }
});
