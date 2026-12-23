from dataclasses import dataclass
from typing import Literal

Method = Literal["z", "welch"]


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    """Result of a two-sample comparison, treatment minus control.

    Attributes:
        method: ``"z"`` (two proportions) or ``"welch"`` (two means).
        statistic: The test statistic. It equals ``difference / se`` unless
            ``pooled`` is True.
        df: Degrees of freedom; None for the z-test.
        difference: Treatment minus control.
        p_value: Two-sided p-value.
        ci_lower: Lower limit of the confidence interval.
        ci_upper: Upper limit of the confidence interval.
        alpha: The confidence interval has level 1 - alpha.
        se: Standard error of ``difference``, the one behind the interval.
        pooled: Whether the test statistic used a pooled variance.

    Raises:
        ValueError: If ``method`` is unknown, ``df`` does not fit ``method``,
            or ``pooled`` is True for Welch's test.
    """

    method: Method
    statistic: float
    df: float | None
    difference: float
    p_value: float
    ci_lower: float
    ci_upper: float
    alpha: float
    se: float
    pooled: bool

    def __post_init__(self) -> None:
        if self.method not in ("z", "welch"):
            raise ValueError(f"method must be 'z' or 'welch', got {self.method!r}")
        if self.method == "z" and self.df is not None:
            raise ValueError("df must be None when method is 'z'")
        if self.method == "welch" and self.df is None:
            raise ValueError("df is required when method is 'welch'")
        if self.method == "welch" and self.pooled:
            raise ValueError("pooled must be False when method is 'welch'")
