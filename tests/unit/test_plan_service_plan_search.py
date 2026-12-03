"""Checks how `PlanService` runs the plan search stored functions behind the `find_plans` tool."""

from datetime import date
from uuid import UUID

import pytest

from backend.plan.plan_service import PlanService
from backend.schemas.plan_search_models import FindPlansFilterInput, PlanGroupCount
from tests.unit.plan_service_support import (
    PERSON_ID,
    PLAN_ID,
    RESOLVED_TOMORROW,
    RecordingClaude,
    RecordingDb,
    RecordingShootSchedule,
    build_plan_search_row,
    build_plan_service,
    plan_at_schedule_collected,
)


def _build_service_and_db() -> tuple[PlanService, RecordingDb]:
    """Build a plan service over a database fake, and return both."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )
    return plan_service, recording_db


def test_find_plans_sends_the_person_the_filters_the_order_and_the_limit() -> None:
    """The stored function gets the owner's id, so one person never reads another's plans.

    Every filter, the sort order, and the limit reach `planner.find_plans`
    under the names the function declares. The stored function filters, so
    the service must not drop one on the way.
    """
    plan_service, recording_db = _build_service_and_db()
    find_plans_filter_input = FindPlansFilterInput(
        shoot_date_from=date(year=2026, month=11, day=1),
        is_past=False,
        sort_order="latest_shoot_first",
        result_limit=10,
    )

    plan_service.find_plans(person_id=PERSON_ID, find_plans_filter_input=find_plans_filter_input)

    assert recording_db.find_plans_arguments == [
        {
            "person_id": PERSON_ID,
            "shoot_date_from": date(year=2026, month=11, day=1),
            "shoot_date_to": None,
            "has_shoot_date": None,
            "is_past": False,
            "include_archived": False,
            "plan_statuses": None,
            "shoot_schedule_statuses": None,
            "has_approved_location": None,
            "locality": None,
            "country": None,
            "subject_contains": None,
            "plan_name_contains": None,
            "created_from": None,
            "created_to": None,
            "sort_order": "latest_shoot_first",
            "result_limit": 10,
        }
    ]


def test_find_plans_reads_the_total_once_from_the_rows() -> None:
    """The total counts every match, and the rows stop at the limit.

    Postgres repeats the total on each row. The caller gets it once, beside
    the rows, and does not read it off the first row itself.
    """
    plan_service, recording_db = _build_service_and_db()
    recording_db.plan_search_rows = [
        build_plan_search_row(plan_name="Miami roofs", total_matching_count=140),
        build_plan_search_row(plan_name="Lisbon tiles", total_matching_count=140),
    ]

    search_result = plan_service.find_plans(
        person_id=PERSON_ID, find_plans_filter_input=FindPlansFilterInput(result_limit=2)
    )

    assert search_result.total_matching_count == 140
    assert [match.plan_name for match in search_result.matches] == [
        "Miami roofs",
        "Lisbon tiles",
    ]


def test_find_plans_reports_zero_when_no_plan_matches() -> None:
    """No row means no match, so the total is zero and not an error."""
    plan_service, recording_db = _build_service_and_db()
    recording_db.plan_search_rows = []

    search_result = plan_service.find_plans(
        person_id=PERSON_ID, find_plans_filter_input=FindPlansFilterInput()
    )

    assert search_result.total_matching_count == 0
    assert search_result.matches == []


def test_list_plan_counts_by_group_sends_the_filters_and_the_grouping() -> None:
    """The grouped count uses the same filters as the list, plus the field to group by."""
    plan_service, recording_db = _build_service_and_db()
    recording_db.plan_group_counts = [
        PlanGroupCount(group_value="Miami", plan_count=4),
        PlanGroupCount(group_value=None, plan_count=1),
    ]

    plan_group_counts = plan_service.list_plan_counts_by_group(
        person_id=PERSON_ID,
        find_plans_filter_input=FindPlansFilterInput(is_past=True, group_by="locality"),
    )

    assert [
        (plan_group_count.group_value, plan_group_count.plan_count)
        for plan_group_count in plan_group_counts
    ] == [("Miami", 4), (None, 1)]
    assert len(recording_db.list_plan_counts_by_group_arguments) == 1
    sent_arguments = recording_db.list_plan_counts_by_group_arguments[0]
    assert sent_arguments["person_id"] == PERSON_ID
    assert sent_arguments["is_past"] is True
    assert sent_arguments["group_by"] == "locality"
    assert "result_limit" not in sent_arguments


def test_list_plan_counts_by_group_requires_a_field_to_group_by() -> None:
    """A grouped count with no `group_by` is a caller mistake, so no query runs."""
    plan_service, recording_db = _build_service_and_db()

    with pytest.raises(ValueError, match="group_by is required"):
        plan_service.list_plan_counts_by_group(
            person_id=PERSON_ID, find_plans_filter_input=FindPlansFilterInput()
        )

    assert recording_db.list_plan_counts_by_group_arguments == []


def test_same_day_plans_search_confirmed_shoots_on_this_plans_date_and_leave_out_this_plan() -> None:
    """A second shoot on a booked day is flagged, and a plan never clashes with itself.

    The search keeps only confirmed, current, unarchived plans on the date of
    this plan's schedule. A plan matches its own date as soon as it is
    confirmed, so it is removed from the rows.
    """
    plan_service, recording_db = _build_service_and_db()
    recording_db.inserted_plans.append(plan_at_schedule_collected())
    other_plan_id = UUID(int=555)
    recording_db.plan_search_rows = [
        build_plan_search_row(plan_id=PLAN_ID, plan_name="This plan"),
        build_plan_search_row(plan_id=other_plan_id, plan_name="Booked already"),
    ]

    same_day_plans = plan_service.list_other_confirmed_plans_on_same_day(plan_id=PLAN_ID)

    assert [same_day_plan.plan_name for same_day_plan in same_day_plans] == ["Booked already"]
    search_arguments = recording_db.find_plans_arguments[0]
    assert search_arguments["shoot_date_from"] == RESOLVED_TOMORROW
    assert search_arguments["shoot_date_to"] == RESOLVED_TOMORROW
    assert search_arguments["shoot_schedule_statuses"] == ["confirmed"]
    assert search_arguments["include_archived"] is False
    assert search_arguments["is_past"] is False


def test_same_day_plans_are_empty_when_the_plan_has_no_date_yet() -> None:
    """A plan with no shoot date has no day to clash on, so the search does not run."""
    plan_service, recording_db = _build_service_and_db()
    recording_db.inserted_plans.append(
        plan_at_schedule_collected().model_copy(update={"shoot_schedule": None})
    )

    same_day_plans = plan_service.list_other_confirmed_plans_on_same_day(plan_id=PLAN_ID)

    assert same_day_plans == []
    assert recording_db.find_plans_arguments == []
