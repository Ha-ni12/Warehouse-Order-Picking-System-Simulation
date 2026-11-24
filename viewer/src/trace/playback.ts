// Playback engine: rebuilds the warehouse state from a trace, one event at a time.
//
// The state after `cursor` events is exactly "apply events 0..cursor-1 in seq
// order". Nothing here samples random numbers or invents durations: every
// queue, worker assignment and timestamp comes from the trace.
//
// The display clock (`clock`) can sit between events. Playback speed only
// changes how fast the clock moves in real time, never the simulated times.

import { STATIONS, type StationId, type TraceDocument, type TraceEvent } from "./types";

export interface StageTimes {
  arrive?: number;
  arriveSeq?: number;
  start?: number;
  startSeq?: number;
  end?: number;
  endSeq?: number;
  worker?: string;
}

/** Everything the trace says about one order (used for the inspector). */
export interface OrderIndex {
  id: number;
  stages: Record<StationId, StageTimes>;
  depart?: number;
  departSeq?: number;
}

export type OrderStatus =
  | { kind: "pending" } // not arrived yet
  | { kind: "queued"; station: StationId }
  | { kind: "service"; station: StationId; worker: string }
  | { kind: "handoff"; station: StationId; worker: string } // finished, moving on at the same instant
  | { kind: "departed" };

const PENDING: OrderStatus = { kind: "pending" };

export class Playback {
  readonly doc: TraceDocument;
  readonly events: TraceEvent[];
  readonly orders: Map<number, OrderIndex>;
  readonly orderIds: number[];
  readonly workers: Record<StationId, string[]>;
  readonly window: number;
  readonly endTime: number;

  cursor = 0; // number of events applied
  clock = 0; // display clock in minutes (>= time of the last applied event)
  queues!: Record<StationId, number[]>; // FIFO, head first
  assignment!: Map<string, number | null>; // worker -> order being served
  status!: Map<number, OrderStatus>;
  departed!: number[]; // order IDs in departure order
  accepted = 0;
  arrivalsClosed = false;
  finished = false;
  /** Disagreements between rebuilt state and the logged q/busy columns (should stay empty). */
  issues: string[] = [];
  verifiedEvents = 0;

  constructor(doc: TraceDocument) {
    this.doc = doc;
    this.events = doc.events;
    this.window = doc.run.arrival_window_min;
    this.endTime = doc.events.length ? doc.events[doc.events.length - 1].t : 0;
    this.workers = { picking: [], packing: [], qc: [] };
    for (const s of doc.stations) this.workers[s.id] = [...s.workers];
    this.orders = buildOrderIndex(doc.events);
    this.orderIds = [...this.orders.keys()].sort((a, b) => a - b);
    this.reset();
  }

  reset(): void {
    this.cursor = 0;
    this.clock = 0;
    this.queues = { picking: [], packing: [], qc: [] };
    this.assignment = new Map();
    for (const s of STATIONS) for (const w of this.workers[s]) this.assignment.set(w, null);
    this.status = new Map();
    for (const id of this.orderIds) this.status.set(id, PENDING);
    this.departed = [];
    this.accepted = 0;
    this.arrivalsClosed = false;
    this.finished = false;
  }

  get done(): boolean {
    return this.cursor >= this.events.length;
  }

  get lastEvent(): TraceEvent | null {
    return this.cursor > 0 ? this.events[this.cursor - 1] : null;
  }

  get nextEvent(): TraceEvent | null {
    return this.cursor < this.events.length ? this.events[this.cursor] : null;
  }

  busyCount(station: StationId): number {
    let n = 0;
    for (const w of this.workers[station]) if (this.assignment.get(w) != null) n++;
    return n;
  }

  inSystem(): number {
    return this.accepted - this.departed.length;
  }

  private issue(msg: string): void {
    if (this.issues.length < 50) this.issues.push(msg);
  }

