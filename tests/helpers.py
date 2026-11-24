"""Shared helpers for the verification tests."""

from __future__ import annotations

from warehouse_sim.simulation import FixedInputs, ScenarioConfig, run_simulation

ONE_EACH = ScenarioConfig(pickers=1, packers=1, qc_inspectors=1)
FIXED = {"picking": 8.0, "packing": 4.0, "qc": 2.0}


def two_order_run():
    """Hand-checkable case: one worker per stage, orders at minute 0 and 1,
    8 min picking, 4 min packing, 2 min QC for both."""
    inputs = FixedInputs([0.0, 1.0], [FIXED, FIXED])
    return run_simulation(ONE_EACH, inputs=inputs)
