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
