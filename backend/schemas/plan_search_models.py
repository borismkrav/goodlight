"""Models for the `find_plans` tool: the filters Claude sends, the rows that come back, and the text Claude reads.

These are pure Pydantic models with no I/O. `FindPlansFilterInput` is what Claude
passes to the tool. `PlanSearchRow` is one row of the stored function
`planner.find_plans`, and `PlanGroupCount` is one row of
`planner.list_plan_counts_by_group`. Both functions read the view
`planner.plans_with_current_pairing`, so the filters here are the questions a
person can ask about their own plans. `PlanSearchResult` holds the rows and the
exact count of every match, and `describe` turns it into the sentence list
Claude reads. The counting is done by the database so Claude never has to
count lines of text.
"""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.schemas.models import PlanStatus, ShootScheduleStatus

# `earliest_shoot_first` puts the next shoot on top and plans with no date last.
# `latest_shoot_first` puts the furthest shoot on top, which answers "my most
# recent past shoot", and also puts plans with no date last.
PlanSortOrder = Literal[
    "earliest_shoot_first", "latest_shoot_first", "newest_created_first"
]

# What `list_plan_counts_by_group` can group by. `shoot_month` is the shoot date as
# `YYYY-MM`.
PlanGroupBy = Literal[
    "plan_status", "shoot_schedule_status", "locality", "country", "shoot_month"
]

MAX_PLANS_IN_ONE_ANSWER = 50
DEFAULT_PLANS_IN_ONE_ANSWER = 25


