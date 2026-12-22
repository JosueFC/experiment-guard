from typing import Any

import pytest

from experimentguard.results import ComparisonResult


def make_result(
    method: Any, df: float | None, pooled: bool = False
) -> ComparisonResult:
    return ComparisonResult(
        method=method,
        df=df,
        difference=0.02,
        statistic=1.5,
        p_value=0.13,
        ci_lower=-0.01,
        ci_upper=0.05,
        alpha=0.05,
        se=0.015,
        pooled=pooled,
    )


@pytest.mark.parametrize(
    ("method", "df"),
    [("z", None), ("welch", 12.0)],
    ids=["z-without-df", "welch-with-df"],
)
def test_valid_method_df_combinations(method, df):
    result = make_result(method, df)

    assert result.method == method
    assert result.df == df


@pytest.mark.parametrize(
    ("method", "df", "message"),
    [
        ("z", 12.0, "df must be None"),
        ("welch", None, "df is required"),
    ],
    ids=["z-with-df", "welch-without-df"],
)
def test_invalid_method_df_combinations(method, df, message):
    with pytest.raises(ValueError, match=message):
        make_result(method, df)


def test_unknown_method_raises():
    with pytest.raises(ValueError, match="method"):
        make_result("t", None)


def test_welch_with_pooled_true_raises():
    with pytest.raises(ValueError, match="pooled"):
        make_result("welch", 12.0, pooled=True)
