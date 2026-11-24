"""Simulation layer: configuration, random inputs, the SimPy model and event recording."""

from .config import (
    BASELINE,
    STATIONS,
    STATION_LABELS,
    ScenarioConfig,
    assignment_scenarios,
)
from .inputs import FixedInputs, RandomInputs
from .model import SimulationResult, WarehouseModel, run_simulation
from .trace import (
    TRACE_SCHEMA,
    TRACE_SCHEMA_VERSION,
    TraceEvent,
    events_from_document,
    read_trace_json,
    write_trace_json,
)

__all__ = [
    "BASELINE",
    "STATIONS",
    "STATION_LABELS",
    "ScenarioConfig",
    "assignment_scenarios",
    "FixedInputs",
    "RandomInputs",
    "SimulationResult",
    "WarehouseModel",
    "run_simulation",
    "TRACE_SCHEMA",
    "TRACE_SCHEMA_VERSION",
    "TraceEvent",
    "events_from_document",
    "read_trace_json",
    "write_trace_json",
]
