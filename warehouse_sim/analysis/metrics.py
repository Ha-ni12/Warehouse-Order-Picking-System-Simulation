"""Performance measures computed from one run's event trace.

Every number here is recomputed from the trace events, not from hidden model
state, so the analysis and the 3D viewer read exactly the same data.

Definitions (all times in minutes; W = arrival window, 480 by default)
----------------------------------------------------------------------
Order cycle time      QC end time - external arrival time.
Wait at a stage       service start - arrival at that stage.
Service at a stage    service end - service start.
Time at a stage       wait + service = service end - arrival at that stage.

Shift window [0, W]  (labelled "_shift"):
  time-average queue  = sum(queue length x duration) / W
  utilization         = busy worker-minutes in [0, W] / (workers x W)
  completed by close  = orders that departed at or before W
  in system at close  = accepted orders that had not departed by W

Whole run [0, T_end] (labelled "_run"), T_end = last departure (or W if later):
  utilization_run     = busy worker-minutes / (workers x T_end)

Order-based averages use EVERY order accepted during the window, each
followed all the way to its departure (the run drains after closing).
Overtime = max(0, last departure - W).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np

from ..simulation.config import STATIONS, ScenarioConfig
from ..simulation.trace import TraceEvent


@dataclass
class StageVisit:
    arrive: float | None = None
    start: float | None = None
    end: float | None = None
    worker: str | None = None

    @property
    def wait(self) -> float:
        return self.start - self.arrive

    @property
    def service(self) -> float:
        return self.end - self.start

    @property
    def time_in_stage(self) -> float:
        return self.end - self.arrive


@dataclass
class OrderTimeline:
    order_id: int
    stages: dict[str, StageVisit] = field(default_factory=lambda: {s: StageVisit() for s in STATIONS})
    depart: float | None = None

    @property
    def arrival(self) -> float:
        return self.stages["picking"].arrive

    @property
    def cycle_time(self) -> float:
        return self.stages["qc"].end - self.arrival


def order_timelines(events: Iterable[TraceEvent]) -> dict[int, OrderTimeline]:
    """Rebuild each order's timestamps from the trace."""
    orders: dict[int, OrderTimeline] = {}
    for ev in events:
        if ev.order is None:
            continue
        o = orders.setdefault(ev.order, OrderTimeline(ev.order))
        if ev.type == "depart":
            o.depart = ev.t
            continue
        visit = o.stages[ev.station]
        if ev.type == "arrive":
            visit.arrive = ev.t
        elif ev.type == "start":
            visit.start = ev.t
            visit.worker = ev.worker
        elif ev.type == "end":
            visit.end = ev.t
    return orders


def state_deltas(ev: TraceEvent) -> tuple[int, int]:
    """(change in queue length, change in busy workers) caused by one event."""
    return {"arrive": (1, 0), "start": (-1, 1), "end": (0, -1)}.get(ev.type, (0, 0))


def time_weighted_totals(
    events: Sequence[TraceEvent], t0: float, t1: float
) -> dict[str, dict[str, float]]:
    """Integrals of queue length and busy workers over [t0, t1] per station.

    State is rebuilt from event types (not from the logged q/busy columns), so
    this also serves as an independent check of those columns.
    Returns {station: {"queue_area": ..., "busy_area": ..., "queue_max": ...}}.
    """
    q = {s: 0 for s in STATIONS}
    b = {s: 0 for s in STATIONS}
    out = {s: {"queue_area": 0.0, "busy_area": 0.0, "queue_max": 0} for s in STATIONS}
    prev_t = t0
    for ev in events:  # events are already in seq order
        if ev.t > prev_t:
            lo, hi = max(prev_t, t0), min(ev.t, t1)
            if hi > lo:
                for s in STATIONS:
                    out[s]["queue_area"] += q[s] * (hi - lo)
                    out[s]["busy_area"] += b[s] * (hi - lo)
            prev_t = ev.t
        if ev.station is not None:
            dq, db = state_deltas(ev)
            q[ev.station] += dq
            b[ev.station] += db
            if ev.t <= t1:
                out[ev.station]["queue_max"] = max(out[ev.station]["queue_max"], q[ev.station])
    if t1 > prev_t:
        lo = max(prev_t, t0)
        for s in STATIONS:
            out[s]["queue_area"] += q[s] * (t1 - lo)
            out[s]["busy_area"] += b[s] * (t1 - lo)
    return out


def queue_length_at(events: Sequence[TraceEvent], t: float) -> dict[str, int]:
    """Orders waiting at each station right after all events with time <= t."""
    q = {s: 0 for s in STATIONS}
    for ev in events:
        if ev.t > t:
            break
        if ev.station is not None:
            q[ev.station] += state_deltas(ev)[0]
    return q


