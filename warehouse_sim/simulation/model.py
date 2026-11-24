"""The SimPy discrete-event model.

Route for every order:

    external arrival -> picking -> packing -> quality control (QC) -> departure

How the SimPy code maps onto the event graph
--------------------------------------------
Each station has a FIFO queue and a pool of named workers. The pool is a
``simpy.Store`` holding the IDs of the *free* workers. SimPy serves pending
``get()`` requests strictly in the order they were made, so the queue is FIFO.

For one order at one station:

* ARRIVE  -> q += 1, then ask the store for a worker (``yield get()``).
* START   -> the request is granted: q -= 1, busy += 1. This happens at once
             if a worker is free (condition busy < capacity in the event graph).
* END     -> after the service delay: busy -= 1 and the worker ID goes back
             into the store. If another order is waiting (q > 0), SimPy hands
             the worker to it at the SAME simulation time, which is the
             "{Q>0} -> start" edge of the event graph.
* The order then ARRIVES at the next station at the same timestamp
  (zero transfer time), or DEPARTS after QC.

Only the external arrival process schedules the next external arrival.
Internal arrivals (at packing and QC) come only from finishing the previous
station, so a finished pick can never increment the packing queue twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import simpy

from .config import STATIONS, ScenarioConfig
from .inputs import InputSource, RandomInputs
from .trace import TraceEvent, TraceRecorder


class Station:
    """A FIFO queue in front of ``capacity`` identical, named workers."""

    def __init__(self, env: simpy.Environment, station_id: str, worker_ids: list[str]):
        self.env = env
        self.id = station_id
        self.capacity = len(worker_ids)
        # Free worker IDs. The worker who has been idle longest is used first.
        self.free_workers = simpy.Store(env)
        self.free_workers.items.extend(worker_ids)
        # State variables from the event graph.
        self.queue_length = 0  # Q: orders waiting (not yet in service)
        self.busy = 0  # B: workers currently serving an order


@dataclass
class SimulationResult:
    config: ScenarioConfig
    seed: int | None
    events: list[TraceEvent]
    end_time: float
    orders_accepted: int
    rejected_pick_draws: int = 0
    stations: dict[str, list[str]] = field(default_factory=dict)


class WarehouseModel:
    """Builds the stations and processes for one simulation run."""

    def __init__(self, config: ScenarioConfig, inputs: InputSource):
        self.config = config
        self.inputs = inputs
        self.env = simpy.Environment()
        self.recorder = TraceRecorder()
        self.stations = [
            Station(self.env, sid, config.worker_ids(sid)) for sid in STATIONS
        ]
        self.orders_accepted = 0

    # -- logging helpers ---------------------------------------------------

    def _log(self, type_: str, order: int, station: Station | None, **extra) -> None:
        self.recorder.record(
            self.env.now,
            type_,
            order=order,
            station=station.id if station else None,
            q=station.queue_length if station else None,
            busy=station.busy if station else None,
            **extra,
        )

    # -- processes ---------------------------------------------------------

    def external_arrivals(self):
        """Generates external arrivals until the arrival window closes.

        The first order arrives after one sampled interarrival time (not at 0).
        An order is accepted only if it arrives strictly before closing time.
        """
        window = self.config.arrival_window_min
        while True:
            gap = self.inputs.next_interarrival()
            if gap is None or self.env.now + gap >= window:
                return
            yield self.env.timeout(gap)
            self.orders_accepted += 1
            order_id = self.orders_accepted
            # Durations are drawn now, in arrival order (see inputs.py).
            service_times = self.inputs.service_times()
            self.env.process(self.order_journey(order_id, service_times))

    def order_journey(self, order_id: int, service_times: dict[str, float]):
        """One order's path through picking, packing and QC."""
        source = "external"
        for station in self.stations:
            # ARRIVE: join the FIFO queue exactly once.
            station.queue_length += 1
            self._log("arrive", order_id, station, source=source)

            # Wait (possibly zero time) for a free worker.
            worker = yield station.free_workers.get()

            # START: leave the queue, occupy one worker.
            station.queue_length -= 1
            station.busy += 1
            self._log("start", order_id, station, worker=worker)

            yield self.env.timeout(service_times[station.id])

            # END: release the worker. A waiting order may take it at this
            # same timestamp; the order itself moves on with zero transfer time.
            station.busy -= 1
            self._log("end", order_id, station, worker=worker)
            station.free_workers.put(worker)
            source = station.id

        # DEPART after QC.
        self._log("depart", order_id, None)

    def close_arrivals(self):
        yield self.env.timeout(self.config.arrival_window_min)
        self.recorder.record(self.env.now, "arrivals_closed")

    # -- run ---------------------------------------------------------------

    def run(self) -> SimulationResult:
        self.recorder.record(0.0, "run_start")
        self.env.process(self.close_arrivals())
        self.env.process(self.external_arrivals())
        # No time limit: the run ends when the last accepted order departs
        # (and not before the arrival window has closed).
        self.env.run()
        self.recorder.record(self.env.now, "run_end")
        return SimulationResult(
            config=self.config,
            seed=getattr(self.inputs, "seed", None),
            events=self.recorder.events,
            end_time=self.env.now,
            orders_accepted=self.orders_accepted,
            rejected_pick_draws=getattr(self.inputs, "rejected_pick_draws", 0),
            stations={s.id: self.config.worker_ids(s.id) for s in self.stations},
        )


def run_simulation(
    config: ScenarioConfig,
    seed: int | None = None,
    inputs: InputSource | None = None,
) -> SimulationResult:
    """Run one replication. Give either a seed (random inputs) or fixed inputs."""
    if inputs is None:
        if seed is None:
            raise ValueError("give a seed or an InputSource")
        inputs = RandomInputs(config, seed)
    return WarehouseModel(config, inputs).run()
