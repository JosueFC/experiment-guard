from dataclasses import dataclass
from typing import Literal

Method = Literal["z", "welch"]


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    method: Method
    statistic: float
    df: float | None
    difference: float
    p_value: float
    ci_lower: float
    ci_upper: float

    def __post_init__(self) -> None:
        if self.method == "z" and self.df is not None:
            raise ValueError("df must be None when method is 'z'")
        if self.method == "welch" and self.df is None:
            raise ValueError("df is required when method is 'welch'")
