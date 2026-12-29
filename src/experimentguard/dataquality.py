"""Data-quality checks: duplicate assignments, orphan events, and duplicate events."""

import math
import numbers
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

MAX_EXAMPLES = 5

type Id = str | int


@dataclass(frozen=True, slots=True)
class DuplicateAssignmentResult:
    """Summary of users assigned to multiple arms and repeated same-arm rows."""

    flagged: bool
    n_users: int
    n_users_in_several_arms: int
    share: float
    n_repeated_rows: int  # same user, same arm: reported, never flagged
    examples: tuple[Id, ...]  # up to 5 ids, in order of appearance


@dataclass(frozen=True, slots=True)
class OrphanEventResult:
    """Summary of events from users who were never assigned."""

    flagged: bool
    n_events: int
    n_orphan_events: int
    n_orphan_users: int
    share: float
    examples: tuple[Id, ...]


@dataclass(frozen=True, slots=True)
class DuplicateEventResult:
    """Summary of repeated event ids."""

    flagged: bool
    n_events: int
    n_duplicate_events: int  # extra rows: an id seen 3 times counts as 2
    n_duplicated_ids: int  # different ids that repeat
    share: float  # n_duplicate_events / n_events
    examples: tuple[Id, ...]  # up to 5 ids, in order of first appearance


def _validate_max_share(max_share: float) -> float:
    if (
        isinstance(max_share, bool)
        or not isinstance(max_share, numbers.Real)
        or not math.isfinite(max_share)
        or not (0.0 <= float(max_share) < 1.0)
    ):
        raise ValueError(f"max_share must be at least 0 and below 1, got {max_share!r}")
    return float(max_share)


def _clean_ids(values: Iterable[Id], *, name: str) -> tuple[list[Id], str | None]:
    """Return the ids as plain str or int, with their kind: "text" or "number".

    Ids must be all text or all whole numbers. Decimals are rejected because pandas
    turns whole-number ids into decimals when one is missing, which can make two
    long ids equal. The kind is None if there are no ids.
    """
    if isinstance(values, str):
        raise ValueError(f"{name} must be a list of ids, not one text value")

    ids: list[Id] = []
    kind: str | None = None
    for value in values:
        if isinstance(value, str):
            if not value.strip():
                raise ValueError(f"{name} must not contain blank ids")
            current = "text"
            ids.append(str(value))
        elif isinstance(value, numbers.Integral) and not isinstance(value, bool):
            current = "number"
            ids.append(int(value))
        else:
            raise ValueError(
                f"{name} must contain only text or whole numbers, got {value!r}"
            )
        if kind is None:
            kind = current
        elif current != kind:
            raise ValueError(f"{name} must not mix text and whole numbers")
    return ids, kind


def duplicate_assignment_check(
    user_ids: Iterable[Id],
    arms: Iterable[Id],
    *,
    max_share: float = 0.0,
) -> DuplicateAssignmentResult:
    """Find users assigned to more than one arm.

    Args:
        user_ids: One id per assignment row, all text or all whole numbers.
        arms: The arm of each row, in the same order.
        max_share: Largest acceptable share of users in several arms. The check
            flags a share above it, so the default flags a single user.

    Repeated rows for the same user and arm are counted but never flagged.
    """
    limit = _validate_max_share(max_share)
    users, _ = _clean_ids(user_ids, name="user_ids")
    arm_labels, _ = _clean_ids(arms, name="arms")
    if len(users) != len(arm_labels):
        raise ValueError(
            "user_ids and arms must have the same length, "
            f"got {len(users)} and {len(arm_labels)}"
        )
    if not users:
        raise ValueError("user_ids and arms must not be empty")

    arms_by_user: dict[Id, set[Id]] = {}
    n_repeated_rows = 0
    for user_id, arm in zip(users, arm_labels, strict=True):
        seen = arms_by_user.setdefault(user_id, set())
        if arm in seen:
            n_repeated_rows += 1
        else:
            seen.add(arm)

    cross_arm_users = [
        user_id for user_id, seen in arms_by_user.items() if len(seen) >= 2
    ]
    n_users = len(arms_by_user)
    n_several = len(cross_arm_users)
    share = n_several / n_users
    return DuplicateAssignmentResult(
        flagged=share > limit,
        n_users=n_users,
        n_users_in_several_arms=n_several,
        share=share,
        n_repeated_rows=n_repeated_rows,
        examples=tuple(cross_arm_users[:MAX_EXAMPLES]),
    )


def orphan_event_check(
    assigned_user_ids: Iterable[Id],
    event_user_ids: Iterable[Id],
    *,
    max_share: float = 0.0,
) -> OrphanEventResult:
    """Find events from users who were never assigned.

    Args:
        assigned_user_ids: Ids of the assigned users, all text or all whole numbers.
        event_user_ids: The user id of each event, of the same type.
        max_share: Largest acceptable share of events without an assignment. The
            check flags a share above it, so the default flags a single event.

    Assigned users without events are normal and are not reported.
    """
    limit = _validate_max_share(max_share)
    assigned_ids, assigned_kind = _clean_ids(
        assigned_user_ids, name="assigned_user_ids"
    )
    event_ids, event_kind = _clean_ids(event_user_ids, name="event_user_ids")
    if not assigned_ids:
        raise ValueError("assigned_user_ids must not be empty")
    if event_kind is not None and assigned_kind != event_kind:
        raise ValueError(
            "assigned_user_ids and event_user_ids must use the same type, "
            f"got {assigned_kind} and {event_kind}"
        )

    assigned = set(assigned_ids)
    orphan_events = 0
    orphan_users: dict[Id, None] = {}
    for user_id in event_ids:
        if user_id not in assigned:
            orphan_events += 1
            orphan_users.setdefault(user_id, None)

    n_events = len(event_ids)
    share = orphan_events / n_events if n_events else 0.0
    return OrphanEventResult(
        flagged=share > limit,
        n_events=n_events,
        n_orphan_events=orphan_events,
        n_orphan_users=len(orphan_users),
        share=share,
        examples=tuple(list(orphan_users)[:MAX_EXAMPLES]),
    )


def duplicate_event_check(
    event_ids: Iterable[Id],
    *,
    max_share: float = 0.0,
) -> DuplicateEventResult:
    """Find repeated event ids (for example, double-logged conversions).

    Pass one kind of event at a time: if a page view and a purchase share an id,
    they will be reported as a duplicate.

    Args:
        event_ids: One id per event, all text or all whole numbers.
        max_share: Largest acceptable share of duplicate event rows. The check
            flags a share above it, so the default flags a single duplicate.
    """
    limit = _validate_max_share(max_share)
    ids, _ = _clean_ids(event_ids, name="event_ids")
    counts = Counter(ids)
    repeated = [event_id for event_id, count in counts.items() if count > 1]
    n_events = len(ids)
    n_duplicate_events = n_events - len(counts)
    share = n_duplicate_events / n_events if n_events else 0.0
    return DuplicateEventResult(
        flagged=share > limit,
        n_events=n_events,
        n_duplicate_events=n_duplicate_events,
        n_duplicated_ids=len(repeated),
        share=share,
        examples=tuple(repeated[:MAX_EXAMPLES]),
    )
