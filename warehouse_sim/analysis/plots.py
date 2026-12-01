"""Figures for the experiment (static PNGs, minutes on every time axis).

Colour roles (validated for colour-vision deficiency, all pairs):
  stage identity     picking = aqua, packing = violet, QC = orange
                     (same hues family as the class event graph: teal / purple / coral)
  picker count       ordinal blue ramp, light -> dark for 3 -> 4 -> 5 pickers
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ..simulation.config import STATION_LABELS, STATIONS, ScenarioConfig  # noqa: E402
from ..simulation.model import run_simulation  # noqa: E402
from .metrics import state_deltas  # noqa: E402

STAGE_COLORS = {"picking": "#1baf7a", "packing": "#6250d6", "qc": "#eb6834"}
SERVICE_GRAY = "#b4b2a9"
PICKER_COLORS = {3: "#86b6ef", 4: "#2a78d6", 5: "#104281"}
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
SURFACE = "#fcfcfb"


def _style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "axes.edgecolor": GRID,
            "axes.linewidth": 0.8,
            "axes.labelcolor": INK_2,
            "axes.titlecolor": INK,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.grid": True,
            "axes.axisbelow": True,
            "axes.grid.axis": "y",
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": INK_2,
            "ytick.color": INK_2,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "font.size": 9.5,
            "legend.frameon": False,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def _demand_title(m: float) -> str:
    return f"1 order every {m:g} min ({60 / m:g} orders/h)"


def _lookup(summary: list[dict]) -> dict:
    return {(r["scenario_id"], r["metric"]): r for r in summary}


def plot_cycle_time(summary, scenarios, path: Path) -> None:
    lk = _lookup(summary)
    means = sorted({c.mean_interarrival_min for c in scenarios}, reverse=True)
    fig, axes = plt.subplots(1, len(means), figsize=(9, 3.6))
    for ax, m in zip(np.atleast_1d(axes), means):
        cs = [c for c in scenarios if c.mean_interarrival_min == m]
        xs = [c.pickers for c in cs]
        ys = [lk[(c.scenario_id, "cycle_time_mean_min")]["mean"] for c in cs]
        hw = [lk[(c.scenario_id, "cycle_time_mean_min")]["half_width"] for c in cs]
        ax.errorbar(xs, ys, yerr=hw, fmt="none", ecolor=INK_2, elinewidth=1.2, capsize=5, zorder=2)
        ax.plot(xs, ys, color=GRID, lw=2, zorder=1)
        for x, y, h in zip(xs, ys, hw):
            ax.scatter([x], [y], s=70, color=PICKER_COLORS[x], edgecolor=SURFACE, linewidth=2, zorder=3)
            ax.annotate(f"{y:.1f} ± {h:.1f}", (x, y + h), textcoords="offset points", xytext=(0, 6),
                        ha="center", fontsize=8.5, color=INK)
        ax.set_xticks(xs, [f"{x} pickers" for x in xs])
        ax.set_xlim(min(xs) - 0.5, max(xs) + 0.5)
        ax.set_ylim(0, max(y + h for y, h in zip(ys, hw)) * 1.18)
        ax.set_title(_demand_title(m), loc="left")
        ax.set_ylabel("Mean order cycle time (min)")
    n = next(iter(lk.values()))["n"]
    fig.suptitle(f"Mean order cycle time with 95% confidence interval ({n} replications)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_time_breakdown(summary, scenarios, path: Path) -> None:
    """Stacked bars: where does an average order spend its time?"""
    lk = _lookup(summary)
    means = sorted({c.mean_interarrival_min for c in scenarios}, reverse=True)
    fig, axes = plt.subplots(1, len(means), figsize=(10, 3.9), sharey=False)
    segs = [("picking_wait_mean_min", "Wait for picking", STAGE_COLORS["picking"]),
            ("packing_wait_mean_min", "Wait for packing", STAGE_COLORS["packing"]),
            ("qc_wait_mean_min", "Wait for QC", STAGE_COLORS["qc"])]
    for ax, m in zip(np.atleast_1d(axes), means):
        cs = [c for c in scenarios if c.mean_interarrival_min == m]
        y = np.arange(len(cs))
        left = np.zeros(len(cs))
        for key, label, color in segs:
            vals = np.array([lk[(c.scenario_id, key)]["mean"] for c in cs])
            ax.barh(y, vals, left=left, height=0.55, color=color, edgecolor=SURFACE, linewidth=2, label=label)
            left += vals
        service = np.array([sum(lk[(c.scenario_id, f"{s}_service_mean_min")]["mean"] for s in STATIONS) for c in cs])
        ax.barh(y, service, left=left, height=0.55, color=SERVICE_GRAY, edgecolor=SURFACE, linewidth=2,
                label="Service (all stages)")
        left += service
        for yi, total in zip(y, left):
            ax.text(total, yi, f"  {total:.1f} min", va="center", ha="left", fontsize=8.5, color=INK)
        ax.set_yticks(y, [f"{c.pickers} pickers" for c in cs])
        ax.invert_yaxis()
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, left.max() * 1.22)
        ax.set_xlabel("Average minutes per order")
        ax.set_title(_demand_title(m), loc="left")
    handles, labels = np.atleast_1d(axes)[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.01))
    n = next(iter(lk.values()))["n"]
    fig.suptitle(f"Where an average order spends its time (mean of {n} replications)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def _grouped_stage_bars(summary, scenarios, path: Path, metric_tpl: str, ylabel: str, title: str,
                        percent: bool = False) -> None:
    lk = _lookup(summary)
    means = sorted({c.mean_interarrival_min for c in scenarios}, reverse=True)
    fig, axes = plt.subplots(1, len(means), figsize=(10, 3.8), sharey=True)
    width = 0.24
    scale = 100.0 if percent else 1.0
    for ax, m in zip(np.atleast_1d(axes), means):
        cs = [c for c in scenarios if c.mean_interarrival_min == m]
        x = np.arange(len(cs))
        for i, s in enumerate(STATIONS):
            vals = np.array([lk[(c.scenario_id, metric_tpl.format(s=s))]["mean"] for c in cs]) * scale
            hws = np.array([lk[(c.scenario_id, metric_tpl.format(s=s))]["half_width"] for c in cs]) * scale
            ax.bar(x + (i - 1) * width, vals, width=width * 0.92, color=STAGE_COLORS[s], label=STATION_LABELS[s],
                   yerr=hws, error_kw={"ecolor": INK_2, "elinewidth": 1, "capsize": 3})
        ax.set_xticks(x, [f"{c.pickers} pickers" for c in cs])
        ax.set_title(_demand_title(m), loc="left")
        if percent:
            ax.set_ylim(0, 105)
            ax.axhline(100, color=INK_2, lw=0.8)
    np.atleast_1d(axes)[0].set_ylabel(ylabel)
    handles, labels = np.atleast_1d(axes)[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_queue_over_time(scenarios: Sequence[ScenarioConfig], path: Path, seed: int) -> None:
    """Queue length vs time for one replication of every scenario (illustrative)."""
    means = sorted({c.mean_interarrival_min for c in scenarios}, reverse=True)
    pickers = sorted({c.pickers for c in scenarios})
    fig, axes = plt.subplots(len(pickers), len(means), figsize=(10, 2.3 * len(pickers) + 0.9),
                             sharex="col", sharey="col")
    axes = np.array(axes).reshape(len(pickers), len(means))
    for j, m in enumerate(means):
        for i, p in enumerate(pickers):
            ax = axes[i, j]
            cfg = next(c for c in scenarios if c.pickers == p and c.mean_interarrival_min == m)
            res = run_simulation(cfg, seed=seed)
            q = {s: 0 for s in STATIONS}
            ts = {s: [0.0] for s in STATIONS}
            qs = {s: [0] for s in STATIONS}
            for ev in res.events:
                if ev.station is None:
                    continue
                q[ev.station] += state_deltas(ev)[0]
                ts[ev.station].append(ev.t)
                qs[ev.station].append(q[ev.station])
            for s in STATIONS:
                ts[s].append(res.end_time)
                qs[s].append(qs[s][-1])
                ax.step(ts[s], qs[s], where="post", color=STAGE_COLORS[s], lw=1.6, label=STATION_LABELS[s])
            ax.axvline(cfg.arrival_window_min, color=INK_2, lw=0.8)
            if i == 0:
                ax.set_title(_demand_title(m), loc="left")
                ax.text(cfg.arrival_window_min, 1.0, " arrivals close", transform=ax.get_xaxis_transform(),
                        fontsize=8, color=INK_2, va="top")
            ax.text(0.01, 0.92, f"{p} pickers", transform=ax.transAxes, fontsize=9, color=INK,
                    fontweight="bold", va="top")
            if j == 0:
                ax.set_ylabel("Orders waiting")
            if i == len(pickers) - 1:
                ax.set_xlabel("Simulation time (min)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.005))
    fig.suptitle(f"Queue length over time: one replication per scenario (seed {seed}, same random inputs)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def make_all_plots(rows, summary, scenarios, out_dir: Path, base_seed: int) -> list[Path]:
    _style()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        out_dir / "cycle_time_ci.png",
        out_dir / "time_breakdown.png",
        out_dir / "queue_avg_shift.png",
        out_dir / "utilization_shift.png",
        out_dir / "queue_over_time.png",
    ]
    plot_cycle_time(summary, scenarios, paths[0])
    plot_time_breakdown(summary, scenarios, paths[1])
    w = scenarios[0].arrival_window_min
    _grouped_stage_bars(summary, scenarios, paths[2], "{s}_queue_avg_shift", "Time-average orders waiting",
                        f"Time-average queue length over the {w:g}-min shift [0, W] (95% CI)")
    _grouped_stage_bars(summary, scenarios, paths[3], "{s}_utilization_shift", "Utilization during shift (%)",
                        f"Worker utilization over the {w:g}-min shift [0, W] (95% CI)", percent=True)
    from .experiment import replication_seed

    # Per-station B(t) and per-queue Q(t) time-series, one figure per station,
    # for the baseline scenario (matches the required "B(t) and Q(t) graphs").
    baseline = next(c for c in scenarios if c.pickers == 4 and c.mean_interarrival_min == 2.0) \
        if any(c.pickers == 4 and c.mean_interarrival_min == 2.0 for c in scenarios) else scenarios[0]
    seed1 = replication_seed(base_seed, 1)
    paths += plot_station_timeseries(baseline, out_dir / "timeseries", seed1)

    plot_queue_over_time(scenarios, paths[4], seed1)
    return paths


def _station_state_series(result):
    """Busy workers B(t) and queue length Q(t) step series per station from one run.

    Returns {station: {"t": [...], "busy": [...], "queue": [...]}} rebuilt from
    event types (independent of the logged columns).
    """
    from ..simulation.config import STATIONS as _STATIONS

    t = {s: [0.0] for s in _STATIONS}
    busy = {s: [0] for s in _STATIONS}
    queue = {s: [0] for s in _STATIONS}
    b = {s: 0 for s in _STATIONS}
    q = {s: 0 for s in _STATIONS}
    for ev in result.events:
        if ev.station is None:
            continue
        dq, db = state_deltas(ev)
        q[ev.station] += dq
        b[ev.station] += db
        t[ev.station].append(ev.t)
        busy[ev.station].append(b[ev.station])
        queue[ev.station].append(q[ev.station])
    for s in _STATIONS:
        t[s].append(result.end_time)
        busy[s].append(busy[s][-1])
        queue[s].append(queue[s][-1])
    return {s: {"t": t[s], "busy": busy[s], "queue": queue[s]} for s in _STATIONS}


def plot_station_timeseries(config, out_dir: Path, seed: int) -> list[Path]:
    """One B(t) and one Q(t) figure per station for a single run.

    B(t): busy workers at the station over time (utilization self-evident).
    Q(t): orders waiting in that station's queue over time (a step function,
    only defined at service-completion instants, per Little's law area).
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = run_simulation(config, seed=seed)
    series = _station_state_series(result)
    W = config.arrival_window_min
    written: list[Path] = []

    for s in STATIONS:
        color = STAGE_COLORS[s]
        lab = STATION_LABELS[s]
        workers = config.workers(s)
        sr = series[s]

        # B(t): busy workers over time.
        fig, ax = plt.subplots(figsize=(9, 3.2))
        ax.step(sr["t"], sr["busy"], where="post", color=color, lw=1.6)
        ax.axhline(workers, color=INK_2, lw=0.8, ls="--")
        ax.text(0.99, workers, f" capacity = {workers} ", transform=ax.get_yaxis_transform(),
                ha="right", va="bottom", fontsize=8, color=INK_2)
        ax.axvline(W, color=INK_2, lw=0.8)
        ax.text(W, 1.0, " arrivals close", transform=ax.get_xaxis_transform(),
                fontsize=8, color=INK_2, va="top")
        ax.set_ylim(0, max(workers + 1, max(sr["busy"]) + 1))
        ax.set_ylabel("Busy workers, B(t)")
        ax.set_xlabel("Simulation time (min)")
        ax.set_title(f"{lab}: server utilization B(t) — {config.label}", loc="left", color=INK)
        fig.tight_layout()
        p = out_dir / f"B_t_{s}.png"
        fig.savefig(p, dpi=160)
        plt.close(fig)
        written.append(p)

        # Q(t): orders waiting over time.
        fig, ax = plt.subplots(figsize=(9, 3.2))
        ax.step(sr["t"], sr["queue"], where="post", color=color, lw=1.6)
        ax.axvline(W, color=INK_2, lw=0.8)
        ax.text(W, 1.0, " arrivals close", transform=ax.get_xaxis_transform(),
                fontsize=8, color=INK_2, va="top")
        ax.set_ylim(bottom=0)
        ax.set_ylabel("Orders waiting, Q(t)")
        ax.set_xlabel("Simulation time (min)")
        ax.set_title(f"{lab}: queue length Q(t) — {config.label}", loc="left", color=INK)
        fig.tight_layout()
        p = out_dir / f"Q_t_{s}.png"
        fig.savefig(p, dpi=160)
        plt.close(fig)
        written.append(p)

    return written
