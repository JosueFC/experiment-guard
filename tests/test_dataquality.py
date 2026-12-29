"""Tests for duplicate assignment, orphan event, and duplicate event checks."""

import numpy as np
import pytest

from experimentguard.dataquality import (
    duplicate_assignment_check,
    duplicate_event_check,
    orphan_event_check,
)

# --- duplicate_assignment_check ----------------------------------------------


def test_duplicate_every_user_once_not_flagged():
    result = duplicate_assignment_check(["u1", "u2", "u3"], ["A", "B", "A"])

    assert result.flagged is False
    assert result.n_users == 3
    assert result.n_users_in_several_arms == 0
    assert result.share == 0.0
    assert result.n_repeated_rows == 0
    assert result.examples == ()


def test_duplicate_flags_cross_arm_and_counts_repeated_row():
    # u1 is in both A and B; u2 appears twice in A (1 extra repeated row).
    user_ids = ["u1", "u1", "u2", "u2", "u3"]
    arms = ["A", "B", "A", "A", "B"]

    result = duplicate_assignment_check(user_ids, arms)

    assert result.flagged is True
    assert result.n_users == 3
    assert result.n_users_in_several_arms == 1
    assert result.share == pytest.approx(1 / 3)
    assert result.n_repeated_rows == 1
    assert result.examples == ("u1",)


def test_duplicate_same_arm_three_times_counts_two_extra_rows():
    result = duplicate_assignment_check(["u1", "u1", "u1", "u2"], ["A", "A", "A", "B"])

    assert result.flagged is False
    assert result.n_users == 2
    assert result.n_users_in_several_arms == 0
    assert result.share == 0.0
    assert result.n_repeated_rows == 2
    assert result.examples == ()


def test_duplicate_max_share_boundary():
    # 1 bad user in 1,000 -> share = 0.001 (equal to limit -> not flagged)
    users_1 = ["u0", "u0"] + [f"u{i}" for i in range(1, 1_000)]
    arms_1 = ["A", "B"] + ["A"] * 999
    res_1 = duplicate_assignment_check(users_1, arms_1, max_share=0.001)
    assert res_1.share == pytest.approx(0.001)
    assert res_1.flagged is False

    # 2 bad users in 1,000 -> share = 0.002 (above limit -> flagged)
    users_2 = ["u0", "u0", "u1", "u1"] + [f"u{i}" for i in range(2, 1_000)]
    arms_2 = ["A", "B", "A", "B"] + ["A"] * 998
    res_2 = duplicate_assignment_check(users_2, arms_2, max_share=0.001)
    assert res_2.share == pytest.approx(0.002)
    assert res_2.flagged is True


def test_duplicate_caps_examples_at_five_in_order_of_appearance():
    # Counting down, so that order of appearance differs from sorted order.
    user_ids = [f"u{i}" for i in range(8, 0, -1) for _ in range(2)]
    arms = ["A", "B"] * 8

    result = duplicate_assignment_check(user_ids, arms)

    assert result.n_users_in_several_arms == 8
    assert result.examples == ("u8", "u7", "u6", "u5", "u4")


def test_duplicate_np_int64_and_python_int_work_together():
    user_ids = [np.int64(1), 1, np.int64(2), 3]
    arms = [np.int64(0), 1, 0, 1]

    result = duplicate_assignment_check(user_ids, arms)

    assert result.flagged is True
    assert result.n_users == 3
    assert result.n_users_in_several_arms == 1
    assert result.examples == (1,)


def test_duplicate_empty_assignments_raise_value_error():
    with pytest.raises(ValueError, match="empty"):
        duplicate_assignment_check([], [])


def test_duplicate_mismatched_lengths_raise_value_error():
    with pytest.raises(ValueError, match="same length"):
        duplicate_assignment_check(["u1", "u2"], ["A"])


@pytest.mark.parametrize("bad_max_share", [-0.1, 1.0, 1.5, float("nan"), False])
def test_duplicate_invalid_max_share_raises_value_error(bad_max_share):
    with pytest.raises(ValueError, match="max_share"):
        duplicate_assignment_check(["u1", "u2"], ["A", "B"], max_share=bad_max_share)


