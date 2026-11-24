import type { Playback } from "./playback";
import type { StationId, TraceEvent } from "./types";

export const STATION_NAME: Record<StationId, string> = {
  picking: "Picking",
  packing: "Packing",
  qc: "Quality control",
};

export const STATION_SHORT: Record<StationId, string> = {
  picking: "picking",
  packing: "packing",
  qc: "QC",
};

export function fmtMin(t: number | undefined | null, digits = 2): string {
  return t == null || Number.isNaN(t) ? "—" : `${t.toFixed(digits)} min`;
}

export function fmtNum(t: number | undefined | null, digits = 2): string {
  return t == null || Number.isNaN(t) ? "—" : t.toFixed(digits);
}

/** "2 h 03.5 min" style duration for the clock subtitle. */
export function fmtHours(min: number): string {
  const h = Math.floor(min / 60);
  const m = min - 60 * h;
  return `${h} h ${m.toFixed(1).padStart(4, "0")} min`;
}

/** One plain-English line per event, used in the event feed. */
export function describeEvent(ev: TraceEvent, pb: Playback): string {
  const o = ev.order != null ? `#${ev.order}` : "";
  switch (ev.type) {
    case "run_start":
      return "Run starts: warehouse empty, every worker idle";
    case "arrive":
      if (ev.source === "external") return `${o} arrives at the warehouse and joins the picking queue (${ev.q} waiting)`;
      return `${o} arrives at ${STATION_SHORT[ev.station!]} from ${STATION_SHORT[ev.source as StationId]} (${ev.q} waiting)`;
    case "start": {
      const s = pb.orders.get(ev.order!)?.stages[ev.station!];
      const wait = s?.arrive != null ? ev.t - s.arrive : 0;
      return `${ev.worker} starts ${o} (waited ${wait.toFixed(2)} min)`;
    }
    case "end":
      return `${ev.worker} finishes ${o} at ${STATION_SHORT[ev.station!]}`;
    case "depart": {
      const arr = pb.orders.get(ev.order!)?.stages.picking.arrive;
      return `${o} leaves after QC (cycle time ${arr != null ? (ev.t - arr).toFixed(2) : "?"} min)`;
    }
    case "arrivals_closed":
      return `Arrival window closes at ${ev.t} min: no new orders accepted`;
    case "run_end":
      return "Last accepted order has departed: run complete";
  }
}