class FindPlansFilterInput(BaseModel):
    """The arguments of `find_plans`: which of the person's plans to count or list.

    Every filter is optional, and a filter left out keeps every plan, so the
    same tool answers "how many shoots are coming up", "which plans have no
    date", and "how many shoots did I have per city". Filters combine with
    AND. The person is not an argument: the tool always reads the plans of
    the person who owns the session, so Claude cannot reach another person's
    plans.

    Attributes:
        shoot_date_from: The first shoot date to keep. A plan with no shoot
            date is left out when this or `shoot_date_to` is set.
        shoot_date_to: The last shoot date to keep, inclusive.
        has_shoot_date: True keeps plans that have a shoot date. False keeps
            plans still missing one.
        is_past: True keeps plans whose shoot is over. False keeps plans
            whose shoot is not over, including plans with no date yet.
        include_archived: False leaves out plans the person archived.
        plan_statuses: The plan stages to keep.
        shoot_schedule_statuses: The steps of the current schedule to keep.
        has_approved_location: True keeps plans whose location the person
            approved. False keeps plans without one.
        locality: A city name to match, ignoring capital letters.
        country: A country name to match, ignoring capital letters.
        subject_contains: Text the plan's subject must contain, ignoring
            capital letters.
        plan_name_contains: Text the plan's name must contain, ignoring
            capital letters.
        created_from: The first day the plan was created, in UTC.
        created_to: The last day the plan was created, in UTC, inclusive.
        sort_order: The order of the listed plans.
        result_limit: How many plans to list at most. The count of every
            match is always exact.
        group_by: When set, the tool returns the number of matching plans per
            group and lists no plans.
    """

    shoot_date_from: date | None = Field(
        default=None,
        description=(
            "First shoot date to keep, as YYYY-MM-DD. A plan with no shoot date "
            "is left out when this or shoot_date_to is set."
        ),
    )
    shoot_date_to: date | None = Field(
        default=None,
        description="Last shoot date to keep, as YYYY-MM-DD, inclusive.",
    )
    has_shoot_date: bool | None = Field(
        default=None,
        description=(
            "True keeps plans that have a shoot date. False keeps plans that "
            "still have no shoot date, because the person has not given a day yet."
        ),
    )
    is_past: bool | None = Field(
        default=None,
        description=(
            "True keeps plans whose shoot is over. False keeps plans whose shoot "
            "is not over yet, including plans with no date. Null keeps both."
        ),
    )
    include_archived: bool = Field(
        default=False,
        description=(
            "False leaves out plans the person archived. True includes them."
        ),
    )
    plan_statuses: list[PlanStatus] | None = Field(
        default=None,
        description=(
            "Plan stages to keep. shoot_schedule: the person is still giving the "
            "day, time, subject, or city. location_scouting: the schedule is "
            "confirmed and a location is being picked. draft_submitted: location "
            "cards are ready. approved: the person approved a location. failed: "
            "the plan stopped with an error."
        ),
    )
    shoot_schedule_statuses: list[ShootScheduleStatus] | None = Field(
        default=None,
        description=(
            "Steps of the plan's current schedule to keep. confirmed: the person "
            "confirmed the schedule. schedule_collected: every detail is filled "
            "in and the person has not confirmed. gathering_schedule: waiting for "
            "the person's answer. proposed: a change waits for Approve. started "
            "and failed are the first step and an error."
        ),
    )
    has_approved_location: bool | None = Field(
        default=None,
        description=(
            "True keeps plans whose location the person approved. False keeps "
            "plans that have none."
        ),
    )
    locality: str | None = Field(
        default=None, description="City name to match, ignoring capital letters."
    )
    country: str | None = Field(
        default=None, description="Country name to match, ignoring capital letters."
    )
    subject_contains: str | None = Field(
        default=None,
        description="Text the plan's subject contains, such as architecture.",
    )
    plan_name_contains: str | None = Field(
        default=None, description="Text the plan's name contains."
    )
    created_from: date | None = Field(
        default=None,
        description="First day the plan was created, as YYYY-MM-DD in UTC.",
    )
    created_to: date | None = Field(
        default=None,
        description="Last day the plan was created, as YYYY-MM-DD in UTC, inclusive.",
    )
    sort_order: PlanSortOrder = Field(
        default="earliest_shoot_first",
        description=(
            "Order of the listed plans. earliest_shoot_first puts the next shoot "
            "on top. latest_shoot_first puts the furthest shoot on top, which "
            "answers the most recent past shoot. Plans with no date come last "
            "in both. newest_created_first orders by when the plan was made."
        ),
    )
    result_limit: int = Field(
        default=DEFAULT_PLANS_IN_ONE_ANSWER,
        ge=1,
        le=MAX_PLANS_IN_ONE_ANSWER,
        description=(
            "How many plans to list at most. The count of all matching plans is "
            "exact whatever this is."
        ),
    )
    group_by: PlanGroupBy | None = Field(
        default=None,
        description=(
            "When set, the result is the number of matching plans per group "
            "instead of a list of plans, and sort_order and result_limit are "
            "ignored. Use it for a question such as how many shoots per city or "
            "per month. shoot_month groups by YYYY-MM of the shoot date."
        ),
    )

    @field_validator(
        "locality",
        "country",
        "subject_contains",
        "plan_name_contains",
        mode="before",
    )
    @classmethod
    def blank_text_is_no_filter(cls, value: object) -> object:
        """Read a blank text filter as not set.

        Claude sometimes sends "" for a field the question did not mention.
        Matching plans whose city is "" would return nothing, which looks
        like an answer of zero plans.
        """
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("plan_statuses", "shoot_schedule_statuses", mode="after")
    @classmethod
    def empty_list_is_no_filter(cls, values: list[str] | None) -> list[str] | None:
        """Read an empty list of stages as not set.

        Postgres would read `[]` as "keep plans whose stage is in this empty
        list", which keeps none, and Claude would report zero plans for a
        question that named no stage at all.
        """
        if values is not None and len(values) == 0:
            return None
        return values

    @model_validator(mode="after")
    def date_ranges_run_forward(self) -> "FindPlansFilterInput":
        """Reject a date range that ends before it starts.

        Postgres would accept it and return no plans, and Claude would report
        zero plans for a range it wrote backwards. The error goes back to
        Claude as the tool result, so it can fix the dates and call again.

        Raises:
            ValueError: `shoot_date_to` is before `shoot_date_from`, or
                `created_to` is before `created_from`.
        """
        if (
            self.shoot_date_from is not None
            and self.shoot_date_to is not None
            and self.shoot_date_to < self.shoot_date_from
        ):
            raise ValueError("shoot_date_to must not be before shoot_date_from")
        if (
            self.created_from is not None
            and self.created_to is not None
            and self.created_to < self.created_from
        ):
            raise ValueError("created_to must not be before created_from")
        return self

    def build_filter_parameters(self, *, person_id: UUID) -> dict[str, object]:
        """Return the arguments that `planner.find_plans` and `planner.list_plan_counts_by_group` share.

        The two stored functions filter in the same way, so the filters are
        built here once. Each name starts with `_` because the stored
        functions name their arguments that way, so Postgres does not read
        them as columns. A filter that is not set is `None`, which the stored
        function reads as "keep every plan".

        Args:
            person_id: The person whose plans are read.

        Returns:
            The filter arguments, in the order the stored functions declare them.
        """
        return {
            "_person_id": person_id,
            "_shoot_date_from": self.shoot_date_from,
            "_shoot_date_to": self.shoot_date_to,
            "_has_shoot_date": self.has_shoot_date,
            "_is_past": self.is_past,
            "_include_archived": self.include_archived,
            "_plan_statuses": self.plan_statuses,
            "_shoot_schedule_statuses": self.shoot_schedule_statuses,
            "_has_approved_location": self.has_approved_location,
            "_locality": self.locality,
            "_country": self.country,
            "_subject_contains": self.subject_contains,
            "_plan_name_contains": self.plan_name_contains,
            "_created_from": self.created_from,
            "_created_to": self.created_to,
        }