@pytest.mark.parametrize("bad_id", [None, float("nan"), True, False, 1.5])
def test_duplicate_invalid_user_id_raises_value_error(bad_id):
    # Alone and among numbers, so that the id itself is the only problem.
    for user_ids in ([bad_id, bad_id], [1, bad_id]):
        with pytest.raises(ValueError):
            duplicate_assignment_check(user_ids, ["A", "B"])


def test_duplicate_mixed_user_ids_or_arms_raise_value_error():
    with pytest.raises(ValueError):
        duplicate_assignment_check(["1", 2], ["A", "B"])
    with pytest.raises(ValueError):
        duplicate_assignment_check(["u1", "u2"], [1, "1"])


# --- orphan_event_check ------------------------------------------------------


def test_orphan_every_event_has_assignment_not_flagged():
    result = orphan_event_check(["u1", "u2", "u3"], ["u1", "u2", "u1"])

    assert result.flagged is False
    assert result.n_events == 3
    assert result.n_orphan_events == 0
    assert result.n_orphan_users == 0
    assert result.share == 0.0
    assert result.examples == ()


def test_orphan_user_with_three_events_and_no_assignment_flagged():
    result = orphan_event_check([1, 2, 3], [1, 9, 9, 9])

    assert result.flagged is True
    assert result.n_events == 4
    assert result.n_orphan_events == 3
    assert result.n_orphan_users == 1
    assert result.share == pytest.approx(3 / 4)
    assert result.examples == (9,)


def test_orphan_assigned_users_with_no_events_not_flagged():
    result = orphan_event_check(["u1", "u2", "u3", "u4"], [])

    assert result.flagged is False
    assert result.n_events == 0
    assert result.n_orphan_events == 0
    assert result.n_orphan_users == 0
    assert result.share == 0.0
    assert result.examples == ()


def test_orphan_max_share_boundary():
    # 1 orphan event in 4 is exactly 25%: equal to the limit, so not flagged.
    assert orphan_event_check([1], [1, 1, 1, 9], max_share=0.25).flagged is False
    assert orphan_event_check([1], [1, 1, 9, 9], max_share=0.25).flagged is True


def test_orphan_np_int64_and_python_int_work_together():
    result = orphan_event_check(
        [np.int64(1), np.int64(2), np.int64(3)],
        [1, 2, np.int64(9)],
    )

    assert result.flagged is True
    assert result.n_orphan_events == 1
    assert result.n_orphan_users == 1
    assert result.examples == (9,)


def test_orphan_caps_examples_at_five_in_order_of_appearance():
    assigned = ["a1", "a2"]
    events = [f"o{i}" for i in range(8, 0, -1)]

    result = orphan_event_check(assigned, events)

    assert result.n_orphan_users == 8
    assert result.examples == ("o8", "o7", "o6", "o5", "o4")


def test_orphan_no_assignments_raises_value_error():
    with pytest.raises(ValueError, match="empty"):
        orphan_event_check([], ["u1"])


def test_orphan_text_vs_number_ids_raise_value_error():
    with pytest.raises(ValueError, match="same type"):
        orphan_event_check(["1", "2"], [1, 2])


@pytest.mark.parametrize("bad_max_share", [-0.1, 1.0, 1.5, float("nan"), False])
def test_orphan_invalid_max_share_raises_value_error(bad_max_share):
    with pytest.raises(ValueError, match="max_share"):
        orphan_event_check(["u1"], ["u1"], max_share=bad_max_share)


@pytest.mark.parametrize("bad_id", [None, float("nan"), True, False, 1.5])
def test_orphan_invalid_id_raises_value_error(bad_id):
    with pytest.raises(ValueError):
        orphan_event_check([1, bad_id], [1])
    with pytest.raises(ValueError):
        orphan_event_check([1, 2], [1, bad_id])


# --- duplicate_event_check ---------------------------------------------------


