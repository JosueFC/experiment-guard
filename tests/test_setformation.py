"""Tests for Upworthy set formation; synthetic records only."""

import random
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from experimentguard.setformation import ExperimentRecord, form_sets

BEFORE = datetime(2013, 3, 1)
INSIDE = datetime(2013, 8, 1)
AFTER = datetime(2014, 3, 1)


def make_records(n, start, *, prefix, flagged=False, counts=(500, 500)):
    """Return n records created one minute apart, with ids prefix000, ..."""
    return [
        ExperimentRecord(
            test_id=f"{prefix}{i:03d}",
            first_created_at=start + timedelta(minutes=i),
            in_flagged_window=flagged,
            arm_counts=counts,
        )
        for i in range(n)
    ]


def ids(records):
    return [r.test_id for r in records]


def test_ties_are_broken_by_id_as_text():
    # As text, "10" sorts before "9" because "1" < "9".
    records = [
        ExperimentRecord("9", BEFORE, False, (500, 500)),
        ExperimentRecord("10", BEFORE, False, (500, 500)),
    ]

    result = form_sets(records)

    # Two records can't fill a set of 20, so both are dropped, in order.
    assert ids(result.before.dropped) == ["10", "9"]


def test_timestamp_takes_priority_over_id():
    # Ids run backwards in time, so sorting by id would reverse the order.
    records = [
        ExperimentRecord(
            f"t{20 - i:03d}", BEFORE + timedelta(minutes=i), False, (500, 500)
        )
        for i in range(21)
    ]

    result = form_sets(records)

    assert ids(result.before.sets[0]) == [f"t{i:03d}" for i in range(20, 0, -1)]
    assert ids(result.before.dropped) == ["t000"]


def test_shuffled_segments_form_sets_in_order():
    before = make_records(45, BEFORE, prefix="b", flagged=False)
    inside = make_records(20, INSIDE, prefix="i", flagged=True)
    after = make_records(19, AFTER, prefix="a", flagged=False)
    shuffled = before + inside + after
    random.Random(42).shuffle(shuffled)

    result = form_sets(shuffled)

    assert len(result.before.sets) == 2
    assert len(result.inside.sets) == 1
    assert len(result.after.sets) == 0
    assert len(result.before.dropped) == 5
    assert len(result.inside.dropped) == 0
    assert len(result.after.dropped) == 19
    assert result.before.n_excluded == 0
    assert result.inside.n_excluded == 0
    assert result.after.n_excluded == 0
    assert result.n_missing_timestamp == 0

    assert ids(result.before.sets[0]) == [f"b{i:03d}" for i in range(20)]
    assert ids(result.before.sets[1]) == [f"b{i:03d}" for i in range(20, 40)]
    assert ids(result.before.dropped) == [f"b{i:03d}" for i in range(40, 45)]
    assert ids(result.inside.sets[0]) == [f"i{i:03d}" for i in range(20)]
    assert ids(result.after.dropped) == [f"a{i:03d}" for i in range(19)]


def test_unflagged_boundaries_go_to_before_and_after():
    last_before = ExperimentRecord(
        "b-end", datetime(2013, 6, 24, 23, 59, 59), False, (500, 500)
    )
    first_after = ExperimentRecord(
        "a-start", datetime(2014, 1, 11, 0, 0, 0), False, (500, 500)
    )

    result = form_sets([first_after, last_before])

    assert ids(result.before.dropped) == ["b-end"]
    assert result.inside.sets == ()
    assert result.inside.dropped == ()
    assert ids(result.after.dropped) == ["a-start"]
    assert result.n_missing_timestamp == 0


@pytest.mark.parametrize(
    "created_at",
    [
        pytest.param(datetime(2013, 6, 25, 0, 0, 0), id="window-start"),
        pytest.param(datetime(2014, 1, 10, 23, 59, 59), id="window-end"),
    ],
)
def test_flagged_window_edges_are_inside(created_at):
    result = form_sets([ExperimentRecord("edge", created_at, True, (500, 500))])

    assert ids(result.inside.dropped) == ["edge"]


