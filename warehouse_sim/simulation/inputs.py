"""Random (and fixed) inputs for the model.

Why a separate module? The model only asks "when does the next order arrive?"
and "how long will this order take at each station?". Keeping the answers
here makes the randomness easy to inspect, to reproduce from a seed, and to
replace with fixed numbers in the hand-checked test.

Random-number design
--------------------
* One integer seed per run. ``numpy.random.SeedSequence(seed).spawn(3)`` makes
  three independent streams: arrivals, picking and packing. (QC is
  deterministic and needs no stream.)
* Every order draws its picking and packing time once, when it arrives, in
  arrival order. So order number k always gets the k-th draw of each stream.
* Common random numbers: all six scenarios in the same replication use the
  same seed. Order k then has the same picking and packing times in every
  scenario, and its interarrival gap is the same standard exponential draw
  scaled by the scenario's mean (numpy computes Exp(mean) as
  mean x standard exponential). Scenarios are therefore *paired* by
  replication, which sharpens the comparison of 3 vs 4 vs 5 pickers.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import numpy as np

from .config import ScenarioConfig


class InputSource(Protocol):
    """What the model needs from an input source."""

    def next_interarrival(self) -> float | None:
        """Minutes until the next external arrival, or None for 'no more orders'."""

    def service_times(self) -> dict[str, float]:
        """Picking, packing and QC durations (minutes) for the next new order."""


class RandomInputs:
    """Seeded random inputs that follow the assignment's distributions."""

    def __init__(self, config: ScenarioConfig, seed: int):
        self.config = config
        self.seed = int(seed)
        arrival_ss, picking_ss, packing_ss = np.random.SeedSequence(self.seed).spawn(3)
        self._arrival_rng = np.random.default_rng(arrival_ss)
        self._picking_rng = np.random.default_rng(picking_ss)
        self._packing_rng = np.random.default_rng(packing_ss)
        # How many Normal(8, 2) draws were <= 0 and redrawn (expected ~0:
        # P(X <= 0) = P(Z <= -4) is about 3 in 100,000).
        self.rejected_pick_draws = 0

    def next_interarrival(self) -> float:
        # numpy's `scale` argument is the MEAN (1 / rate), not the rate.
        return float(self._arrival_rng.exponential(scale=self.config.mean_interarrival_min))

    def picking_time(self) -> float:
        """Normal(mean, sd) truncated to positive values by rejection."""
        while True:
            x = float(self._picking_rng.normal(self.config.pick_mean_min, self.config.pick_sd_min))
            if x > 0.0:
                return x
            self.rejected_pick_draws += 1

    def packing_time(self) -> float:
        return float(self._packing_rng.uniform(self.config.pack_min_min, self.config.pack_max_min))

    def qc_time(self) -> float:
        return float(self.config.qc_time_min)

    def service_times(self) -> dict[str, float]:
        return {
            "picking": self.picking_time(),
            "packing": self.packing_time(),
            "qc": self.qc_time(),
        }


class FixedInputs:
    """Hand-specified arrival times and durations, for verification tests.

    ``arrival_times`` are absolute times (minutes, nondecreasing).
    ``service_times`` holds one {station: minutes} dict per order.
    """

    def __init__(self, arrival_times: Sequence[float], service_times: Sequence[dict[str, float]]):
        if len(arrival_times) != len(service_times):
            raise ValueError("need one service-time dict per arrival")
        if any(b < a for a, b in zip(arrival_times, arrival_times[1:])):
            raise ValueError("arrival_times must be nondecreasing")
        self._arrivals = list(arrival_times)
        self._services = [dict(s) for s in service_times]
        self._next_arrival = 0
        self._next_service = 0
        self._last_time = 0.0
        self.seed = None
        self.rejected_pick_draws = 0

    def next_interarrival(self) -> float | None:
        if self._next_arrival >= len(self._arrivals):
            return None
        t = self._arrivals[self._next_arrival]
        self._next_arrival += 1
        gap = t - self._last_time
        self._last_time = t
        return gap

    def service_times(self) -> dict[str, float]:
        s = self._services[self._next_service]
        self._next_service += 1
        return s