def test_duplicate_event_two_distinct_ids_not_flagged():
    result = duplicate_event_check(["order_101", "order_102"])

    assert result.flagged is False
    assert result.n_events == 2
    assert result.n_duplicate_events == 0
    assert result.n_duplicated_ids == 0
    assert result.share == 0.0
    assert result.examples == ()


def test_duplicate_event_one_id_three_times_another_once():
    result = duplicate_event_check(["e1", "e1", "e1", "e2"])

    assert result.flagged is True
    assert result.n_events == 4
    assert result.n_duplicate_events == 2
    assert result.n_duplicated_ids == 1
    assert result.share == pytest.approx(0.5)
    assert result.examples == ("e1",)


def test_duplicate_event_examples_follow_first_appearance_order():
    result = duplicate_event_check(["a", "b", "b", "a"])

    assert result.n_duplicated_ids == 2
    assert result.examples == ("a", "b")


def test_duplicate_event_max_share_boundary():
    # 1 duplicate in 4 events = 0.25 (equal to limit -> not flagged)
    res_equal = duplicate_event_check(["a", "a", "b", "c"], max_share=0.25)
    assert res_equal.share == pytest.approx(0.25)
    assert res_equal.flagged is False

    # 2 duplicates in 4 events = 0.50 (above limit -> flagged)
    res_above = duplicate_event_check(["a", "a", "b", "b"], max_share=0.25)
    assert res_above.share == pytest.approx(0.5)
    assert res_above.flagged is True


def test_duplicate_event_caps_examples_at_five_in_order_of_first_appearance():
    event_ids = [f"e{i}" for i in range(8, 0, -1) for _ in range(2)]

    result = duplicate_event_check(event_ids)

    assert result.n_duplicated_ids == 8
    assert result.examples == ("e8", "e7", "e6", "e5", "e4")


def test_duplicate_event_empty_is_not_flagged():
    result = duplicate_event_check([])

    assert result.flagged is False
    assert result.n_events == 0
    assert result.n_duplicate_events == 0
    assert result.n_duplicated_ids == 0
    assert result.share == 0.0
    assert result.examples == ()


@pytest.mark.parametrize("blank", ["", "  "])
def test_duplicate_event_blank_id_raises_value_error(blank):
    with pytest.raises(ValueError, match="blank"):
        duplicate_event_check(["e1", blank])


def test_duplicate_event_mixed_types_and_single_text_raise_value_error():
    with pytest.raises(ValueError, match="mix"):
        duplicate_event_check(["e1", 2])
    with pytest.raises(ValueError, match="list of ids"):
        duplicate_event_check("e1e1")


@pytest.mark.parametrize("bad_max_share", [-0.1, 1.0, False])
def test_duplicate_event_invalid_max_share_raises_value_error(bad_max_share):
    with pytest.raises(ValueError, match="max_share"):
        duplicate_event_check(["e1", "e1"], max_share=bad_max_share)


# --- input shared by all checks ----------------------------------------------


@pytest.mark.parametrize("blank", ["", "  "])
def test_blank_ids_raise_value_error(blank):
    # A missing id in a CSV file is read as an empty text.
    with pytest.raises(ValueError, match="blank"):
        duplicate_assignment_check([blank, blank, "u1"], ["A", "B", "A"])
    with pytest.raises(ValueError, match="blank"):
        orphan_event_check(["u1"], ["u1", blank])


def test_one_text_value_is_not_read_letter_by_letter():
    with pytest.raises(ValueError, match="list of ids"):
        duplicate_assignment_check("abca", ["A", "B", "A", "B"])


def test_generators_work():
    duplicates = duplicate_assignment_check(
        (user for user in ["u1", "u1"]), (arm for arm in ["A", "B"])
    )
    orphans = orphan_event_check((u for u in ["u1"]), (u for u in ["u1", "u9"]))
    dup_events = duplicate_event_check(e for e in ["e1", "e1"])

    assert duplicates.examples == ("u1",)
    assert orphans.examples == ("u9",)
    assert dup_events.examples == ("e1",)


def test_examples_are_plain_python_values():
    result = orphan_event_check(np.array([1, 2]), np.array([1, 9]))

    assert type(result.examples[0]) is int
