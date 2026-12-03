"""Checks the models behind the `find_plans` tool: the filters, the rows, and the text Claude reads."""

from datetime import date
from uuid import UUID

import pytest
from pydantic import ValidationError

from backend.schemas.plan_search_models import (
    FindPlansFilterInput,
    PlanGroupCount,
    PlanSearchResult,
    describe_plan_group_counts,
)
from tests.unit.plan_service_support import PERSON_ID, build_plan_search_row

LISBON_PLAN_ID = UUID(int=102)


def test_filter_parameters_carry_every_filter_under_its_stored_function_name() -> None:
    """Each filter reaches `planner.find_plans` as `_<field>`, and the person comes first.

    The stored function takes every filter as a nullable argument, so a
    filter the caller left out has to arrive as `None` and not be missing,
    or Postgres would reject the call.
    """
    find_plans_filter_input = FindPlansFilterInput(
        shoot_date_from=date(year=2026, month=11, day=1),
        is_past=False,
        plan_statuses=["approved", "draft_submitted"],
        locality="Miami",
    )

    filter_parameters = find_plans_filter_input.build_filter_parameters(person_id=PERSON_ID)

    assert filter_parameters == {
        "_person_id": PERSON_ID,
        "_shoot_date_from": date(year=2026, month=11, day=1),
        "_shoot_date_to": None,
        "_has_shoot_date": None,
        "_is_past": False,
        "_include_archived": False,
        "_plan_statuses": ["approved", "draft_submitted"],
        "_shoot_schedule_statuses": None,
        "_has_approved_location": None,
        "_locality": "Miami",
        "_country": None,
        "_subject_contains": None,
        "_plan_name_contains": None,
        "_created_from": None,
        "_created_to": None,
    }


def test_a_blank_text_filter_means_no_filter() -> None:
    """Claude sometimes sends "" for a field the question did not mention.

    Matching plans whose city is "" would return nothing, so a blank filter
    is read as not set.
    """
    find_plans_filter_input = FindPlansFilterInput(locality="  ", subject_contains="")

    assert find_plans_filter_input.locality is None
    assert find_plans_filter_input.subject_contains is None


def test_an_empty_list_filter_means_no_filter() -> None:
    """An empty list of stages would match no plan, which looks like an answer of zero.

    Claude sometimes sends `[]` for a list it has nothing to put in.
    """
    find_plans_filter_input = FindPlansFilterInput(plan_statuses=[], shoot_schedule_statuses=[])

    assert find_plans_filter_input.plan_statuses is None
    assert find_plans_filter_input.shoot_schedule_statuses is None


def test_a_shoot_date_range_that_ends_before_it_starts_is_rejected() -> None:
    """The error goes back to Claude, which can swap the dates and call again."""
    with pytest.raises(ValidationError, match="shoot_date_to"):
        FindPlansFilterInput(
            shoot_date_from=date(year=2026, month=12, day=1),
            shoot_date_to=date(year=2026, month=11, day=1),
        )


def test_the_result_limit_is_capped_so_one_answer_stays_short() -> None:
    """More than 50 rows would put hundreds of lines into the prompt."""
    with pytest.raises(ValidationError, match="result_limit"):
        FindPlansFilterInput(result_limit=51)


def test_the_result_text_starts_with_the_exact_count_and_lists_each_plan() -> None:
    """Claude reads the count first, so it never has to count the lines itself."""
    search_result = PlanSearchResult(
        total_matching_count=2,
        matches=[
            build_plan_search_row(total_matching_count=2),
            build_plan_search_row(
                plan_id=LISBON_PLAN_ID,
                plan_name="Lisbon tiles",
                plan_status="shoot_schedule",
                shoot_schedule_status="gathering_schedule",
                subject=None,
                shoot_date=None,
                window_start_local=None,
                window_end_local=None,
                locality="Lisbon",
                has_approved_location=False,
                approved_location_name=None,
                total_matching_count=2,
            ),
        ],
    )

    result_text = search_result.describe()

    assert result_text.splitlines()[0] == "2 plans match. Showing all 2."
    assert (
        '- "Miami roofs": subject architecture; date 2026-11-03, 16:00 to 18:00; '
        "city Miami; stage approved; schedule confirmed; upcoming; "
        "approved location Vizcaya"
    ) in result_text
    assert (
        '- "Lisbon tiles": no subject yet; no date yet; city Lisbon; '
        "stage shoot_schedule; schedule gathering_schedule; upcoming; "
        "no approved location"
    ) in result_text


def test_the_result_text_says_when_it_shows_only_the_first_plans() -> None:
    """The total is the count of every match, not only the rows that were returned.

    Claude is told the list is cut, so it can narrow the filters or answer
    from the count, and never reads the cut list as the whole answer.
    """
    search_result = PlanSearchResult(
        total_matching_count=140,
        matches=[build_plan_search_row(total_matching_count=140)],
    )

    result_text = search_result.describe()

    assert result_text.splitlines()[0] == (
        "140 plans match. Showing the first 1. Narrow the filters to see the others."
    )


def test_the_result_text_names_a_past_and_an_archived_plan() -> None:
    """A past or archived plan is labeled, so Claude can answer "which ones are over"."""
    search_result = PlanSearchResult(
        total_matching_count=1,
        matches=[build_plan_search_row(is_past=True, is_archived=True)],
    )

    result_text = search_result.describe()

    assert "; past; archived; " in result_text


def test_the_result_text_for_no_match_says_zero_plans_match() -> None:
    """Zero is a real answer, such as "no plans are past"."""
    search_result = PlanSearchResult(total_matching_count=0, matches=[])

    assert search_result.describe() == "0 plans match."


def test_the_result_text_for_one_plan_uses_the_singular() -> None:
    """One match reads "1 plan matches", not "1 plans match"."""
    search_result = PlanSearchResult(
        total_matching_count=1, matches=[build_plan_search_row(total_matching_count=1)]
    )

    assert search_result.describe().splitlines()[0] == (
        "1 plan matches. Showing all 1."
    )


def test_the_group_text_lists_each_group_and_the_total() -> None:
    """A group with no value is written as "not set", and the total is the sum."""
    group_text = describe_plan_group_counts(
        group_by="locality",
        plan_group_counts=[
            PlanGroupCount(group_value="Miami", plan_count=4),
            PlanGroupCount(group_value="Lisbon", plan_count=2),
            PlanGroupCount(group_value=None, plan_count=1),
        ],
    )

    assert group_text == (
        "7 plans match, grouped by locality: Miami 4; Lisbon 2; not set 1."
    )


def test_the_group_text_for_no_plans_says_zero_plans_match() -> None:
    """With no rows there is no group to list."""
    group_text = describe_plan_group_counts(
        group_by="plan_status", plan_group_counts=[]
    )

    assert group_text == "0 plans match."
