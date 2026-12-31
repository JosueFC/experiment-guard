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
    rho: float = 0.0,
    seed: int | np.random.Generator | None = None,
) -> SimulatedExperiment:
    """Simulate one two-arm experiment with a known true relative lift.

    The control arm converts at ``baseline_rate`` and the treatment arm at
    ``baseline_rate * (1 + relative_lift)``. Each of ``2 * n_per_arm`` users is
    assigned to treatment independently with probability 0.5, so arm sizes are
    random (docs/ademp.md, Amendment 1). With ``cluster_size`` above 1, whole
    clusters are assigned instead, which leaves the expected arm size unchanged
    and multiplies its variance by ``cluster_size``. Use ``relative_lift=0.0``
    for an A/A experiment.

    When ``rho == 0`` (the default), conversions are independent between users.
    When ``rho > 0``, each cluster first draws its own conversion rate
    ``q ~ Beta(p * (1 - rho) / rho, (1 - p) * (1 - rho) / rho)`` and then its
    ``cluster_size`` users convert as ``Binomial(cluster_size, q)``. The mean
    conversion rate stays at ``p`` while the variance of the arm rate scales by
    the design effect ``1 + (cluster_size - 1) * rho``.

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
        rho: Intra-cluster correlation of conversions, at least 0 and below 1.
            The default, 0, keeps users independent.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Passing an ``int`` creates a fresh generator (identical calls
            repeat); passing an existing ``Generator`` uses it directly and
            advances its state across calls. Draw order: number of treatment
            clusters; control conversions; treatment conversions; and (only
            when ``treatment_loss > 0``) lost treatment users. With ``rho > 0``,
            each arm's conversions are drawn as its cluster ``q`` values, then
            their conversions.

    Returns:
        A frozen :class:`SimulatedExperiment` with plain Python ``int`` fields.

    Raises:
        ValueError: If ``baseline_rate`` is not in ``(0, 1)``, ``relative_lift``
            is not finite and above ``-1``, ``n_per_arm`` or ``cluster_size`` is
            not a positive integer, ``2 * n_per_arm`` is not divisible by
            ``cluster_size``, ``treatment_loss`` is not in ``[0, 1]``, ``rho`` is
            not in ``[0, 1)`` (including NaN), ``target_rate > 1``, or
            ``rho > 0`` with ``target_rate == 1``.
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
    # Written this way, NaN also fails the range check.
    if not 0 <= rho < 1:
        raise ValueError(f"rho must be at least 0 and below 1, got {rho}")

    target_rate = baseline_rate * (1 + relative_lift)
    if target_rate > 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_lift) must be at most 1, "
            f"got {target_rate}"
        )
    if rho > 0 and target_rate >= 1:
        raise ValueError(
            f"target rate must be strictly below 1 when rho > 0, got {target_rate}"
        )

    rng = np.random.default_rng(seed)
    total_clusters = (2 * n) // m
    k_trt = int(rng.binomial(total_clusters, 0.5))
    k_ctrl = total_clusters - k_trt
    n_trt = k_trt * m
    n_ctrl = k_ctrl * m

    if rho == 0:
        successes_control = int(rng.binomial(n_ctrl, baseline_rate))
        successes_treatment = int(rng.binomial(n_trt, target_rate))
    else:
        conc = (1.0 - rho) / rho
        q_ctrl = rng.beta(
            baseline_rate * conc,
            (1.0 - baseline_rate) * conc,
            size=k_ctrl,
        )
        successes_control = int(rng.binomial(m, q_ctrl).sum())

        q_trt = rng.beta(
            target_rate * conc,
            (1.0 - target_rate) * conc,
            size=k_trt,
        )
        successes_treatment = int(rng.binomial(m, q_trt).sum())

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
    cluster_size: int = 1,
    treatment_loss: float = 0.0,
    rho: float = 0.0,
    seed: int | np.random.Generator | None = None,
) -> PeekingExperiment:
    """Simulate a two-arm experiment that is tested after each of several batches.

    Users arrive in ``n_looks`` equal batches of whole clusters. After each batch
    the unpooled z-test is run on the cumulative counts, and the experiment stops
    at the first look with p < 0.05, or else at the last look (docs/ademp.md,
    Amendment 10). A look with an empty arm or a non-finite p-value does not stop
    it.

    Each look enrols ``c = 2 * n_per_arm / (cluster_size * n_looks)`` clusters,
    each assigned to treatment independently with probability 0.5. When
    ``rho > 0``, each cluster first draws its own conversion rate
    ``q ~ Beta(p * (1 - rho) / rho, (1 - p) * (1 - rho) / rho)`` and then its
    users convert as ``Binomial(cluster_size, q)``. When ``treatment_loss > 0``,
    newly enrolled treatment non-converters are each lost with probability
    ``treatment_loss / (1 - target_rate)``, without regard to cluster, so the
    expected share of treatment users lost is ``treatment_loss``. This differs
    from :func:`simulate_binary_experiment`, which draws the number lost from all
    treatment users.

    Args:
        baseline_rate: Control conversion rate, strictly between 0 and 1.
        relative_lift: True relative lift of treatment over control. Must be
            finite and greater than -1, with
            ``baseline_rate * (1 + relative_lift) <= 1``.
        n_per_arm: Planned users per arm, a positive integer.
        n_looks: Number of looks, a positive integer.
        cluster_size: Users per assignment cluster, a positive integer.
            ``cluster_size * n_looks`` must divide ``2 * n_per_arm``.
        treatment_loss: Expected share of treatment users lost, between 0 and 1.
        rho: Intra-cluster correlation of conversions, at least 0 and below 1.
            The default, 0, keeps users independent.
        seed: Seed or random generator passed to ``np.random.default_rng``.
            Draw order, for each look in turn: treatment clusters; control
            conversions; treatment conversions (with ``rho > 0``, each arm's
            cluster ``q`` values, then its conversions); and, only when
            ``treatment_loss > 0``, lost treatment users. All looks are drawn
            even after an early stop. With ``n_looks=1`` and no loss, the draws
            are those of :func:`simulate_binary_experiment`.

    Returns:
        A frozen :class:`PeekingExperiment`: the cumulative counts at the
        stopping look (without lost users), that look's number (from 1), and the
        number of looks up to it that had no finite p-value.

    Raises:
        ValueError: If a rate, ``rho`` or ``treatment_loss`` is out of range; if
            ``n_per_arm``, ``n_looks`` or ``cluster_size`` is not a positive
            integer; if ``2 * n_per_arm`` is not divisible by
            ``cluster_size * n_looks``; if ``rho > 0`` and the treatment rate is
            1; or if the loss probability for non-converters would exceed 1.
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
    m = _check_positive_int("cluster_size", cluster_size)
    if (2 * n) % (m * k) != 0:
        raise ValueError(
            f"2 * n_per_arm ({2 * n}) must be divisible by "
            f"cluster_size * n_looks ({m * k})"
        )
    if not 0 <= treatment_loss <= 1:
        raise ValueError(
            f"treatment_loss must be between 0 and 1, got {treatment_loss}"
        )
    # Written this way, NaN also fails the range check.
    if not 0 <= rho < 1:
        raise ValueError(f"rho must be at least 0 and below 1, got {rho}")

    target_rate = baseline_rate * (1 + relative_lift)
    if target_rate > 1:
        raise ValueError(
            "target rate baseline_rate * (1 + relative_lift) must be at most 1, "
            f"got {target_rate}"
        )
    if rho > 0 and target_rate >= 1:
        raise ValueError(
            f"target rate must be strictly below 1 when rho > 0, got {target_rate}"
        )

    p_loss_nonconv = 0.0
    if treatment_loss > 0:
        if target_rate >= 1:
            raise ValueError(
                "treatment_loss cannot be positive when target rate is 1 "
                "(no non-converters to lose)"
            )
        p_loss_nonconv = treatment_loss / (1.0 - target_rate)
        if p_loss_nonconv > 1:
            raise ValueError(
                "treatment_loss / (1 - target_rate) must be at most 1, "
                f"got {p_loss_nonconv}"
            )

    rng = np.random.default_rng(seed)
    clusters_per_look = (2 * n) // (m * k)
    conc = (1.0 - rho) / rho if rho > 0 else 0.0

    s_ctrl = n_ctrl = s_trt = n_trt = 0
    stopping_look = k
    nonfinite_looks = 0
    stopped_exp: SimulatedExperiment | None = None

    for look in range(1, k + 1):
        k_trt = int(rng.binomial(clusters_per_look, 0.5))
        k_ctrl = clusters_per_look - k_trt
        b_n_trt = k_trt * m
        b_n_ctrl = k_ctrl * m

        if rho == 0:
            b_s_ctrl = int(rng.binomial(b_n_ctrl, baseline_rate))
            b_s_trt = int(rng.binomial(b_n_trt, target_rate))
        else:
            q_ctrl = rng.beta(
                baseline_rate * conc,
                (1.0 - baseline_rate) * conc,
                size=k_ctrl,
            )
            b_s_ctrl = int(rng.binomial(m, q_ctrl).sum())

            q_trt = rng.beta(
                target_rate * conc,
                (1.0 - target_rate) * conc,
                size=k_trt,
            )
            b_s_trt = int(rng.binomial(m, q_trt).sum())

        if treatment_loss > 0:
            non_converters = b_n_trt - b_s_trt
            lost = int(rng.binomial(non_converters, p_loss_nonconv))
            b_n_trt -= lost

        # Keep drawing after a stop, but leave the totals alone.
        if stopped_exp is not None:
            continue

        n_ctrl += b_n_ctrl
        n_trt += b_n_trt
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
