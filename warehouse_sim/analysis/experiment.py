"""The six-scenario experiment: replications, summaries and paired comparisons.

Design
------
* Scenarios: pickers {3, 4, 5} x mean interarrival {2, 1.5} minutes;
  2 packers and 1 QC inspector throughout.
* Replications: R independent runs per scenario (default 30).
* Seeds: replication r (1-based) uses seed = base_seed * 1000 + r.
  The SAME seed is used by all six scenarios in replication r (common random
  numbers), so scenario results are paired by replication. Different
  replications use different seeds and are independent.
* Each run: arrivals accepted for W minutes (default 480), then the system
  drains until every accepted order has departed.

Outputs (written to the results directory)
------------------------------------------
experiment_config.json   settings, software versions, scenario list
seeds.csv                replication -> seed
replications.csv         raw results: one row per scenario x replication
summary.csv              mean, sd, 95% t-interval per scenario x metric
paired_differences.csv   paired 95% t-intervals for 3->4, 4->5 and 3->5 pickers
capacity_check.csv       nominal capacity and offered load per stage
summary.md               readable tables (the README quotes these)
plots/*.png              figures with units
"""

from __future__ import annotations

import csv
import json
import platform
import time
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import scipy
import simpy

from .. import __version__
from ..simulation.config import STATION_LABELS, STATIONS, ScenarioConfig, assignment_scenarios
from ..simulation.model import run_simulation
from .metrics import METRIC_INFO, run_metrics
from .stats import paired_difference_interval, required_replications, t_interval

DEFAULT_REPLICATIONS = 30
DEFAULT_BASE_SEED = 331


def replication_seed(base_seed: int, replication: int) -> int:
    """Seed for 1-based replication number ``replication``."""
    return base_seed * 1000 + replication


# Metrics that appear in the readable tables and the paired comparisons.
KEY_METRICS: list[str] = [
    "cycle_time_mean_min",
    "picking_wait_mean_min",
    "packing_wait_mean_min",
    "qc_wait_mean_min",
    "picking_queue_avg_shift",
    "packing_queue_avg_shift",
    "qc_queue_avg_shift",
    "system_avg_shift",
    "picking_utilization_shift",
    "packing_utilization_shift",
    "qc_utilization_shift",
    "orders_completed_by_close",
    "orders_in_system_at_close",
    "overtime_min",
]

PAIRED_COMPARISONS: list[tuple[int, int]] = [(3, 4), (4, 5), (3, 5)]


def run_replications(
    scenarios: Sequence[ScenarioConfig],
    replications: int = DEFAULT_REPLICATIONS,
    base_seed: int = DEFAULT_BASE_SEED,
) -> list[dict]:
    rows: list[dict] = []
    for config in scenarios:
        for r in range(1, replications + 1):
            seed = replication_seed(base_seed, r)
            result = run_simulation(config, seed=seed)
            metrics = run_metrics(result.events, config)
            rows.append(
                {
                    "scenario_id": config.scenario_id,
                    "pickers": config.pickers,
                    "packers": config.packers,
                    "qc_inspectors": config.qc_inspectors,
                    "mean_interarrival_min": config.mean_interarrival_min,
                    "arrival_window_min": config.arrival_window_min,
                    "replication": r,
                    "seed": seed,
                    "rejected_pick_draws": result.rejected_pick_draws,
                    **metrics,
                }
            )
    return rows


def summarize(rows: list[dict], scenarios: Sequence[ScenarioConfig]) -> list[dict]:
    metric_names = [k for k in rows[0] if k in METRIC_INFO]
    out = []
    for config in scenarios:
        sub = [r for r in rows if r["scenario_id"] == config.scenario_id]
        for metric in metric_names:
            iv = t_interval([r[metric] for r in sub])
            label, unit = METRIC_INFO[metric]
            out.append(
                {
                    "scenario_id": config.scenario_id,
                    "pickers": config.pickers,
                    "mean_interarrival_min": config.mean_interarrival_min,
                    "metric": metric,
                    "description": label,
                    "unit": unit,
                    **iv.to_dict(),
                }
            )
    return out


