"""Tests for the sentences a person reads when their plan stops."""

from backend.plan.plan_failure_reason import (
    SCHEDULE_STEP_FAILURE_REASON,
    SCOUTING_STEP_FAILURE_REASON,
    failure_reason_for_follow_up_limit,
    failure_reason_for_step,
)


def test_each_step_has_its_own_plain_sentence() -> None:
    """A failed step stores a sentence, never an exception name or model instruction."""
    assert failure_reason_for_step(failed_step="schedule") == SCHEDULE_STEP_FAILURE_REASON
    assert failure_reason_for_step(failed_step="scouting") == SCOUTING_STEP_FAILURE_REASON


def test_follow_up_limit_lists_every_missing_group_as_a_person_writes_it() -> None:
    """Three missing groups read "a, b and c", so the sentence stays natural."""
    failure_reason = failure_reason_for_follow_up_limit(
        follow_up_limit=15, missing_schedule_groups=["subject", "day", "time"]
    )

    assert "the shoot's subject, day and time," in failure_reason
    assert failure_reason.startswith("The assistant asked 15 times")
