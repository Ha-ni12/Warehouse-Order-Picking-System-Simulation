"""Seeds, common random numbers and the committed demo traces."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from warehouse_sim.analysis.export import build_trace_document
from warehouse_sim.analysis.experiment import DEFAULT_BASE_SEED, replication_seed
from warehouse_sim.analysis.metrics import order_timelines
from warehouse_sim.simulation import (
    TRACE_SCHEMA_VERSION,
    ScenarioConfig,
    assignment_scenarios,
    events_from_document,
    read_trace_json,
    run_simulation,
)

REPO = Path(__file__).resolve().parents[1]
TRACE_DIR = REPO / "viewer" / "public" / "traces"


def test_same_seed_same_trace():
    a = run_simulation(ScenarioConfig(), seed=331001)
    b = run_simulation(ScenarioConfig(), seed=331001)
    assert a.events == b.events


def test_different_seed_different_trace():
    a = run_simulation(ScenarioConfig(), seed=331001)
    b = run_simulation(ScenarioConfig(), seed=331002)
    assert a.events != b.events


def test_common_random_numbers_across_picker_counts():
    """Same seed -> same arrivals and the same service times for order k."""
    runs = [run_simulation(ScenarioConfig(pickers=p), seed=331001) for p in (3, 4, 5)]
    timelines = [order_timelines(r.events) for r in runs]
    ids = sorted(timelines[0])
    for tl in timelines[1:]:
        assert sorted(tl) == ids
        for k in ids:
            assert tl[k].arrival == timelines[0][k].arrival
            for s in ("picking", "packing", "qc"):
                assert tl[k].stages[s].service == pytest.approx(timelines[0][k].stages[s].service, abs=1e-9)


def test_common_random_numbers_across_demand_levels():
    """At mean 1.5 every interarrival gap is 0.75 x the gap at mean 2."""
    slow = order_timelines(run_simulation(ScenarioConfig(mean_interarrival_min=2.0), seed=331001).events)
    fast = order_timelines(run_simulation(ScenarioConfig(mean_interarrival_min=1.5), seed=331001).events)
    for k in sorted(slow):
        assert fast[k].arrival == pytest.approx(0.75 * slow[k].arrival, rel=1e-9)
        assert fast[k].stages["packing"].service == pytest.approx(slow[k].stages["packing"].service, abs=1e-9)


def test_committed_demo_traces_are_current():
    """The traces shipped for the viewer must equal what the code produces now."""
    index = json.loads((TRACE_DIR / "index.json").read_text())
    assert index["schema_version"] == TRACE_SCHEMA_VERSION
    ids = {t["scenario_id"] for t in index["traces"]}
    assert ids == {c.scenario_id for c in assignment_scenarios()}
    for cfg in assignment_scenarios():
        entry = next(t for t in index["traces"] if t["scenario_id"] == cfg.scenario_id)
        doc = read_trace_json(TRACE_DIR / entry["file"])
        seed = replication_seed(DEFAULT_BASE_SEED, entry["replication"])
        assert doc["run"]["seed"] == seed
        assert doc["scenario"]["pickers"] == cfg.pickers
        assert doc["scenario"]["mean_interarrival_min"] == cfg.mean_interarrival_min
        fresh = build_trace_document(run_simulation(cfg, seed=seed), entry["replication"])
        assert events_from_document(doc) == events_from_document(fresh), (
            f"{entry['file']} is stale: run `python -m warehouse_sim traces`"
        )
        assert doc["summary"] == pytest.approx(fresh["summary"])