def paired_differences(rows: list[dict], scenarios: Sequence[ScenarioConfig]) -> list[dict]:
    out = []
    by_id = {c.scenario_id: c for c in scenarios}
    means = sorted({c.mean_interarrival_min for c in scenarios}, reverse=True)
    for m in means:
        for p_from, p_to in PAIRED_COMPARISONS:
            a_id = ScenarioConfig(pickers=p_from, mean_interarrival_min=m).scenario_id
            b_id = ScenarioConfig(pickers=p_to, mean_interarrival_min=m).scenario_id
            if a_id not in by_id or b_id not in by_id:
                continue
            a_rows = sorted((r for r in rows if r["scenario_id"] == a_id), key=lambda r: r["replication"])
            b_rows = sorted((r for r in rows if r["scenario_id"] == b_id), key=lambda r: r["replication"])
            assert [r["seed"] for r in a_rows] == [r["seed"] for r in b_rows], "pairs must share seeds"
            for metric in KEY_METRICS:
                iv = paired_difference_interval([r[metric] for r in a_rows], [r[metric] for r in b_rows])
                label, unit = METRIC_INFO[metric]
                out.append(
                    {
                        "mean_interarrival_min": m,
                        "comparison": f"{p_from} -> {p_to} pickers",
                        "from_scenario": a_id,
                        "to_scenario": b_id,
                        "metric": metric,
                        "description": label,
                        "unit": unit,
                        "mean_difference": iv.mean,
                        "sd_difference": iv.sd,
                        "half_width": iv.half_width,
                        "ci_low": iv.ci_low,
                        "ci_high": iv.ci_high,
                        "n_pairs": iv.n,
                        "significant_at_95": not (iv.ci_low <= 0.0 <= iv.ci_high),
                    }
                )
    return out


def capacity_check(scenarios: Sequence[ScenarioConfig]) -> list[dict]:
    out = []
    for c in scenarios:
        for s in STATIONS:
            out.append(
                {
                    "scenario_id": c.scenario_id,
                    "station": s,
                    "workers": c.workers(s),
                    "mean_service_min": c.mean_service_min(s),
                    "capacity_per_hour": c.capacity_per_hour(s),
                    "demand_per_hour": c.arrival_rate_per_hour,
                    "offered_load_rho": c.offered_load(s),
                }
            )
    return out


# Metrics whose confidence interval the assignment asks us to size a replication
# count for ("average delay in every queue"), plus cycle time for context.
REPLICATION_TARGET_METRICS: list[str] = [
    "picking_wait_mean_min",
    "packing_wait_mean_min",
    "qc_wait_mean_min",
    "cycle_time_mean_min",
]


def replication_requirements(
    rows: list[dict],
    scenarios: Sequence[ScenarioConfig],
    confidence: float = 0.95,
    target_relative_half_width: float = 0.10,
) -> list[dict]:
    """Required replications n* for each scenario x queue-delay metric.

    β is set as a RELATIVE margin (``target_relative_half_width`` of the pilot
    mean, default 10%) so the answer is meaningful across metrics of different
    scale. ``required_replications`` is the iterative t-based formula; this
    reports the pilot n, the pilot half-width, β, and n* per row.
    """
    out: list[dict] = []
    for config in scenarios:
        sub = [r for r in rows if r["scenario_id"] == config.scenario_id]
        if not sub:
            continue
        for metric in REPLICATION_TARGET_METRICS:
            values = [r[metric] for r in sub]
            pilot = t_interval(values, confidence)
            beta = abs(pilot.mean) * target_relative_half_width
            # A tiny floor avoids n* -> huge when the pilot mean is ~0.
            beta = max(beta, 1e-6)
            n_star = required_replications(values, beta, confidence)
            label, unit = METRIC_INFO[metric]
            out.append(
                {
                    "scenario_id": config.scenario_id,
                    "metric": metric,
                    "description": label,
                    "unit": unit,
                    "confidence": confidence,
                    "pilot_n": pilot.n,
                    "pilot_mean": pilot.mean,
                    "pilot_sd": pilot.sd,
                    "pilot_half_width": pilot.half_width,
                    "target_relative_half_width": target_relative_half_width,
                    "beta_abs": beta,
                    "required_replications": n_star,
                    "extra_replications": max(0, n_star - pilot.n),
                }
            )
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (repr(v) if isinstance(v, float) else v) for k, v in row.items()})


