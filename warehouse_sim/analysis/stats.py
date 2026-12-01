"""Confidence intervals across independent replications.

Each replication contributes ONE number per metric (for example, its mean
cycle time). Orders inside a run are correlated with each other, so they are
never pooled as if they were independent observations.

95% Student-t interval:  mean +/- t(0.975, n-1) * s / sqrt(n)
where s is the sample standard deviation of the n replication values.

For a paired comparison (same seeds, common random numbers), the interval is
computed the same way, but from the n replication-level DIFFERENCES.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class Interval:
    n: int
    mean: float
    sd: float
    half_width: float
    ci_low: float
    ci_high: float
    confidence: float = 0.95

    def to_dict(self) -> dict:
        return asdict(self)


def t_interval(values: Sequence[float], confidence: float = 0.95) -> Interval:
    x = np.asarray(values, dtype=float)
    n = x.size
    if n == 0:
        raise ValueError("need at least one value")
    mean = float(x.mean())
    if n == 1:
        return Interval(1, mean, float("nan"), float("nan"), float("nan"), float("nan"), confidence)
    sd = float(x.std(ddof=1))
    t_crit = float(stats.t.ppf(0.5 + confidence / 2.0, df=n - 1))
    hw = t_crit * sd / np.sqrt(n)
    return Interval(n, mean, sd, float(hw), mean - float(hw), mean + float(hw), confidence)


def paired_difference_interval(
    a: Sequence[float], b: Sequence[float], confidence: float = 0.95
) -> Interval:
    """Interval for mean(b - a), using the replication-by-replication differences."""
    a_arr = np.asarray(a, dtype=float)
    b_arr = np.asarray(b, dtype=float)
    if a_arr.shape != b_arr.shape:
        raise ValueError("paired samples must have the same length")
    return t_interval(b_arr - a_arr, confidence)


def required_replications(
    values: Sequence[float],
    target_half_width: float,
    confidence: float = 0.95,
    max_iterations: int = 100,
) -> int:
    """How many replications n* are needed for the CI half-width to fall to β.

    Uses the standard sequential procedure from the simulation course
    (Law & Kelton, "estimated replications for a specified error"):

        n* = ceil( ( t_{1-α/2, n-1} * s / β )^2 )

    where ``s`` is the sample standard deviation of the pilot replication
    values and β is the desired half-width (the "specified error margin").
    Because the critical value depends on the degrees of freedom (n-1), the
    formula is iterated from the pilot size until ``n`` stops changing.

    Parameters
    ----------
    values
        Pilot replication-level observations (one number per replication).
    target_half_width
        Desired absolute half-width β (same unit as ``values``). Must be > 0.
    confidence
        Confidence level for the interval (0.90 or 0.95 are typical).

    Returns
    -------
    int
        The required number of replications n* (>= the pilot size, >= 2).
    """
    x = np.asarray(values, dtype=float)
    n = x.size
    if n < 2:
        raise ValueError("need at least two pilot values to estimate variance")
    if target_half_width <= 0:
        raise ValueError("target_half_width must be positive")

    s = float(x.std(ddof=1))
    if s == 0.0:
        # Zero variability: any margin is met with the minimum of 2 replications.
        return 2

    p = 0.5 + confidence / 2.0
    n_star = n
    for _ in range(max_iterations):
        t_crit = float(stats.t.ppf(p, df=max(n_star - 1, 1)))
        n_new = max(2, int(np.ceil((t_crit * s / target_half_width) ** 2)))
        if n_new == n_star:
            break
        n_star = n_new
    return int(n_star)