class PlanSearchRow(BaseModel):
    """One row of `planner.find_plans`: the fields of one matching plan that Claude reads.

    The row is smaller than a `Plan` on purpose. It leaves out sessions, photos,
    and the schedule JSON, which Claude does not need to answer a question
    about many plans.

    Attributes:
        plan_id: The plan's id.
        plan_name: The plan's title.
        plan_status: The plan's stage.
        shoot_schedule_status: The step of the plan's current schedule.
        subject: What the person wants to shoot, or None until they say.
        shoot_date: The shoot day, or None until the person gives one.
        window_start_local: The shoot's start as a clock time in the shoot
            city, or None.
        window_end_local: The shoot's end as a clock time in the shoot city,
            or None.
        window_starts_next_day: True when the window starts after midnight,
            on the day after `shoot_date`.
        locality: The shoot city, or None until the person gives one.
        country: The shoot country, or None.
        is_past: True once the shoot is over. A plan with no date or no city
            is never past.
        is_archived: True after the person archived the plan.
        has_approved_location: True once the person approved a location.
        approved_location_name: The approved location's name, or None.
        created_at: When the plan was made.
        total_matching_count: How many plans match the filters in all, before
            the result limit. Postgres repeats the same number on every row.
    """

    plan_id: UUID
    plan_name: str
    plan_status: PlanStatus
    shoot_schedule_status: ShootScheduleStatus
    subject: str | None
    shoot_date: date | None
    window_start_local: time | None
    window_end_local: time | None
    window_starts_next_day: bool
    locality: str | None
    country: str | None
    is_past: bool
    is_archived: bool
    has_approved_location: bool
    approved_location_name: str | None
    created_at: datetime
    total_matching_count: int


class PlanGroupCount(BaseModel):
    """One row of `planner.list_plan_counts_by_group`: how many plans share one group value.

    Attributes:
        group_value: The shared value, such as a city or a plan stage, or None
            for the plans that have no value for the grouping field yet.
        plan_count: How many matching plans have that value.
    """

    group_value: str | None
    plan_count: int


