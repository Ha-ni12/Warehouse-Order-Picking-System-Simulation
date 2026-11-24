"""Export versioned JSON event traces for the 3D viewer.

The viewer never simulates anything itself: it only replays these files.
One trace is exported per scenario (replication 1 by default), so the demo
works straight after cloning without running Python.
"""

from __future__ import annotations

import json
import platform
from pathlib import Path

import simpy

from .. import __version__
from ..simulation.config import STATION_LABELS, STATIONS, ScenarioConfig, assignment_scenarios
from ..simulation.model import SimulationResult, run_simulation
from ..simulation.trace import (
    EVENT_FIELD_DOCS,
    EVENT_TYPES,
    TRACE_SCHEMA,
    TRACE_SCHEMA_VERSION,
    write_trace_json,
)
from .experiment import DEFAULT_BASE_SEED, replication_seed
from .metrics import run_metrics

DEFAULT_TRACE_DIR = Path("viewer") / "public" / "traces"


def build_trace_document(result: SimulationResult, replication: int | None = None) -> dict:
    cfg = result.config
    summary = run_metrics(result.events, cfg)
    return {
        "schema": TRACE_SCHEMA,
        "schema_version": TRACE_SCHEMA_VERSION,
        "generator": {
            "package": "warehouse_sim",
            "version": __version__,
            "simpy": simpy.__version__,
            "python": platform.python_version(),
        },
        "time_unit": "minutes",
        "scenario": cfg.to_dict(),
        "run": {
            "seed": result.seed,
            "replication": replication,
            "arrival_window_min": cfg.arrival_window_min,
            "end_time_min": result.end_time,
            "orders_accepted": result.orders_accepted,
            "rejected_pick_draws": result.rejected_pick_draws,
            "initial_state": "empty system, all workers idle",
            "first_arrival": "after one sampled interarrival time",
            "queue_discipline": "FIFO at every station",
            "transfer_time_min": 0.0,
            "worker_choice": "the worker who has been idle longest takes the next order",
            "picking_nonpositive_draws": "rejected and redrawn (truncated normal)",
        },
        "stations": [
            {"id": s, "label": STATION_LABELS[s], "workers": result.stations[s]} for s in STATIONS
        ],
        "event_types": list(EVENT_TYPES),
        "event_fields": EVENT_FIELD_DOCS,
        "events": [e.to_dict() for e in result.events],
        "summary": summary,
    }


def export_trace(config: ScenarioConfig, seed: int, out_dir: Path, replication: int | None = None) -> Path:
    result = run_simulation(config, seed=seed)
    doc = build_trace_document(result, replication)
    return write_trace_json(doc, Path(out_dir) / f"{config.scenario_id}.json")


def export_demo_traces(
    out_dir: str | Path = DEFAULT_TRACE_DIR,
    base_seed: int = DEFAULT_BASE_SEED,
    replication: int = 1,
    arrival_window_min: float = 480.0,
) -> list[Path]:
    out_dir = Path(out_dir)
    seed = replication_seed(base_seed, replication)
    paths: list[Path] = []
    manifest = []
    for cfg in assignment_scenarios(arrival_window_min):
        path = export_trace(cfg, seed, out_dir, replication)
        paths.append(path)
        with path.open(encoding="utf-8") as f:
            doc = json.load(f)
        manifest.append(
            {
                "scenario_id": cfg.scenario_id,
                "label": cfg.label,
                "file": path.name,
                "pickers": cfg.pickers,
                "packers": cfg.packers,
                "qc_inspectors": cfg.qc_inspectors,
                "mean_interarrival_min": cfg.mean_interarrival_min,
                "seed": seed,
                "replication": replication,
                "orders_accepted": doc["run"]["orders_accepted"],
                "events": len(doc["events"]),
            }
        )
    index = {
        "schema": TRACE_SCHEMA + "-index",
        "schema_version": TRACE_SCHEMA_VERSION,
        "time_unit": "minutes",
        "default_scenario": "p4_ia2",
        "traces": manifest,
    }
    (out_dir / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    paths.append(out_dir / "index.json")
    return paths
