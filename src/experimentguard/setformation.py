"""Form Upworthy sets of 20 tests (docs/ademp.md, Amendments 2 and 3)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from experimentguard.setlevel import eligible_tests

SET_SIZE = 20

# Authors' flagged window, both dates inclusive (Amendment 3, change 2).
WINDOW_START = date(2013, 6, 25)
WINDOW_END = date(2014, 1, 10)


@dataclass(frozen=True, slots=True)
class ExperimentRecord:
    """One Upworthy test, as read from the dbt marts."""

    test_id: str
    first_created_at: datetime | None
    in_flagged_window: bool
    arm_counts: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class SegmentSets:
    """Complete sets of one segment, and the tests left out of them."""

    sets: tuple[tuple[ExperimentRecord, ...], ...]
    dropped: tuple[ExperimentRecord, ...]
    n_excluded: int


@dataclass(frozen=True, slots=True)
class SetFormation:
    """Sets for the three segments, and tests with no timestamp."""

    before: SegmentSets
    inside: SegmentSets
    after: SegmentSets
    n_missing_timestamp: int


def _segment_of(record: ExperimentRecord, created_on: date) -> str:
    """Return the record's segment, or raise if its flag and date contradict.

    The flag means that at least one arm was created in the window, and
    created_on is the earliest arm's date. A flagged test may therefore start
    before the window, but not after it.
    """
    if record.in_flagged_window:
        if created_on <= WINDOW_END:
            return "inside"
    elif created_on < WINDOW_START:
        return "before"
    elif created_on > WINDOW_END:
        return "after"
    raise ValueError(
        f"test {record.test_id!r}: in_flagged_window={record.in_flagged_window} "
        f"contradicts first_created_at={record.first_created_at}"
    )


def _cut_segment(records: list[ExperimentRecord]) -> SegmentSets:
    """Exclude ineligible tests, then cut the rest into consecutive sets."""
    # One test per call, because eligible_tests returns counts without ids.
    kept = [r for r in records if eligible_tests([r.arm_counts])[1] == 0]
    n_in_sets = len(kept) // SET_SIZE * SET_SIZE
    return SegmentSets(
        sets=tuple(
            tuple(kept[i : i + SET_SIZE]) for i in range(0, n_in_sets, SET_SIZE)
        ),
        dropped=tuple(kept[n_in_sets:]),
        n_excluded=len(records) - len(kept),
    )


def form_sets(records: Iterable[ExperimentRecord]) -> SetFormation:
    """Order, segment, exclude, then cut into sets of 20.

    A test with no timestamp belongs to no segment and is only counted.

    Raises:
        ValueError: If a test_id repeats, or if a test's flag contradicts its
            creation date. Both mean the input is wrong, not the experiment.
    """
    items = list(records)
    seen: set[str] = set()
    for record in items:
        if record.test_id in seen:
            raise ValueError(f"duplicate test_id {record.test_id!r}")
        seen.add(record.test_id)

    # Pair each record with its timestamp so missing ones never reach the sort.
    dated = [(r.first_created_at, r) for r in items if r.first_created_at is not None]
    dated.sort(key=lambda pair: (pair[0], pair[1].test_id))

    segments: dict[str, list[ExperimentRecord]] = {
        "before": [],
        "inside": [],
        "after": [],
    }
    for created_at, record in dated:
        segments[_segment_of(record, created_at.date())].append(record)

    return SetFormation(
        before=_cut_segment(segments["before"]),
        inside=_cut_segment(segments["inside"]),
        after=_cut_segment(segments["after"]),
        n_missing_timestamp=len(items) - len(dated),
    )