class PlanSearchResult(BaseModel):
    """The plans `find_plans` returned and the exact number of plans that match.

    `planner.find_plans` repeats the total on each row, because that is how a
    window count works in SQL. `PlanService.find_plans` reads it once and
    stores it here, so no caller has to know that detail. The total is kept
    apart from the rows because the rows stop at `result_limit` and the total
    does not.

    Attributes:
        total_matching_count: How many plans match the filters in all.
        matches: The first plans, in the requested order.
    """

    total_matching_count: int
    matches: list[PlanSearchRow]

    def describe(self) -> str:
        """Write the count and one line per plan, as Claude reads it.

        The count comes first so Claude answers "how many" from a number the
        database counted. When the list is shorter than the count, the text
        says so, because Claude would otherwise read the list as every match.

        Returns:
            The text of the tool result.
        """
        count_phrase = _describe_match_count(match_count=self.total_matching_count)
        if self.total_matching_count == 0:
            return f"{count_phrase}."
        shown_count = len(self.matches)
        if shown_count == self.total_matching_count:
            shown_sentence = f"Showing all {shown_count}."
        else:
            shown_sentence = (
                f"Showing the first {shown_count}. "
                "Narrow the filters to see the others."
            )
        plan_lines = [_describe_plan_row(plan_row=plan_row) for plan_row in self.matches]
        return "\n".join([f"{count_phrase}. {shown_sentence}", *plan_lines])


def describe_plan_group_counts(
    *, group_by: PlanGroupBy, plan_group_counts: list[PlanGroupCount]
) -> str:
    """Write the number of plans in each group, as Claude reads it.

    A group with no value is written as "not set", which is what a plan with
    no date or no city yet is.

    Args:
        group_by: The field the plans were grouped by.
        plan_group_counts: One row per group, in the order the database returned.

    Returns:
        The text of the tool result.
    """
    total_plan_count = sum(
        plan_group_count.plan_count for plan_group_count in plan_group_counts
    )
    count_phrase = _describe_match_count(match_count=total_plan_count)
    if total_plan_count == 0:
        return f"{count_phrase}."
    group_descriptions = [
        f"{plan_group_count.group_value or 'not set'} {plan_group_count.plan_count}"
        for plan_group_count in plan_group_counts
    ]
    return f"{count_phrase}, grouped by {group_by}: " + "; ".join(
        group_descriptions
    ) + "."


def _describe_match_count(*, match_count: int) -> str:
    """Write "1 plan matches" or "N plans match", with the verb that fits the count."""
    if match_count == 1:
        return "1 plan matches"
    return f"{match_count} plans match"


def _describe_plan_row(*, plan_row: PlanSearchRow) -> str:
    """Write one plan as a line of facts separated by semicolons.

    Each fact says what it is ("city Miami", "stage approved"), so Claude can
    quote the line to the person without guessing what a bare word means. A
    fact the person has not given yet is written as "no ... yet", which is the
    answer to a question such as "which plans have no date".

    Args:
        plan_row: The plan to describe.

    Returns:
        The line, starting with `- ` and the plan's name.
    """
    subject_fact = (
        f"subject {plan_row.subject}" if plan_row.subject else "no subject yet"
    )
    date_fact = _describe_shoot_date(plan_row=plan_row)
    city_fact = f"city {plan_row.locality}" if plan_row.locality else "no city yet"
    past_fact = "past" if plan_row.is_past else "upcoming"
    location_fact = (
        f"approved location {plan_row.approved_location_name}"
        if plan_row.has_approved_location
        else "no approved location"
    )
    facts = [
        subject_fact,
        date_fact,
        city_fact,
        f"stage {plan_row.plan_status}",
        f"schedule {plan_row.shoot_schedule_status}",
        past_fact,
    ]
    if plan_row.is_archived:
        facts.append("archived")
    facts.append(location_fact)
    return f'- "{plan_row.plan_name}": ' + "; ".join(facts)


def _describe_shoot_date(*, plan_row: PlanSearchRow) -> str:
    """Write the shoot day, with its clock window when there is one, or "no date yet"."""
    if plan_row.shoot_date is None:
        return "no date yet"
    date_text = f"date {plan_row.shoot_date.isoformat()}"
    if plan_row.window_start_local is None or plan_row.window_end_local is None:
        return date_text
    start_text = plan_row.window_start_local.strftime("%H:%M")
    end_text = plan_row.window_end_local.strftime("%H:%M")
    if plan_row.window_starts_next_day:
        return f"{date_text}, {start_text} to {end_text} (after midnight, on the night of that date)"
    return f"{date_text}, {start_text} to {end_text}"
