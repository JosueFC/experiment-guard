"""Simulated binary-outcome A/B experiments with a known true lift."""

import math
import numbers
from dataclasses import dataclass

import numpy as np

from experimentguard.proportions import two_proportion_ztest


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


@dataclass(frozen=True, slots=True)
class ConversionLog:
    """Event ids for the conversions of one simulated experiment."""

    control_event_ids: tuple[int, ...]
    treatment_event_ids: tuple[int, ...]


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
    cluster_size: int = 1,
    treatment_loss: float = 0.0,
    seed: int | np.random.Generator | None = None,
) -> SimulatedExperiment:
    """Simulate one two-arm experiment with a known true relative lift.

    The control arm converts at ``baseline_rate`` and the treatment arm at
    ``baseline_rate * (1 + relative_lift)``. Each of ``2 * n_per_arm`` users is
    assigned to treatment independently with probability 0.5, so arm sizes are
    random (docs/ademp.md, Amendment 1). With ``cluster_size`` above 1, whole
    clusters are assigned instead, which leaves the expected arm size unchanged
    and multiplies its variance by ``cluster_size``. Conversions are still
    independent between users (outcome correlation is not simulated).

    Only the aggregate counts are simulated (``rng.binomial``), which is all the
    proportion tests need. Use ``relative_lift=0.0`` for an A/A experiment.

    Args:
        baseline_rate: Control conversion rate, strictly between 0 and 1.
        relative_lift: True relative lift of treatment over control. Must be
            finite and greater than -1, with
            ``baseline_rate * (1 + relative_lift) <= 1``.
        n_per_arm: Expected (planned) users per arm, a positive integer. The
            realized sizes add to ``2 * n_per_arm``. For very small values an
            arm can be empty, which ``two_proportion_ztest`` rejects.
        cluster_size: Users per assignment cluster, a positive integer that
            divides ``2 * n_per_arm``. The default, 1, assigns each user
            individually.
        treatment_loss: Probability that a treatment user is lost, between 0
            and 1 inclusive. Lost users are removed only from treatment
            non-converters, so losing more than the available non-converters
            leaves only converters.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Passing an ``int`` creates a fresh generator (identical calls
            repeat); passing an existing ``Generator`` uses it directly and
            advances its state across calls. Draw order: number of treatment
            clusters, control conversions, treatment conversions, and (only
            when ``treatment_loss > 0``) lost treatment users.

    Returns:
        A frozen :class:`SimulatedExperiment` with plain Python ``int`` fields.

    Raises:
        ValueError: If ``baseline_rate`` is not strictly between 0 and 1; if
            ``relative_lift`` is not finite and greater than -1; if the
            treatment rate would exceed 1; if ``n_per_arm`` or ``cluster_size`` is
            not a positive integer; if ``2 * n_per_arm`` is not divisible by
            ``cluster_size``; or if ``treatment_loss`` is not between 0 and 1.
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
    m = _check_positive_int("cluster_size", cluster_size)
    if (2 * n) % m != 0:
        raise ValueError(
            f"2 * n_per_arm ({2 * n}) must be divisible by cluster_size ({m})"
        )
    # Written this way, NaN also fails the range check.
    if not 0 <= treatment_loss <= 1:
        raise ValueError(
            f"treatment_loss must be between 0 and 1, got {treatment_loss}"
        )

    target_rate = baseline_rate * (1 + relative_lift)
    if target_rate > 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_lift) must be at most 1, "
            f"got {target_rate}"
        )

    rng = np.random.default_rng(seed)
    n_trt = int(rng.binomial(2 * n // m, 0.5)) * m
    n_ctrl = 2 * n - n_trt
    successes_control = int(rng.binomial(n_ctrl, baseline_rate))
    successes_treatment = int(rng.binomial(n_trt, target_rate))

    if treatment_loss > 0:
        lost = int(rng.binomial(n_trt, treatment_loss))
        non_converters = n_trt - successes_treatment
        n_trt -= min(lost, non_converters)

    return SimulatedExperiment(
        successes_control=successes_control,
        total_control=n_ctrl,
        successes_treatment=successes_treatment,
        total_treatment=n_trt,
    )


@dataclass(frozen=True, slots=True)
class PeekingExperiment:
    """Result of one simulated experiment with repeated interim looks."""

    experiment: SimulatedExperiment
    stopping_look: int
    nonfinite_looks: int


def simulate_peeking_experiment(
    *,
    baseline_rate: float,
    relative_lift: float,
    n_per_arm: int,
    n_looks: int,
    seed: int | np.random.Generator | None = None,
) -> PeekingExperiment:
    """Simulate a two-arm experiment that is tested after each of several batches.

    Users arrive in ``n_looks`` equal batches of ``2 * n_per_arm / n_looks``.
    After each batch the unpooled z-test is run on the cumulative counts, and the
    experiment stops at the first look with p < 0.05, or else at the last look
    (docs/ademp.md, Amendment 10). A look with an empty arm or a non-finite
    p-value does not stop it. There is no clustering or treatment loss.

    Args:
        baseline_rate: Control conversion rate, strictly between 0 and 1.
        relative_lift: True relative lift of treatment over control. Must be
            finite and greater than -1, with
            ``baseline_rate * (1 + relative_lift) <= 1``.
        n_per_arm: Planned users per arm, a positive integer.
        n_looks: Number of looks, a positive integer that divides
            ``2 * n_per_arm``.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Draw order, for each look in turn: treatment users, control
            conversions, treatment conversions. All looks are drawn even after
            an early stop. With ``n_looks=1`` the draws are those of
            :func:`simulate_binary_experiment` without clusters or loss.

    Returns:
        A frozen :class:`PeekingExperiment`: the cumulative counts at the
        stopping look, that look's number (from 1), and the number of looks up
        to it that had no finite p-value.

    Raises:
        ValueError: If ``baseline_rate``, ``relative_lift`` or the treatment rate
            is out of range; if ``n_per_arm`` or ``n_looks`` is not a positive
            integer; or if ``2 * n_per_arm`` is not divisible by ``n_looks``.
    """
    # Written this way, NaN also fails the range check.
    if not 0 < baseline_rate < 1:
        raise ValueError(f"baseline_rate must be between 0 and 1, got {baseline_rate}")
    if not (math.isfinite(relative_lift) and relative_lift > -1):
        raise ValueError(
            f"relative_lift must be greater than -1 and finite, got {relative_lift}"
        )
    n = _check_positive_int("n_per_arm", n_per_arm)
    k = _check_positive_int("n_looks", n_looks)
    if (2 * n) % k != 0:
        raise ValueError(f"2 * n_per_arm ({2 * n}) must be divisible by n_looks ({k})")

    target_rate = baseline_rate * (1 + relative_lift)
    if target_rate > 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_lift) must be at most 1, "
            f"got {target_rate}"
        )

    rng = np.random.default_rng(seed)
    batch_size = (2 * n) // k

    s_ctrl = n_ctrl = s_trt = n_trt = 0
    stopping_look = k
    nonfinite_looks = 0
    stopped_exp: SimulatedExperiment | None = None

    for look in range(1, k + 1):
        b_trt = int(rng.binomial(batch_size, 0.5))
        b_ctrl = batch_size - b_trt
        b_s_ctrl = int(rng.binomial(b_ctrl, baseline_rate))
        b_s_trt = int(rng.binomial(b_trt, target_rate))

        # Keep drawing after a stop, but leave the totals alone.
        if stopped_exp is not None:
            continue

        n_ctrl += b_ctrl
        n_trt += b_trt
        s_ctrl += b_s_ctrl
        s_trt += b_s_trt

        if n_ctrl == 0 or n_trt == 0:
            p_value = math.nan
        else:
            p_value = two_proportion_ztest(
                successes_control=s_ctrl,
                total_control=n_ctrl,
                successes_treatment=s_trt,
                total_treatment=n_trt,
            ).p_value

        if not math.isfinite(p_value):
            nonfinite_looks += 1
        elif p_value < 0.05:
            stopping_look = look
            stopped_exp = SimulatedExperiment(
                successes_control=s_ctrl,
                total_control=n_ctrl,
                successes_treatment=s_trt,
                total_treatment=n_trt,
            )

    if stopped_exp is None:
        stopped_exp = SimulatedExperiment(
            successes_control=s_ctrl,
            total_control=n_ctrl,
            successes_treatment=s_trt,
            total_treatment=n_trt,
        )

    return PeekingExperiment(
        experiment=stopped_exp,
        stopping_look=stopping_look,
        nonfinite_looks=nonfinite_looks,
    )


def simulate_conversion_log(
    experiment: SimulatedExperiment,
    *,
    duplicate_rate: float = 0.0,
    seed: int | np.random.Generator | None = None,
) -> ConversionLog:
    """List one id per conversion, and log some conversions twice.

    For tests and demos (docs/ademp.md, Amendment 8). Ids are 1, 2, 3 and so on,
    and continue from the control arm into the treatment arm, so the arms never
    share an id.

    Args:
        experiment: The experiment whose conversions are listed.
        duplicate_rate: Probability that a conversion is logged a second time with
            the same id, between 0 and 1 inclusive. The same rate applies to both
            arms. The default, 0, gives a healthy log.
        seed: Seed or random generator passed to ``np.random.default_rng``.

    Returns:
        A frozen :class:`ConversionLog` with one tuple of ids for each arm.

    Raises:
        ValueError: If ``duplicate_rate`` is not between 0 and 1.
    """
    if not 0 <= duplicate_rate <= 1:
        raise ValueError(
            f"duplicate_rate must be between 0 and 1, got {duplicate_rate}"
        )

    n_ctrl = experiment.successes_control
    n_trt = experiment.successes_treatment
    ctrl_ids = np.arange(1, n_ctrl + 1)
    trt_ids = np.arange(n_ctrl + 1, n_ctrl + n_trt + 1)

    rng = np.random.default_rng(seed)
    if duplicate_rate > 0:
        ctrl_twice = rng.random(n_ctrl) < duplicate_rate
        trt_twice = rng.random(n_trt) < duplicate_rate
        ctrl_ids = np.repeat(ctrl_ids, 1 + ctrl_twice)
        trt_ids = np.repeat(trt_ids, 1 + trt_twice)

    return ConversionLog(
        control_event_ids=tuple(ctrl_ids.tolist()),
        treatment_event_ids=tuple(trt_ids.tolist()),
    )
