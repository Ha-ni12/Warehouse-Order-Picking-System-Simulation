"""Command-line interface.

    python -m warehouse_sim all          # experiment + plots + viewer traces
    python -m warehouse_sim experiment   # six scenarios x R replications -> results/
    python -m warehouse_sim traces       # one JSON trace per scenario -> viewer/public/traces/
    python -m warehouse_sim run          # one run, printed to the terminal

Run any command with --help for its options.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analysis.experiment import DEFAULT_BASE_SEED, DEFAULT_REPLICATIONS, replication_seed, run_experiment
from .analysis.export import DEFAULT_TRACE_DIR, export_demo_traces
from .analysis.metrics import METRIC_INFO, run_metrics
from .simulation.config import ScenarioConfig
from .simulation.model import run_simulation


def _harden_stdio_encoding() -> None:
    """Force UTF-8 on stdout/stderr so non-ASCII output (e.g. ρ, ±) never crashes.

    Windows consoles default to a locale-specific code page (e.g. cp1256, cp720)
    that cannot encode the Greek/symbol characters in ``summary.md``. ``print()``
    would then raise ``UnicodeEncodeError`` *after* an otherwise successful run.
    Reconfiguring to UTF-8 with ``errors="replace"`` makes the CLI robust on any
    console without changing the on-disk output (which is always UTF-8). Safe
    no-op where the streams are not reconfigurable (e.g. redirected to a StringIO).
    """
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            # Detached / non-standard stream: leave it untouched.
            pass


_harden_stdio_encoding()


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--base-seed", type=int, default=DEFAULT_BASE_SEED,
                   help="replication r uses seed base_seed*1000 + r (default %(default)s)")
    p.add_argument("--window", type=float, default=480.0,
                   help="arrival window in minutes (default %(default)s)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m warehouse_sim", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("experiment", help="run all six scenarios with replications")
    _add_common(p_exp)
    p_exp.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    p_exp.add_argument("--out", type=Path, default=Path("results"))
    p_exp.add_argument("--no-plots", action="store_true")

    p_tr = sub.add_parser("traces", help="export one viewer trace per scenario")
    _add_common(p_tr)
    p_tr.add_argument("--replication", type=int, default=1)
    p_tr.add_argument("--out", type=Path, default=DEFAULT_TRACE_DIR)

    p_all = sub.add_parser("all", help="experiment, plots and viewer traces")
    _add_common(p_all)
    p_all.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    p_all.add_argument("--out", type=Path, default=Path("results"))
    p_all.add_argument("--trace-out", type=Path, default=DEFAULT_TRACE_DIR)

    p_run = sub.add_parser("run", help="run one replication and print its metrics")
    _add_common(p_run)
    p_run.add_argument("--pickers", type=int, default=4)
    p_run.add_argument("--packers", type=int, default=2)
    p_run.add_argument("--qc", type=int, default=1)
    p_run.add_argument("--mean-interarrival", type=float, default=2.0, help="minutes (mean, not rate)")
    p_run.add_argument("--replication", type=int, default=1)

    args = parser.parse_args(argv)

    if args.command in ("experiment", "all"):
        print(f"Running 6 scenarios x {args.replications} replications "
              f"(window {args.window:g} min, base seed {args.base_seed}) ...")
        res = run_experiment(args.out, args.replications, args.base_seed, args.window,
                             make_plots=not getattr(args, "no_plots", False))
        print(f"Done in {res['seconds']:.1f} s. Wrote {args.out}/summary.md, summary.csv, "
              f"replications.csv, paired_differences.csv, required_replications.csv, seeds.csv, plots/")
        print()
        print((args.out / "summary.md").read_text(encoding="utf-8"))

    if args.command in ("traces", "all"):
        out = args.out if args.command == "traces" else args.trace_out
        rep = getattr(args, "replication", 1)
        paths = export_demo_traces(out, args.base_seed, rep, args.window)
        print(f"Wrote {len(paths) - 1} traces + index.json to {out}/ "
              f"(seed {replication_seed(args.base_seed, rep)})")

    if args.command == "run":
        cfg = ScenarioConfig(pickers=args.pickers, packers=args.packers, qc_inspectors=args.qc,
                             mean_interarrival_min=args.mean_interarrival, arrival_window_min=args.window)
        seed = replication_seed(args.base_seed, args.replication)
        result = run_simulation(cfg, seed=seed)
        print(f"{cfg.scenario_id}: {cfg.label}; seed {seed}; {len(result.events)} events")
        for k, v in run_metrics(result.events, cfg).items():
            label, unit = METRIC_INFO.get(k, (k, ""))
            print(f"  {label:<55} {v:>10.3f} {unit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
