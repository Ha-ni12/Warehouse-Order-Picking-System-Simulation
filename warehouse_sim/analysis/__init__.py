"""Analysis layer: metrics from traces, replications, confidence intervals, plots and exports."""

from .metrics import METRIC_INFO, order_timelines, run_metrics, time_weighted_totals
from .stats import paired_difference_interval, t_interval

__all__ = [
    "METRIC_INFO",
    "order_timelines",
    "run_metrics",
    "time_weighted_totals",
    "paired_difference_interval",
    "t_interval",
]