def test_flagged_earliest_arm_before_window_goes_to_inside():
    record = ExperimentRecord(
        "straddle", datetime(2013, 6, 24, 23, 0, 0), True, (500, 500)
    )

    result = form_sets([record])

    assert result.before.sets == ()
    assert result.before.dropped == ()
    assert ids(result.inside.dropped) == ["straddle"]
    assert result.after.sets == ()
    assert result.after.dropped == ()
    assert result.n_missing_timestamp == 0


def test_exclusion_happens_before_cutting_sets():
    records = make_records(21, BEFORE, prefix="b", flagged=False)
    records[2] = replace(records[2], arm_counts=(4, 5))

    result = form_sets(records)

    assert len(result.before.sets) == 1
    assert ids(result.before.sets[0]) == [f"b{i:03d}" for i in range(21) if i != 2]
    assert result.before.sets[0][-1].test_id == "b020"
    assert result.before.dropped == ()
    assert result.before.n_excluded == 1
    assert result.n_missing_timestamp == 0


def test_exclusions_are_counted_in_their_own_segment():
    records = [
        # Expected count 4.5 per arm: excluded.
        ExperimentRecord("i-small", INSIDE, True, (4, 5)),
        # Expected count 10 per arm: kept, although one observed count is 2.
        ExperimentRecord("i-lopsided", INSIDE, True, (2, 18)),
        ExperimentRecord("a-small-1", AFTER, False, (4, 5)),
        ExperimentRecord("a-small-2", AFTER, False, (4, 5)),
    ]

    result = form_sets(records)

    assert result.before.n_excluded == 0
    assert result.inside.n_excluded == 1
    assert ids(result.inside.dropped) == ["i-lopsided"]
    assert result.after.n_excluded == 2
    assert result.after.dropped == ()


def test_missing_timestamp_is_counted_and_placed_in_no_segment():
    record = ExperimentRecord("no-ts", None, False, (500, 500))

    result = form_sets([record])

    assert result.n_missing_timestamp == 1
    for segment in (result.before, result.inside, result.after):
        assert segment.sets == ()
        assert segment.dropped == ()
        assert segment.n_excluded == 0


def test_each_missing_timestamp_is_counted_once():
    records = [
        ExperimentRecord("no-ts-1", None, False, (500, 500)),
        # Also too small, but it has no segment to be excluded from.
        ExperimentRecord("no-ts-2", None, False, (4, 5)),
        ExperimentRecord("dated", BEFORE, False, (500, 500)),
    ]

    result = form_sets(records)

    assert result.n_missing_timestamp == 2
    assert result.before.n_excluded == 0
    assert ids(result.before.dropped) == ["dated"]


def test_duplicate_test_id_raises_value_error():
    records = [
        ExperimentRecord("dup", BEFORE, False, (500, 500)),
        ExperimentRecord("dup", AFTER, False, (500, 500)),
    ]

    with pytest.raises(ValueError, match="duplicate test_id 'dup'"):
        form_sets(records)


@pytest.mark.parametrize(
    ("created_at", "flagged"),
    [
        pytest.param(
            datetime(2013, 6, 25, 0, 0, 0),
            False,
            id="unflagged-at-window-start",
        ),
        pytest.param(
            datetime(2014, 1, 10, 23, 59, 59),
            False,
            id="unflagged-at-window-end",
        ),
        pytest.param(
            datetime(2014, 1, 11, 0, 0, 0),
            True,
            id="flagged-after-window-end",
        ),
        pytest.param(
            AFTER,
            True,
            id="flagged-well-after-window",
        ),
    ],
)
def test_contradictory_flag_and_date_raises_value_error(created_at, flagged):
    record = ExperimentRecord("bad", created_at, flagged, (500, 500))

    with pytest.raises(ValueError, match="contradicts"):
        form_sets([record])
