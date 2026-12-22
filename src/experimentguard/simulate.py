"""Simulated binary-outcome A/B experiments with a known true lift."""

import math
import numbers
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class SimulatedExperiment:
    """Aggregate counts of one simulated experiment.

    Field names match the keyword arguments of ``two_proportion_ztest``, so
    ``two_proportion_ztest(**dataclasses.asdict(experiment))`` works directly.
    """

    successes_control: int
    total_control: int
    successes_treatment: int
    total_treatment: int


def _check_positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ValueError(f"{name} must be a positive integer, got {value!r}")
    n = int(value)
    if n <= 0:
        raise ValueError(f"{name} must be a positive integer, got {n}")
    return n


def simulate_binary_experiment(
    *,
    baseline_rate: float,
    relative_lift: float,
    n_per_arm: int,
    seed: int | np.random.Generator | None = None,
) -> SimulatedExperiment:
    """Simulate one two-arm experiment with a known true relative lift.

    The control arm converts at ``baseline_rate`` and the treatment arm at
    ``baseline_rate * (1 + relative_lift)``. Each of ``2 * n_per_arm`` users is
    assigned to treatment independently with probability 0.5, so arm sizes are
    random (docs/ademp.md, Amendment 1). Only the aggregate counts are simulated
    (``rng.binomial``), which is all the proportion tests need. Use
    ``relative_lift=0.0`` for an A/A experiment.

    Args:
        baseline_rate: Control conversion rate, strictly between 0 and 1.
        relative_lift: True relative lift of treatment over control. Must be
            finite and greater than -1, with
            ``baseline_rate * (1 + relative_lift) <= 1``.
        n_per_arm: Expected (planned) users per arm, a positive integer. The
            realized sizes add to ``2 * n_per_arm``. For very small values an
            arm can be empty, which ``two_proportion_ztest`` rejects.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Passing an ``int`` creates a fresh generator (identical calls
            repeat); passing an existing ``Generator`` uses it directly and
            advances its state across calls. Draw order: treatment arm size,
            control conversions, treatment conversions.

    Returns:
        A frozen :class:`SimulatedExperiment` with plain Python ``int`` fields.

    Raises:
        ValueError: If ``baseline_rate`` is not strictly between 0 and 1; if
            ``relative_lift`` is not finite and greater than -1; if the
            treatment rate would exceed 1; or if ``n_per_arm`` is not a positive
            integer.
    """
    # Written this way, NaN also fails the range check.
    if not 0 < baseline_rate < 1:
        raise ValueError(f"baseline_rate must be between 0 and 1, got {baseline_rate}")
    # inf > -1 is true, so finiteness needs its own check; the message names both.
    if not (math.isfinite(relative_lift) and relative_lift > -1):
        raise ValueError(
            f"relative_lift must be greater than -1 and finite, got {relative_lift}"
        )
    n = _check_positive_int("n_per_arm", n_per_arm)

    target_rate = baseline_rate * (1 + relative_lift)
    if target_rate > 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_lift) must be at most 1, "
            f"got {target_rate}"
        )

    rng = np.random.default_rng(seed)
    n_trt = int(rng.binomial(2 * n, 0.5))
    n_ctrl = 2 * n - n_trt
    successes_control = int(rng.binomial(n_ctrl, baseline_rate))
    successes_treatment = int(rng.binomial(n_trt, target_rate))

    return SimulatedExperiment(
        successes_control=successes_control,
        total_control=n_ctrl,
        successes_treatment=successes_treatment,
        total_treatment=n_trt,
    )