def run_metrics(events: Sequence[TraceEvent], config: ScenarioConfig) -> dict[str, float]:
    """All replication-level output measures for one run."""
    W = config.arrival_window_min
    orders = order_timelines(events)
    timelines = [orders[k] for k in sorted(orders)]
    n = len(timelines)
    last_departure = max((o.depart for o in timelines), default=0.0)
    end_time = max(last_departure, W)

    m: dict[str, float] = {
        "orders_accepted": n,
        "orders_completed_by_close": sum(1 for o in timelines if o.depart <= W),
        "orders_in_system_at_close": sum(1 for o in timelines if o.depart > W),
        "last_departure_min": last_departure,
        "overtime_min": max(0.0, last_departure - W),
    }

    if n:
        ct = np.array([o.cycle_time for o in timelines])
        m["cycle_time_mean_min"] = float(ct.mean())
        m["cycle_time_p90_min"] = float(np.percentile(ct, 90))
        m["cycle_time_max_min"] = float(ct.max())
        total_wait = np.zeros(n)
        for s in STATIONS:
            waits = np.array([o.stages[s].wait for o in timelines])
            serv = np.array([o.stages[s].service for o in timelines])
            total_wait += waits
            m[f"{s}_wait_mean_min"] = float(waits.mean())
            m[f"{s}_wait_max_min"] = float(waits.max())
            m[f"{s}_service_mean_min"] = float(serv.mean())
            m[f"{s}_time_mean_min"] = float((waits + serv).mean())
        m["total_wait_mean_min"] = float(total_wait.mean())

    shift = time_weighted_totals(events, 0.0, W)
    whole = time_weighted_totals(events, 0.0, end_time)
    at_close = queue_length_at(events, W)
    for s in STATIONS:
        c = config.workers(s)
        m[f"{s}_queue_avg_shift"] = shift[s]["queue_area"] / W
        m[f"{s}_queue_max_shift"] = shift[s]["queue_max"]
        m[f"{s}_queue_at_close"] = at_close[s]
        m[f"{s}_utilization_shift"] = shift[s]["busy_area"] / (c * W)
        m[f"{s}_utilization_run"] = whole[s]["busy_area"] / (c * end_time)
    # Time-average number of orders IN THE SYSTEM over the shift [0, W].
    # An order is "in the system" iff it is waiting in some queue OR being served
    # by some worker at that instant. So the time-average count = sum over the
    # three stations of (queue-length area + busy-workers area) / W. This is the
    # direct, trace-based measure the assignment asks for (not a Little's-Law
    # inference), and by Little's Law it should be close to throughput x cycle time.
    system_area = sum(shift[s]["queue_area"] + shift[s]["busy_area"] for s in STATIONS)
    m["system_avg_shift"] = system_area / W
    m["system_max_shift"] = sum(shift[s]["queue_max"] for s in STATIONS)  # coarse upper bound
    m["throughput_shift_per_hour"] = m["orders_completed_by_close"] / W * 60.0
    return m


# Human-readable names and units, used by the report and the plots.
METRIC_INFO: dict[str, tuple[str, str]] = {
    "orders_accepted": ("Orders accepted in window", "orders"),
    "orders_completed_by_close": ("Orders completed by closing", "orders"),
    "orders_in_system_at_close": ("Orders remaining at closing", "orders"),
    "overtime_min": ("Overtime to finish accepted orders", "min"),
    "last_departure_min": ("Last departure time", "min"),
    "cycle_time_mean_min": ("Mean order cycle time", "min"),
    "cycle_time_p90_min": ("90th percentile cycle time", "min"),
    "cycle_time_max_min": ("Maximum cycle time", "min"),
    "total_wait_mean_min": ("Mean total waiting time", "min"),
    "system_avg_shift": ("Time-avg number of orders in system, shift [0, W]", "orders"),
    "system_max_shift": ("Max orders in system (sum of station maxima)", "orders"),
    "throughput_shift_per_hour": ("Throughput during shift", "orders/h"),
}
for _s, _lab, _cap in (("picking", "picking", "Picking"), ("packing", "packing", "Packing"), ("qc", "QC", "QC")):
    METRIC_INFO.update(
        {
            f"{_s}_wait_mean_min": (f"Mean wait for {_lab}", "min"),
            f"{_s}_wait_max_min": (f"Max wait for {_lab}", "min"),
            f"{_s}_service_mean_min": (f"Mean {_lab} service time", "min"),
            f"{_s}_time_mean_min": (f"Mean time at {_lab} (wait + service)", "min"),
            f"{_s}_queue_avg_shift": (f"Time-avg {_lab} queue, shift [0, W]", "orders"),
            f"{_s}_queue_max_shift": (f"Max {_lab} queue, shift [0, W]", "orders"),
            f"{_s}_queue_at_close": (f"{_cap} queue at closing", "orders"),
            f"{_s}_utilization_shift": (f"{_cap} utilization, shift [0, W]", "fraction"),
            f"{_s}_utilization_run": (f"{_cap} utilization, whole run [0, T_end]", "fraction"),
        }
    )
