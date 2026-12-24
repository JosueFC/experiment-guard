"""Sample ratio mismatch (SRM) check."""

import math
import numbers
from collections.abc import Sequence
from dataclasses import dataclass

from scipy.stats import chi2

from experimentguard._validation import _check_count


@dataclass(frozen=True, slots=True)
class SRMResult:
    """Result of a k-arm chi-square sample ratio mismatch (SRM) test."""

    statistic: float
    df: int
    p_value: float
    alpha: float
    flagged: bool


def srm_check(
    counts: Sequence[int],
    expected: Sequence[float] | None = None,
    *,
    alpha: float = 0.001,
) -> SRMResult:
    """Test whether observed arm counts match intended allocation proportions.

    Computes Pearson's chi-square goodness-of-fit statistic over allocation
    counts only (never outcome conversions):
    ``sum((O_i - E_i) ** 2 / E_i)`` with ``E_i = N * pi_i`` and ``df = k - 1``.

    Args:
        counts: Observed user or assignment counts per arm. Must contain at
            least two non-negative integers with a positive total.
        expected: Intended allocation proportions summing to 1, one strictly
            positive finite value per arm. ``None`` (default) assumes equal
            shares across all arms.
        alpha: Significance threshold for flagging an SRM. Must lie strictly
            between 0 and 1. Defaults to 0.001.

    Returns:
        A frozen :class:`SRMResult` with plain Python scalar types.

    Raises:
        ValueError: If ``counts`` has fewer than two arms, contains negative or
            non-integer values, or sums to zero; if ``expected`` has the wrong
            length, contains non-positive or non-finite shares, or does not sum
            to 1; or if ``alpha`` is not strictly between 0 and 1.
    """
    # 1. validate counts
    obs: list[int] = []
    for i, value in enumerate(counts):
        count = _check_count(f"counts[{i}]", value)
        if count < 0:
            raise ValueError(f"counts[{i}] must be non-negative, got {count}")
        obs.append(count)

    k = len(obs)
    if k < 2:
        raise ValueError(f"counts must contain at least 2 arms, got {k}")

    total = sum(obs)
    if total == 0:
        raise ValueError("total count must be positive, got 0")

    # 2. build and validate shares
    if expected is None:
        shares = [1.0 / k] * k
    else:
        raw_expected = list(expected)
        if len(raw_expected) != k:
            raise ValueError(
                f"expected length ({len(raw_expected)}) must match counts length ({k})"
            )
        shares = []
        for share in raw_expected:
            if isinstance(share, bool) or not isinstance(share, numbers.Real):
                raise ValueError(
                    f"expected shares must be finite and positive, got {share!r}"
                )
            share_f = float(share)
            if not (math.isfinite(share_f) and share_f > 0):
                raise ValueError(
                    f"expected shares must be finite and positive, got {share!r}"
                )
            shares.append(share_f)
        share_sum = math.fsum(shares)
        if not math.isclose(share_sum, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError(f"expected shares must sum to 1, got {share_sum}")

    # 3. validate alpha
    if isinstance(alpha, bool) or not isinstance(alpha, numbers.Real):
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")
    alpha_f = float(alpha)
    if not 0 < alpha_f < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha!r}")

    # 4. expected counts, statistic, df, p-value
    expected_counts = [total * share for share in shares]
    statistic = sum((o - e) ** 2 / e for o, e in zip(obs, expected_counts, strict=True))
    df = k - 1
    # sf stays accurate far in the tail where 1 - cdf rounds to 0.0.
    p_value = float(chi2.sf(statistic, df=df))

    # 5. return plain Python types
    return SRMResult(
        statistic=float(statistic),
        df=int(df),
        p_value=p_value,
        alpha=alpha_f,
        flagged=bool(p_value < alpha_f),
    )
