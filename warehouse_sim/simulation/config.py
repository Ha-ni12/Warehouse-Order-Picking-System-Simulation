"""Scenario configuration for the warehouse order picking model.

Everything is measured in MINUTES.

Assignment inputs (from the project brief) are the defaults below:
staffing 4 / 2 / 1, exponential interarrival times with MEAN 2 minutes,
picking Normal(8, 2), packing Uniform(3, 5) and QC exactly 2 minutes.

Modeling assumptions that are ours, not the instructor's, are marked
"ASSUMPTION" and are also listed in the README.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

# The fixed route every order follows. Order matters.
STATIONS: tuple[str, ...] = ("picking", "packing", "qc")

STATION_LABELS: dict[str, str] = {
    "picking": "Picking",
    "packing": "Packing",
    "qc": "Quality control",
}

# Worker ID prefixes used in the trace, e.g. PICK-1, PACK-2, QC-1.
WORKER_PREFIX: dict[str, str] = {"picking": "PICK", "packing": "PACK", "qc": "QC"}


@dataclass(frozen=True)
class ScenarioConfig:
    """One warehouse configuration. Frozen so a run cannot change it."""

    pickers: int = 4
    packers: int = 2
    qc_inspectors: int = 1

    # Exponential interarrival time, given as its MEAN in minutes.
    # The rate is 1 / mean: a 2-minute mean is 0.5 orders/minute (30/hour).
    mean_interarrival_min: float = 2.0

    # ASSUMPTION: orders are accepted for one 480-minute (8-hour) shift,
    # then every accepted order is finished (overtime is reported separately).
    arrival_window_min: float = 480.0

    # Picking ~ Normal(mean, sd). 2 is the STANDARD DEVIATION (assumption on
    # notation). Nonpositive draws are rejected and redrawn (see inputs.py).
    pick_mean_min: float = 8.0
    pick_sd_min: float = 2.0

    # Packing ~ Uniform(min, max).
    pack_min_min: float = 3.0
    pack_max_min: float = 5.0

    # QC takes exactly this long for every order; every order goes through QC.
    qc_time_min: float = 2.0

    def __post_init__(self) -> None:
        for name in ("pickers", "packers", "qc_inspectors"):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be at least 1")
        if self.mean_interarrival_min <= 0:
            raise ValueError("mean_interarrival_min must be positive")
        if self.arrival_window_min <= 0:
            raise ValueError("arrival_window_min must be positive")
        if not self.pack_min_min <= self.pack_max_min:
            raise ValueError("pack_min_min must not exceed pack_max_min")

    # ---- derived values -------------------------------------------------

    @property
    def arrival_rate_per_min(self) -> float:
        """Exponential rate lambda = 1 / mean (orders per minute)."""
        return 1.0 / self.mean_interarrival_min

    @property
    def arrival_rate_per_hour(self) -> float:
        return 60.0 * self.arrival_rate_per_min

    @property
    def scenario_id(self) -> str:
        """Short, file-name-safe identifier, e.g. 'p4_ia2' or 'p3_ia1.5'."""
        return f"p{self.pickers}_ia{self.mean_interarrival_min:g}"

    @property
    def label(self) -> str:
        return (
            f"{self.pickers} pickers, 1 order every {self.mean_interarrival_min:g} min "
            f"({self.arrival_rate_per_hour:g}/h)"
        )

    def workers(self, station: str) -> int:
        return {"picking": self.pickers, "packing": self.packers, "qc": self.qc_inspectors}[station]

    def worker_ids(self, station: str) -> list[str]:
        return [f"{WORKER_PREFIX[station]}-{i}" for i in range(1, self.workers(station) + 1)]

    def mean_service_min(self, station: str) -> float:
        """Nominal mean service time (ignores the tiny effect of truncating the normal)."""
        return {
            "picking": self.pick_mean_min,
            "packing": (self.pack_min_min + self.pack_max_min) / 2.0,
            "qc": self.qc_time_min,
        }[station]

    def capacity_per_hour(self, station: str) -> float:
        """Nominal capacity = workers x 60 / mean service time."""
        return self.workers(station) * 60.0 / self.mean_service_min(station)

    def offered_load(self, station: str) -> float:
        """rho = arrival rate / capacity. rho >= 1 means the queue cannot settle down."""
        return self.arrival_rate_per_hour / self.capacity_per_hour(station)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(
            scenario_id=self.scenario_id,
            label=self.label,
            arrival_rate_per_min=self.arrival_rate_per_min,
            arrival_rate_per_hour=self.arrival_rate_per_hour,
        )
        return d


BASELINE = ScenarioConfig()

PICKER_LEVELS: tuple[int, ...] = (3, 4, 5)
MEAN_INTERARRIVAL_LEVELS: tuple[float, ...] = (2.0, 1.5)


def assignment_scenarios(arrival_window_min: float = 480.0) -> list[ScenarioConfig]:
    """The six required combinations: pickers {3,4,5} x mean interarrival {2, 1.5}.

    Packing and QC staffing stay at the baseline (2 packers, 1 inspector).
    """
    return [
        ScenarioConfig(
            pickers=p,
            mean_interarrival_min=m,
            arrival_window_min=arrival_window_min,
        )
        for m in MEAN_INTERARRIVAL_LEVELS
        for p in PICKER_LEVELS
    ]
