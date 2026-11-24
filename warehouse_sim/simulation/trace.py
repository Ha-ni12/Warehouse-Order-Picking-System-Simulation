"""Event recording and the versioned JSON trace format.

The trace is the single source of truth shared by the analysis code and the
3D viewer. Each row is one state change, in the exact order SimPy executed it:

    seq      event sequence number (0, 1, 2, ...); breaks ties between
             events that share a timestamp
    t        simulation time in minutes
    type     run_start | arrive | start | end | depart | arrivals_closed | run_end
    order    order ID (1, 2, 3, ... in arrival order), or null for run events
    station  picking | packing | qc, or null for depart and run events
    worker   worker ID such as PICK-2 for start/end, otherwise null
    source   for 'arrive': where the order came from (external, picking, packing)
    q        orders WAITING in that station's queue right after this event
    busy     busy workers at that station right after this event

Event meaning (matches the event graph from class):

    arrive  order joins the station's FIFO queue          q += 1
    start   order leaves the queue and takes a worker     q -= 1, busy += 1
    end     worker finishes and is released               busy -= 1
    depart  order leaves the system after QC (no state change at a station)
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

TRACE_SCHEMA = "warehouse-order-picking-trace"
TRACE_SCHEMA_VERSION = "1.0.0"

EVENT_TYPES = ("run_start", "arrive", "start", "end", "depart", "arrivals_closed", "run_end")

EVENT_FIELD_DOCS: dict[str, str] = {
    "seq": "Event sequence number; strictly increasing; orders events that share a timestamp.",
    "t": "Simulation time in minutes.",
    "type": "run_start | arrive | start | end | depart | arrivals_closed | run_end",
    "order": "Order ID (1-based, in external arrival order); null for run-level events.",
    "station": "picking | packing | qc; null for depart and run-level events.",
    "worker": "Worker ID (e.g. PICK-2) for start and end events; otherwise null.",
    "source": "For arrive events: external, picking or packing. Otherwise null.",
    "q": "Orders waiting in this station's queue immediately after the event.",
    "busy": "Busy workers at this station immediately after the event.",
}


@dataclass(frozen=True)
class TraceEvent:
    seq: int
    t: float
    type: str
    order: int | None = None
    station: str | None = None
    worker: str | None = None
    source: str | None = None
    q: int | None = None
    busy: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TraceEvent":
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__})


class TraceRecorder:
    """Appends TraceEvents with a global sequence number."""

    def __init__(self) -> None:
        self.events: list[TraceEvent] = []

    def record(
        self,
        t: float,
        type_: str,
        order: int | None = None,
        station: str | None = None,
        worker: str | None = None,
        source: str | None = None,
        q: int | None = None,
        busy: int | None = None,
    ) -> TraceEvent:
        if type_ not in EVENT_TYPES:
            raise ValueError(f"unknown event type {type_!r}")
        ev = TraceEvent(
            seq=len(self.events),
            t=float(t),
            type=type_,
            order=order,
            station=station,
            worker=worker,
            source=source,
            q=q,
            busy=busy,
        )
        self.events.append(ev)
        return ev


# ---- JSON trace documents -------------------------------------------------


def write_trace_json(document: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Floats are written with Python's shortest round-trip repr, so reading
    # the file back gives bit-identical times.
    with path.open("w", encoding="utf-8") as f:
        json.dump(document, f, separators=(",", ":"), ensure_ascii=False)
        f.write("\n")
    return path


def read_trace_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("schema") != TRACE_SCHEMA:
        raise ValueError(f"{path}: not a {TRACE_SCHEMA} file")
    major = str(doc.get("schema_version", "")).split(".")[0]
    if major != TRACE_SCHEMA_VERSION.split(".")[0]:
        raise ValueError(
            f"{path}: schema_version {doc.get('schema_version')} is not compatible "
            f"with {TRACE_SCHEMA_VERSION}"
        )
    return doc


def events_from_document(doc: dict[str, Any]) -> list[TraceEvent]:
    return [TraceEvent.from_dict(e) for e in doc["events"]]