  /** Apply one event to the state. */
  private apply(ev: TraceEvent): void {
    const st = ev.station;
    switch (ev.type) {
      case "arrive": {
        if (!st || ev.order == null) break;
        if (ev.source === "external") this.accepted++;
        this.queues[st].push(ev.order);
        this.status.set(ev.order, { kind: "queued", station: st });
        break;
      }
      case "start": {
        if (!st || ev.order == null || !ev.worker) break;
        const q = this.queues[st];
        if (q[0] !== ev.order) this.issue(`seq ${ev.seq}: order ${ev.order} started but was not at the head of the ${st} queue`);
        const idx = q.indexOf(ev.order);
        if (idx >= 0) q.splice(idx, 1);
        if (this.assignment.get(ev.worker) != null) this.issue(`seq ${ev.seq}: ${ev.worker} was already busy`);
        this.assignment.set(ev.worker, ev.order);
        this.status.set(ev.order, { kind: "service", station: st, worker: ev.worker });
        break;
      }
      case "end": {
        if (!st || ev.order == null || !ev.worker) break;
        if (this.assignment.get(ev.worker) !== ev.order) this.issue(`seq ${ev.seq}: ${ev.worker} ended an order it was not serving`);
        this.assignment.set(ev.worker, null);
        this.status.set(ev.order, { kind: "handoff", station: st, worker: ev.worker });
        break;
      }
      case "depart": {
        if (ev.order == null) break;
        this.departed.push(ev.order);
        this.status.set(ev.order, { kind: "departed" });
        break;
      }
      case "arrivals_closed":
        this.arrivalsClosed = true;
        break;
      case "run_end":
        this.finished = true;
        break;
      case "run_start":
        break;
    }
    // Cross-check against the q/busy columns the simulation logged.
    if (st && ev.q != null && ev.busy != null) {
      const q = this.queues[st].length;
      const b = this.busyCount(st);
      if (q !== ev.q || b !== ev.busy) {
        this.issue(`seq ${ev.seq}: rebuilt ${st} queue/busy ${q}/${b} but trace logged ${ev.q}/${ev.busy}`);
      } else {
        this.verifiedEvents = Math.max(this.verifiedEvents, ev.seq + 1);
      }
    }
  }

  /** Apply the next event (even if several share its timestamp). */
  stepForward(): TraceEvent | null {
    const ev = this.nextEvent;
    if (!ev) return null;
    this.apply(ev);
    this.cursor++;
    this.clock = Math.max(this.clock, ev.t);
    return ev;
  }

  /** Undo the last event by replaying from the start (cheap: a few thousand events). */
  stepBack(): void {
    this.seekToCursor(Math.max(0, this.cursor - 1));
  }

  seekToCursor(n: number): void {
    this.reset();
    while (this.cursor < n) this.stepForward();
    this.clock = n > 0 ? this.events[n - 1].t : 0;
  }

  /** Move the clock forward to time t, applying every event with time <= t. Returns the events applied. */
  advanceTo(t: number): TraceEvent[] {
    const target = Math.min(Math.max(t, this.clock), this.endTime);
    const applied: TraceEvent[] = [];
    while (this.cursor < this.events.length && this.events[this.cursor].t <= target) {
      const ev = this.events[this.cursor];
      this.apply(ev);
      this.cursor++;
      applied.push(ev);
    }
    this.clock = target;
    return applied;
  }

  /** Jump to any time (backwards jumps replay from the start). */
  seekTime(t: number): void {
    if (t < this.clock) this.reset();
    this.advanceTo(t);
  }

  /** Fraction of the current service completed, from the trace's own start/end times. */
  serviceProgress(orderId: number, station: StationId): number {
    const s = this.orders.get(orderId)?.stages[station];
    if (!s || s.start == null || s.end == null) return 0;
    if (s.end <= s.start) return 1;
    return Math.min(1, Math.max(0, (this.clock - s.start) / (s.end - s.start)));
  }

  /** Position (0 = head) of an order in its station queue, or -1. */
  queuePosition(orderId: number, station: StationId): number {
    return this.queues[station].indexOf(orderId);
  }

  /** Only reveal timestamps of events that have already happened. */
  isKnown(seq: number | undefined): boolean {
    return seq != null && seq < this.cursor;
  }
}

export function buildOrderIndex(events: TraceEvent[]): Map<number, OrderIndex> {
  const orders = new Map<number, OrderIndex>();
  for (const ev of events) {
    if (ev.order == null) continue;
    let o = orders.get(ev.order);
    if (!o) {
      o = { id: ev.order, stages: { picking: {}, packing: {}, qc: {} } };
      orders.set(ev.order, o);
    }
    if (ev.type === "depart") {
      o.depart = ev.t;
      o.departSeq = ev.seq;
      continue;
    }
    if (!ev.station) continue;
    const s = o.stages[ev.station];
    if (ev.type === "arrive") {
      s.arrive = ev.t;
      s.arriveSeq = ev.seq;
    } else if (ev.type === "start") {
      s.start = ev.t;
      s.startSeq = ev.seq;
      s.worker = ev.worker ?? undefined;
    } else if (ev.type === "end") {
      s.end = ev.t;
      s.endSeq = ev.seq;
    }
  }
  return orders;
}
