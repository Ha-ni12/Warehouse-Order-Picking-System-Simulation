"""Structural checks on random runs of every scenario (plus a stress case).

For every trace we verify that:
* sequence numbers run 0..n-1 and time never goes backwards;
* the logged q/busy columns equal the state rebuilt from event types;
* busy workers never exceed capacity and queues never go negative;
* a worker never serves two orders at once;
* each accepted order visits picking, packing and QC exactly once, in order,
  arrives at the next station at the moment it ends the previous one, and
  departs exactly once at its QC end time;
* queues are FIFO and no order waits while a worker of that station is idle;
* every accepted order has departed when the run ends.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import groupby

import pytest

from warehouse_sim.analysis.metrics import order_timelines, state_deltas
from warehouse_sim.simulation import STATIONS, ScenarioConfig, assignment_scenarios, run_simulation

CASES = [(cfg, seed) for cfg in assignment_scenarios() for seed in (331001, 331002, 7)]
# A heavily overloaded case with long queues everywhere.
CASES.append((ScenarioConfig(pickers=2, packers=1, qc_inspectors=1, mean_interarrival_min=1.0), 99))
# A short window, to make sure the window is honoured.
CASES.append((ScenarioConfig(arrival_window_min=60.0), 5))

IDS = [f"{c.scenario_id}-w{c.arrival_window_min:g}-seed{s}" for c, s in CASES]


@pytest.fixture(params=CASES, ids=IDS)
def run(request):
    cfg, seed = request.param
    return cfg, run_simulation(cfg, seed=seed)


def test_sequence_and_time_order(run):
    _, res = run
    assert [e.seq for e in res.events] == list(range(len(res.events)))
    times = [e.t for e in res.events]
    assert times == sorted(times)
    assert res.events[0].type == "run_start" and res.events[-1].type == "run_end"


def test_logged_state_matches_rebuilt_state_and_capacity(run):
    cfg, res = run
    q = {s: 0 for s in STATIONS}
    b = {s: 0 for s in STATIONS}
    for e in res.events:
        if e.station is None:
            continue
        dq, db = state_deltas(e)
        q[e.station] += dq
        b[e.station] += db
        assert e.q == q[e.station], f"logged queue differs at seq {e.seq}"
        assert e.busy == b[e.station], f"logged busy differs at seq {e.seq}"
        assert q[e.station] >= 0
        assert 0 <= b[e.station] <= cfg.workers(e.station)
    assert all(v == 0 for v in q.values()) and all(v == 0 for v in b.values())


def test_worker_never_double_booked(run):
    cfg, res = run
    serving: dict[str, int | None] = {}
    for e in res.events:
        if e.type == "start":
            assert e.worker in cfg.worker_ids(e.station)
            assert serving.get(e.worker) is None, f"{e.worker} already busy at seq {e.seq}"
            serving[e.worker] = e.order
        elif e.type == "end":
            assert serving.get(e.worker) == e.order
            serving[e.worker] = None


def test_every_order_visits_each_stage_once_in_route_order(run):
    cfg, res = run
    per_order = defaultdict(list)
    for e in res.events:
        if e.order is not None:
            per_order[e.order].append(e)
    assert sorted(per_order) == list(range(1, res.orders_accepted + 1))
    expected_types = []
    for s in STATIONS:
        expected_types += [("arrive", s), ("start", s), ("end", s)]
    expected_types.append(("depart", None))
    for order_id, evs in per_order.items():
        assert [(e.type, e.station) for e in evs] == expected_types, f"order {order_id}"
        # Arrival sources follow the route.
        sources = [e.source for e in evs if e.type == "arrive"]
        assert sources == ["external", "picking", "packing"]
        # Zero transfer time: arrive at the next station when the previous one ends.
        for prev_end, next_arrive in ((evs[2], evs[3]), (evs[5], evs[6])):
            assert next_arrive.t == prev_end.t
            assert next_arrive.seq > prev_end.seq
        assert evs[-1].t == evs[-2].t  # departs at QC end


def test_external_arrivals_respect_window(run):
    cfg, res = run
    ext = [e for e in res.events if e.type == "arrive" and e.source == "external"]
    assert len(ext) == res.orders_accepted
    assert ext[0].t > 0.0  # first arrival after one sampled gap
    assert all(e.t < cfg.arrival_window_min for e in ext)
    closed = [e for e in res.events if e.type == "arrivals_closed"]
    assert len(closed) == 1 and closed[0].t == cfg.arrival_window_min


def test_fifo_queues(run):
    _, res = run
    for s in STATIONS:
        arrivals = [e.order for e in res.events if e.station == s and e.type == "arrive"]
        starts = [e.order for e in res.events if e.station == s and e.type == "start"]
        assert starts == arrivals, f"{s} is not FIFO"


def test_no_waiting_while_a_worker_is_idle(run):
    """After all events at one timestamp, a queue may be non-empty only if every worker is busy."""
    cfg, res = run
    q = {s: 0 for s in STATIONS}
    b = {s: 0 for s in STATIONS}
    for _, group in groupby(res.events, key=lambda e: e.t):
        for e in group:
            if e.station is not None:
                dq, db = state_deltas(e)
                q[e.station] += dq
                b[e.station] += db
        for s in STATIONS:
            if q[s] > 0:
                assert b[s] == cfg.workers(s)


def test_all_accepted_orders_depart(run):
    cfg, res = run
    orders = order_timelines(res.events)
    assert len(orders) == res.orders_accepted
    assert all(o.depart is not None for o in orders.values())
    last = max(o.depart for o in orders.values())
    assert res.end_time == pytest.approx(max(last, cfg.arrival_window_min))
