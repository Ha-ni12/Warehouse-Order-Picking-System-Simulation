"""Input distributions, configuration arithmetic, metric identities and intervals."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats

from warehouse_sim.analysis.experiment import paired_differences, run_experiment, run_replications
from warehouse_sim.analysis.metrics import order_timelines, run_metrics, time_weighted_totals
from warehouse_sim.analysis.stats import paired_difference_interval, t_interval
from warehouse_sim.simulation import BASELINE, RandomInputs, ScenarioConfig, assignment_scenarios, run_simulation

# ---- configuration ----------------------------------------------------------


def test_exponential_rate_is_one_over_mean():
    assert ScenarioConfig(mean_interarrival_min=2.0).arrival_rate_per_min == 0.5
    assert ScenarioConfig(mean_interarrival_min=2.0).arrival_rate_per_hour == 30.0
    assert ScenarioConfig(mean_interarrival_min=1.5).arrival_rate_per_hour == pytest.approx(40.0)


def test_baseline_capacities_are_equal():
    for s in ("picking", "packing", "qc"):
        assert BASELINE.capacity_per_hour(s) == pytest.approx(30.0)
        assert BASELINE.offered_load(s) == pytest.approx(1.0)


def test_six_scenarios():
    combos = {(c.pickers, c.mean_interarrival_min, c.packers, c.qc_inspectors) for c in assignment_scenarios()}
    assert combos == {(p, m, 2, 1) for p in (3, 4, 5) for m in (2.0, 1.5)}


# ---- input distributions ------------------------------------------------------


def test_interarrival_mean_matches_configured_mean():
    for mean in (2.0, 1.5):
        inp = RandomInputs(ScenarioConfig(mean_interarrival_min=mean), seed=1)
        x = np.array([inp.next_interarrival() for _ in range(100_000)])
        assert x.min() > 0
        # 5 standard errors (sd of an exponential equals its mean).
        assert abs(x.mean() - mean) < 5 * mean / np.sqrt(x.size)


def test_service_time_distributions():
    inp = RandomInputs(BASELINE, seed=2)
    draws = [inp.service_times() for _ in range(50_000)]
    pick = np.array([d["picking"] for d in draws])
    pack = np.array([d["packing"] for d in draws])
    qc = np.array([d["qc"] for d in draws])
    assert pick.min() > 0
    assert abs(pick.mean() - 8.0) < 0.05 and abs(pick.std() - 2.0) < 0.05
    assert pack.min() >= 3.0 and pack.max() <= 5.0 and abs(pack.mean() - 4.0) < 0.02
    assert np.all(qc == 2.0)


def test_nonpositive_picking_draws_are_redrawn():
    cfg = ScenarioConfig(pick_mean_min=1.0, pick_sd_min=2.0)  # ~31% of draws are <= 0
    inp = RandomInputs(cfg, seed=3)
    x = np.array([inp.picking_time() for _ in range(5_000)])
    assert x.min() > 0
    assert inp.rejected_pick_draws > 1_000


# ---- metric identities ----------------------------------------------------------


@pytest.mark.parametrize("cfg", assignment_scenarios(), ids=lambda c: c.scenario_id)
def test_littles_law_identity_over_whole_run(cfg):
    """Integral of number-in-system over [0, T_end] equals the sum of cycle times."""
    res = run_simulation(cfg, seed=331001)
    in_system, area, prev = 0, 0.0, 0.0
    for e in res.events:
        area += in_system * (e.t - prev)
        prev = e.t
        if e.type == "arrive" and e.source == "external":
            in_system += 1
        elif e.type == "depart":
            in_system -= 1
    total_cycle = sum(o.cycle_time for o in order_timelines(res.events).values())
    assert area == pytest.approx(total_cycle, rel=1e-9)


@pytest.mark.parametrize("cfg", assignment_scenarios(), ids=lambda c: c.scenario_id)
def test_queue_and_busy_areas_equal_total_wait_and_service(cfg):
    """Over the whole run, queue area at a station = sum of waits there."""
    res = run_simulation(cfg, seed=331002)
    totals = time_weighted_totals(res.events, 0.0, res.end_time)
    orders = order_timelines(res.events).values()
    for s in ("picking", "packing", "qc"):
        assert totals[s]["queue_area"] == pytest.approx(sum(o.stages[s].wait for o in orders), rel=1e-9)
        assert totals[s]["busy_area"] == pytest.approx(sum(o.stages[s].service for o in orders), rel=1e-9)


def test_metric_ranges_and_bookkeeping():
    for cfg in assignment_scenarios():
        m = run_metrics(run_simulation(cfg, seed=331003).events, cfg)
        assert m["orders_completed_by_close"] + m["orders_in_system_at_close"] == m["orders_accepted"]
        for s in ("picking", "packing", "qc"):
            assert 0.0 <= m[f"{s}_utilization_shift"] <= 1.0
            assert 0.0 <= m[f"{s}_utilization_run"] <= 1.0
            assert m[f"{s}_wait_mean_min"] >= 0.0
        assert m["overtime_min"] == pytest.approx(max(0.0, m["last_departure_min"] - cfg.arrival_window_min))


# ---- confidence intervals --------------------------------------------------------


def test_t_interval_known_values():
    iv = t_interval([1, 2, 3, 4, 5])
    assert iv.mean == 3.0
    assert iv.sd == pytest.approx(np.sqrt(2.5))
    assert iv.half_width == pytest.approx(stats.t.ppf(0.975, 4) * np.sqrt(2.5) / np.sqrt(5))
    assert iv.ci_low < 3.0 < iv.ci_high


def test_paired_interval_uses_replication_differences():
    a = [10.0, 12.0, 9.0, 11.0]
    b = [8.0, 10.5, 7.0, 9.5]
    iv = paired_difference_interval(a, b)
    assert iv.mean == pytest.approx(np.mean(np.subtract(b, a)))
    assert iv.sd == pytest.approx(np.std(np.subtract(b, a), ddof=1))


def test_experiment_outputs_and_pairing(tmp_path):
    scenarios = assignment_scenarios()
    out = run_experiment(tmp_path, replications=3, base_seed=12, make_plots=False, scenarios=scenarios)
    for name in ("seeds.csv", "replications.csv", "summary.csv", "paired_differences.csv",
                 "capacity_check.csv", "summary.md", "experiment_config.json"):
        assert (tmp_path / name).exists()
    rows = out["rows"]
    assert len(rows) == 6 * 3
    # Each replication uses the same seed in every scenario.
    seeds = {(r["scenario_id"], r["replication"]): r["seed"] for r in rows}
    for rep in (1, 2, 3):
        assert len({seeds[(c.scenario_id, rep)] for c in scenarios}) == 1
    # The reported paired difference equals the mean of per-replication differences.
    d = next(x for x in out["paired"] if x["comparison"] == "4 -> 5 pickers"
             and x["mean_interarrival_min"] == 2.0 and x["metric"] == "cycle_time_mean_min")
    a = sorted((r for r in rows if r["scenario_id"] == "p4_ia2"), key=lambda r: r["replication"])
    b = sorted((r for r in rows if r["scenario_id"] == "p5_ia2"), key=lambda r: r["replication"])
    diffs = [y["cycle_time_mean_min"] - x["cycle_time_mean_min"] for x, y in zip(a, b)]
    assert d["mean_difference"] == pytest.approx(np.mean(diffs))
    assert d["sd_difference"] == pytest.approx(np.std(diffs, ddof=1))
    assert paired_differences(run_replications(scenarios[:3], 2, 5), scenarios[:3])
