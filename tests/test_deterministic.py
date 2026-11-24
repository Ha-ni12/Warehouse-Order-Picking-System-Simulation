"""Hand-calculated check: the model and the exported trace must agree with it.

One worker per stage. Order A arrives at 0, order B at 1. Both need
8 min picking, 4 min packing and 2 min QC.

    A: pick 0-8, pack 8-12, QC 12-14                -> departs 14, cycle 14
    B: waits 1-8 for the picker (7 min),
       pick 8-16, pack 16-20, QC 20-22              -> departs 22, cycle 21
"""

from __future__ import annotations

import pytest

from warehouse_sim.analysis.export import build_trace_document
from warehouse_sim.analysis.metrics import order_timelines, run_metrics
from warehouse_sim.simulation import events_from_document, read_trace_json, write_trace_json

from .helpers import ONE_EACH, two_order_run

EXPECTED_ORDER_EVENTS = [
    # (time, type, order, station, worker, q_after, busy_after)
    (0.0, "arrive", 1, "picking", None, 1, 0),
    (0.0, "start", 1, "picking", "PICK-1", 0, 1),
    (1.0, "arrive", 2, "picking", None, 1, 1),
    (8.0, "end", 1, "picking", "PICK-1", 1, 0),
    (8.0, "arrive", 1, "packing", None, 1, 0),
    (8.0, "start", 1, "packing", "PACK-1", 0, 1),
    (8.0, "start", 2, "picking", "PICK-1", 0, 1),
    (12.0, "end", 1, "packing", "PACK-1", 0, 0),
    (12.0, "arrive", 1, "qc", None, 1, 0),
    (12.0, "start", 1, "qc", "QC-1", 0, 1),
    (14.0, "end", 1, "qc", "QC-1", 0, 0),
    (14.0, "depart", 1, None, None, None, None),
    (16.0, "end", 2, "picking", "PICK-1", 0, 0),
    (16.0, "arrive", 2, "packing", None, 1, 0),
    (16.0, "start", 2, "packing", "PACK-1", 0, 1),
    (20.0, "end", 2, "packing", "PACK-1", 0, 0),
    (20.0, "arrive", 2, "qc", None, 1, 0),
    (20.0, "start", 2, "qc", "QC-1", 0, 1),
    (22.0, "end", 2, "qc", "QC-1", 0, 0),
    (22.0, "depart", 2, None, None, None, None),
]


def _check_hand_calculation(events):
    orders = order_timelines(events)
    a, b = orders[1], orders[2]
    assert a.depart == pytest.approx(14.0)
    assert a.cycle_time == pytest.approx(14.0)
    assert b.stages["picking"].wait == pytest.approx(7.0)
    assert b.stages["picking"].start == pytest.approx(8.0)
    assert b.depart == pytest.approx(22.0)
    assert b.cycle_time == pytest.approx(21.0)
    for s in ("packing", "qc"):
        assert a.stages[s].wait == pytest.approx(0.0)
        assert b.stages[s].wait == pytest.approx(0.0)


def test_model_matches_hand_calculation():
    result = two_order_run()
    _check_hand_calculation(result.events)


def test_exact_event_sequence():
    result = two_order_run()
    order_events = [
        (e.t, e.type, e.order, e.station, e.worker, e.q, e.busy)
        for e in result.events
        if e.order is not None
    ]
    assert order_events == EXPECTED_ORDER_EVENTS
    # Run-level bookends
    assert result.events[0].type == "run_start"
    assert result.events[-1].type == "run_end"


def test_exported_trace_matches_hand_calculation(tmp_path):
    result = two_order_run()
    doc = build_trace_document(result)
    path = write_trace_json(doc, tmp_path / "two_orders.json")
    reloaded = read_trace_json(path)
    events = events_from_document(reloaded)
    assert events == result.events  # bit-identical round trip
    _check_hand_calculation(events)
    assert reloaded["time_unit"] == "minutes"
    assert reloaded["summary"]["cycle_time_mean_min"] == pytest.approx((14.0 + 21.0) / 2)
    assert reloaded["summary"]["picking_wait_mean_min"] == pytest.approx(7.0 / 2)


def test_metrics_for_hand_case():
    result = two_order_run()
    m = run_metrics(result.events, ONE_EACH)
    W = ONE_EACH.arrival_window_min
    # Picking queue holds one order from 1 to 8.
    assert m["picking_queue_avg_shift"] == pytest.approx(7.0 / W)
    # The picker is busy from 0 to 16.
    assert m["picking_utilization_shift"] == pytest.approx(16.0 / W)
    assert m["packing_utilization_shift"] == pytest.approx(8.0 / W)
    assert m["qc_utilization_shift"] == pytest.approx(4.0 / W)
    assert m["orders_completed_by_close"] == 2
    assert m["overtime_min"] == 0.0