# ---- readable report -------------------------------------------------------


def _fmt(iv: dict, unit: str) -> str:
    if unit == "fraction":
        return f"{100 * iv['mean']:.1f}% ± {100 * iv['half_width']:.1f}"
    if unit == "orders" and iv["mean"] >= 100:
        return f"{iv['mean']:.1f} ± {iv['half_width']:.1f}"
    return f"{iv['mean']:.2f} ± {iv['half_width']:.2f}"


def markdown_report(
    summary: list[dict],
    diffs: list[dict],
    capacity: list[dict],
    scenarios: Sequence[ScenarioConfig],
    replications: int,
    base_seed: int,
    replication_reqs: list[dict] | None = None,
) -> str:
    lookup = {(r["scenario_id"], r["metric"]): r for r in summary}
    lines: list[str] = []
    w = scenarios[0].arrival_window_min
    lines += [
        "# Experiment results",
        "",
        f"Generated by `python -m warehouse_sim experiment` (warehouse_sim {__version__}).",
        f"{replications} independent replications per scenario; replication r uses seed "
        f"{base_seed}*1000 + r for all six scenarios (common random numbers, paired by replication).",
        f"Arrival window W = {w:g} min; each run then drains until every accepted order has departed.",
        "Cells show **mean ± 95% Student-t half-width** across replications (n = "
        f"{replications}). Time in minutes.",
        "",
        "## Nominal capacity check (orders per hour)",
        "",
        "| Scenario | Demand | Picking cap. (ρ) | Packing cap. (ρ) | QC cap. (ρ) |",
        "|---|---|---|---|---|",
    ]
    for c in scenarios:
        caps = {r["station"]: r for r in capacity if r["scenario_id"] == c.scenario_id}
        cells = [f"{caps[s]['capacity_per_hour']:.1f} ({caps[s]['offered_load_rho']:.2f})" for s in STATIONS]
        lines.append(f"| {c.scenario_id} | {c.arrival_rate_per_hour:g}/h | " + " | ".join(cells) + " |")

    sections = [
        ("Cycle time and waiting (minutes, averaged over every accepted order)",
         ["cycle_time_mean_min", "picking_wait_mean_min", "packing_wait_mean_min", "qc_wait_mean_min"]),
        ("Time-average queue length over the shift [0, W] (orders waiting)",
         ["picking_queue_avg_shift", "packing_queue_avg_shift", "qc_queue_avg_shift"]),
        ("Time-average number of orders IN THE SYSTEM over the shift [0, W]",
         ["system_avg_shift"]),
        ("Utilization over the shift [0, W]",
         ["picking_utilization_shift", "packing_utilization_shift", "qc_utilization_shift"]),
        ("Closing time and overtime",
         ["orders_accepted", "orders_completed_by_close", "orders_in_system_at_close", "overtime_min"]),
    ]
    for title, metrics in sections:
        lines += ["", f"## {title}", ""]
        header = "| Scenario | " + " | ".join(METRIC_INFO[m][0] for m in metrics) + " |"
        lines += [header, "|---" * (len(metrics) + 1) + "|"]
        for c in scenarios:
            cells = [_fmt(lookup[(c.scenario_id, m)], METRIC_INFO[m][1]) for m in metrics]
            lines.append(f"| {c.scenario_id} ({c.pickers} pickers, {c.mean_interarrival_min:g} min) | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## Paired differences when adding pickers (to − from)",
        "",
        "Computed from the replication-level differences (same seed in both scenarios). "
        "An interval that excludes 0 is marked with *.",
        "",
        "| Demand | Change | Cycle time | Picking wait | Packing wait | QC wait | Overtime |",
        "|---|---|---|---|---|---|---|",
    ]
    cols = ["cycle_time_mean_min", "picking_wait_mean_min", "packing_wait_mean_min", "qc_wait_mean_min", "overtime_min"]
    dl = {(d["mean_interarrival_min"], d["comparison"], d["metric"]): d for d in diffs}
    for m in sorted({c.mean_interarrival_min for c in scenarios}, reverse=True):
        for p_from, p_to in PAIRED_COMPARISONS:
            comp = f"{p_from} -> {p_to} pickers"
            if (m, comp, cols[0]) not in dl:
                continue
            cells = []
            for col in cols:
                d = dl[(m, comp, col)]
                star = "*" if d["significant_at_95"] else ""
                cells.append(f"{d['mean_difference']:+.2f} [{d['ci_low']:+.2f}, {d['ci_high']:+.2f}]{star}")
            lines.append(f"| 1 per {m:g} min | {p_from} → {p_to} | " + " | ".join(cells) + " |")
    lines.append("")

    # Required-replications section (n* to reach a target error margin β).
    if replication_reqs:
        lines += [
            "",
            "## Required replications for a target error margin (β = 10% of the mean)",
            "",
            "From the pilot replication values, `n* = ceil((t·s/β)^2)` iterated to a",
            "fixed point (Law & Kelton). `pilot n` is the number run above; `n*` is the",
            "count that would shrink the 95% half-width to β. Time in minutes.",
            "",
            "| Scenario | Measure | pilot n | pilot mean | pilot ½-w | β | n* | extra |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
        for row in replication_reqs:
            lines.append(
                f"| {row['scenario_id']} | {row['description']} | {row['pilot_n']} | "
                f"{row['pilot_mean']:.2f} | {row['pilot_half_width']:.2f} | "
                f"{row['beta_abs']:.2f} | {row['required_replications']} | "
                f"{row['extra_replications']} |"
            )
        lines.append("")
    return "\n".join(lines)


def run_experiment(
    out_dir: str | Path = "results",
    replications: int = DEFAULT_REPLICATIONS,
    base_seed: int = DEFAULT_BASE_SEED,
    arrival_window_min: float = 480.0,
    make_plots: bool = True,
    scenarios: Sequence[ScenarioConfig] | None = None,
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    scenarios = list(scenarios or assignment_scenarios(arrival_window_min))
    t_start = time.perf_counter()

    rows = run_replications(scenarios, replications, base_seed)
    summary = summarize(rows, scenarios)
    diffs = paired_differences(rows, scenarios)
    capacity = capacity_check(scenarios)
    rep_reqs = replication_requirements(rows, scenarios)

    write_csv(out / "seeds.csv", [{"replication": r, "seed": replication_seed(base_seed, r)} for r in range(1, replications + 1)])
    write_csv(out / "replications.csv", rows)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "paired_differences.csv", diffs)
    write_csv(out / "capacity_check.csv", capacity)
    write_csv(out / "required_replications.csv", rep_reqs)
    (out / "summary.md").write_text(
        markdown_report(summary, diffs, capacity, scenarios, replications, base_seed, rep_reqs),
        encoding="utf-8",
    )
    config_doc = {
        "time_unit": "minutes",
        "replications": replications,
        "base_seed": base_seed,
        "seed_rule": "seed = base_seed * 1000 + replication (1-based)",
        "common_random_numbers": True,
        "pairing": "All scenarios in replication r share one seed; scenarios are paired by replication.",
        "arrival_window_min": arrival_window_min,
        "measurement_windows": {
            "order_based": "every order accepted in [0, W), followed to departure",
            "time_average_queue_and_utilization_shift": "[0, W]",
            "utilization_run": "[0, T_end], T_end = max(last departure, W)",
        },
        "scenarios": [c.to_dict() for c in scenarios],
        "software": {
            "warehouse_sim": __version__,
            "python": platform.python_version(),
            "simpy": simpy.__version__,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
    }
    (out / "experiment_config.json").write_text(json.dumps(config_doc, indent=2) + "\n", encoding="utf-8")

    if make_plots:
        from .plots import make_all_plots

        make_all_plots(rows, summary, scenarios, out / "plots", base_seed)

    return {
        "rows": rows,
        "summary": summary,
        "paired": diffs,
        "capacity": capacity,
        "seconds": time.perf_counter() - t_start,
        "station_labels": STATION_LABELS,
    }
