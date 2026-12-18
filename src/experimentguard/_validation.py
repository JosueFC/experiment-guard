"""Shared input validation for proportion-based analyses."""

import numbers


def _check_count(name: str, value: object) -> int:
    # bool is a subclass of int, so it must be rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return int(value)


def validate_proportion_inputs(
    *,
    successes_control: int,
    total_control: int,
    successes_treatment: int,
    total_treatment: int,
    alpha: float,
) -> tuple[int, int, int, int]:
    """Validate conversion counts and alpha, returning plain Python ints.

    Args:
        successes_control: Number of control units that converted.
        total_control: Number of control units.
        successes_treatment: Number of treatment units that converted.
        total_treatment: Number of treatment units.
        alpha: Significance level, strictly between 0 and 1.

    Returns:
        ``(successes_control, total_control, successes_treatment,
        total_treatment)`` as built-in ``int``, so NumPy integers are accepted
        but never leak into later arithmetic.

    Raises:
        ValueError: If a count is not an integer, a total is not positive, a
            success count is negative or exceeds its total, or alpha is not
            strictly between 0 and 1.
    """
    x0 = _check_count("successes_control", successes_control)
    n0 = _check_count("total_control", total_control)
    x1 = _check_count("successes_treatment", successes_treatment)
    n1 = _check_count("total_treatment", total_treatment)

    for name, total in (("total_control", n0), ("total_treatment", n1)):
        if total <= 0:
            raise ValueError(f"{name} must be positive, got {total}")

    for arm, successes, total in (("control", x0, n0), ("treatment", x1, n1)):
        if successes < 0:
            raise ValueError(f"successes_{arm} must be non-negative, got {successes}")
        if successes > total:
            raise ValueError(
                f"successes_{arm} ({successes}) cannot exceed total_{arm} ({total})"
            )

    # Written this way, NaN also fails the check.
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be between 0 and 1, got {alpha}")

    return x0, n0, x1, n1
