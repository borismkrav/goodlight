"""Checks the tool list and the handlers of `ToolRegistryService`.

The handlers are plain methods, so these tests call them through the
`SessionTool` entries with a small fake plan service. The tool loop that runs them
is checked in `test_session_service.py`.
"""

from datetime import UTC, date, datetime, time
from typing import cast
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from astral import Observer
from pydantic import BaseModel

from backend.agent.agent_service import AgentService
from backend.agent.agent_tools.tool_registry_service import (
    TOOL_SEARCH_TOOL_DEFINITION,
    SessionTool,
    SessionTurnTools,
    CreatePlanInput,
    NoToolInput,
    ReviseLocationOptionsInput,
    ScoutLocationsInput,
    SetSessionNameInput,
    ToolRefused,
    ToolRegistryService,
    build_tool_definitions,
)
from backend.bin.db_service import DbService
from backend.bin.sun_events import look_up_sun_events_for_dates
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_gear_service import PlanGearService, PlanGearSuggestionOutcome
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import PlanService
from backend.plan.shot_service import ShotService, ShotSuggestionOutcome
from backend.plan.timeline_service import TimelineService, TimelineSuggestionOutcome
from backend.schemas.gear_models import GearMentions
from backend.schemas.models import (
    ChoiceOfferInput,
    NewSessionScoutOffer,
    Plan,
    ShootLocation,
    ShootScheduleChange,
)
from backend.schemas.plan_gear_models import (
    PlanGear,
    PlanGearSuggestion,
    PlanGearSuggestions,
)
from backend.schemas.plan_search_models import (
    FindPlansFilterInput,
    PlanGroupCount,
    PlanSearchResult,
)
from backend.schemas.shot_models import ShotSuggestion, ShotSuggestions
from backend.schemas.timeline_models import (
    TimelineSuggestion,
    TimelineSuggestions,
)
from backend.user.gear_review_service import GearIssue
from backend.user.gear_service import GearService
from tests.unit.gear_service_fake import FakeGearService, build_gear_proposal
from tests.unit.plan_gear_service_fake import FakePlanGearService
from tests.unit.plan_reference_service_fake import FakePlanReferenceService
from tests.unit.plan_service_support import (
    SESSION_ID,
    PERSON_ID,
    PLAN_ID,
    RESOLVED_TOMORROW,
    SHOOT_LOCATION_ID,
    RecordingPlaceResolution,
    build_plan_search_row,
    build_stored_plan,
    plan_at_schedule_collected,
)
from tests.unit.shot_service_fake import FakeShotService, build_shot_row
from tests.unit.timeline_service_fake import (
    FakeTimelineService,
    build_timeline_entry_row,
)

SONY_BODY_MENTIONS = GearMentions.model_validate(
    {"cameras": [{"maker": "Sony", "model": "A7 IV"}]}
)


class FakePlanService:
    """Stand-in for `PlanService` that returns one plan and knows whether the session has cards."""

    def __init__(self, *, plan: Plan, session_has_cards: bool = False) -> None:
        """Hold the plan to return and whether the session already holds cards."""
        self._plan = plan
        self._session_has_cards = session_has_cards
        self.started_plan_requests: list[str] = []
        self.search_result = PlanSearchResult(total_matching_count=0, matches=[])
        self.plan_group_counts: list[PlanGroupCount] = []
        self.searches: list[tuple[UUID, FindPlansFilterInput]] = []
        self.group_searches: list[tuple[UUID, FindPlansFilterInput]] = []

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the plan."""
        return self._plan

    def session_has_location_cards(self, *, plan: Plan, session_id: UUID) -> bool:
        """Return whether the session already holds cards."""
        del plan, session_id
        return self._session_has_cards

    def session_cards_await_approval(self, *, plan: Plan, session_id: UUID) -> bool:
        """Return whether the session has cards the user can still act on."""
        del plan, session_id
        return self._session_has_cards

    def find_plans(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> PlanSearchResult:
        """Record the search and return the result the test set."""
        self.searches.append((person_id, find_plans_filter_input))
        return self.search_result

    def list_plan_counts_by_group(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> list[PlanGroupCount]:
        """Record the grouped search and return the groups the test set."""
        self.group_searches.append((person_id, find_plans_filter_input))
        return self.plan_group_counts

    def start_plan(self, *, user_request: str, person_id: UUID, session_id: UUID) -> Plan:
        """Record the request and return a plan at its first stage."""
        self.started_plan_requests.append(user_request)
        return build_stored_plan(person_id=person_id, user_request=user_request)


def _session_turn(
    *,
    plan: Plan,
    plan_id: UUID | None = PLAN_ID,
    session_has_cards: bool = False,
    session_is_still_unnamed: bool = True,
    fake_plan_service: FakePlanService | None = None,
    fake_gear_service: FakeGearService | None = None,
    fake_plan_gear_service: FakePlanGearService | None = None,
    fake_shot_service: FakeShotService | None = None,
    fake_plan_reference_service: FakePlanReferenceService | None = None,
    fake_timeline_service: FakeTimelineService | None = None,
) -> SessionTurnTools:
    """Build the tools of one message over a fake plan service, gear service, and place resolver.

    `plan_id` None stands for a general session, which has no plan. The place
    resolver knows one cached city, Lisbon, under the id `city-1`.
    """
    plan_service = fake_plan_service or FakePlanService(
        plan=plan, session_has_cards=session_has_cards
    )
    gear_service = fake_gear_service or FakeGearService()
    plan_gear_service = fake_plan_gear_service or FakePlanGearService()
    shot_service = fake_shot_service or FakeShotService()
    plan_reference_service = fake_plan_reference_service or FakePlanReferenceService()
    timeline_service = fake_timeline_service or FakeTimelineService()
    tool_registry_service = ToolRegistryService(
        plan_service=cast(PlanService, plan_service),
        gear_service=cast(GearService, gear_service),
        plan_gear_service=cast(PlanGearService, plan_gear_service),
        shot_service=cast(ShotService, shot_service),
        plan_reference_service=cast(PlanReferenceService, plan_reference_service),
        timeline_service=cast(TimelineService, timeline_service),
        db_service=cast(DbService, object()),
        agent_service=cast(AgentService, object()),
        place_resolution_service=cast(PlaceResolutionService, RecordingPlaceResolution()),
    )
    return tool_registry_service.start_session_turn(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        plan_id=plan_id,
        session_is_still_unnamed=session_is_still_unnamed,
    )


def _tool(*, session_turn_tools: SessionTurnTools, tool_name: str) -> SessionTool:
    """Return the named tool of the message."""
    tools_by_name = {
        session_tool.name: session_tool for session_tool in session_turn_tools.session_tools
    }
    return tools_by_name[tool_name]


def _run(
    *, session_turn_tools: SessionTurnTools, tool_name: str, tool_input: BaseModel | None = None
) -> str:
    """Run the named tool's handler with its input, or with no input."""
    session_tool = _tool(session_turn_tools=session_turn_tools, tool_name=tool_name)
    return session_tool.handler(tool_input=tool_input or NoToolInput())


def _approved_plan() -> Plan:
    """Return a plan with a confirmed schedule and an approved location."""
    stored_at = datetime(year=2026, month=10, day=7, tzinfo=UTC)
    return plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "approved",
            "shoot_schedule_status": "confirmed",
            "shoot_location": ShootLocation(
                shoot_location_id=SHOOT_LOCATION_ID,
                plan_id=PLAN_ID,
                poi_id="poi-1",
                location_name="Vizcaya",
                label="Gardens",
                latitude=25.74,
                longitude=-80.21,
                created_at=stored_at,
            ),
            "location_approved_at": stored_at,
        }
    )


def test_every_session_gets_the_same_tool_list() -> None:
    """A plan session and a general session, named or not, are offered identical definitions.

    The tool list is the start of every request, so a list that changed
    between messages would stop the API from reusing its prompt cache.
    """
    plan_session_turn = _session_turn(plan=_approved_plan())
    general_session_turn = _session_turn(
        plan=_approved_plan(), plan_id=None, session_is_still_unnamed=False
    )

    plan_session_definitions = build_tool_definitions(session_tools=plan_session_turn.session_tools)
    general_session_definitions = build_tool_definitions(
        session_tools=general_session_turn.session_tools
    )

    assert plan_session_definitions == general_session_definitions


def test_the_tool_search_tool_comes_first_and_the_core_tools_stay_loaded() -> None:
    """The search tool is never deferred, and the tools the prompts name are loaded up front."""
    tool_definitions = build_tool_definitions(
        session_tools=_session_turn(plan=_approved_plan()).session_tools
    )

    assert tool_definitions[0] == TOOL_SEARCH_TOOL_DEFINITION
    loaded_tool_names = [
        tool_definition["name"]
        for tool_definition in tool_definitions[1:]
        if "defer_loading" not in tool_definition
    ]
    deferred_tool_names = [
        tool_definition["name"]
        for tool_definition in tool_definitions[1:]
        if tool_definition.get("defer_loading") is True
    ]
    assert loaded_tool_names == [
        "create_plan",
        "set_session_name",
        "get_shoot_schedule",
        "propose_schedule_change",
        "save_gear",
        "find_plans",
    ]
    assert deferred_tool_names == [
        "get_shoot_location",
        "get_plan_description",
        "get_plan_gear",
        "suggest_plan_gear",
        "get_day_context",
        "suggest_day_timeline",
        "get_plan_references",
        "get_shot_context",
        "suggest_shots",
        "offer_choices",
        "revise_location_options",
        "scout_locations",
    ]


# The API's limits for one request, summed over every tool sent with
# `strict: true`, deferred ones included. A request over any of them is
# rejected whole, so every session message would fail, not only the call to the
# tool that pushed the total over. Source: the "Explicit limits" table of the
# structured outputs docs, which strict tool use shares.
MAX_STRICT_TOOLS_PER_REQUEST = 20
MAX_OPTIONAL_PARAMETERS_PER_REQUEST = 24
MAX_UNION_PARAMETERS_PER_REQUEST = 16

LIMIT_FIX_HINT = (
    "Set is_strict=False on the SessionTool that added the most in "
    "ToolRegistryService._build_session_tools. Its arguments are still checked "
    "with its input model before the handler runs."
)


def _strict_tool_definitions() -> list[dict[str, object]]:
    """Return the definitions of every strict tool the registry sends with a request."""
    tool_definitions = build_tool_definitions(
        session_tools=_session_turn(plan=_approved_plan()).session_tools
    )
    return [
        tool_definition
        for tool_definition in tool_definitions
        if tool_definition.get("strict") is True
    ]


def _count_union_parameters(schema_node: object) -> int:
    """Count the `anyOf` and type-array nodes in a JSON schema, as the API does."""
    if isinstance(schema_node, list):
        return sum(_count_union_parameters(item) for item in schema_node)
    if not isinstance(schema_node, dict):
        return 0
    is_union = "anyOf" in schema_node or isinstance(schema_node.get("type"), list)
    return int(is_union) + sum(_count_union_parameters(value) for value in schema_node.values())


def _count_optional_parameters(schema_node: object) -> int:
    """Count the properties not listed in `required`, in every object of a JSON schema."""
    if isinstance(schema_node, list):
        return sum(_count_optional_parameters(item) for item in schema_node)
    if not isinstance(schema_node, dict):
        return 0
    optional_here = 0
    properties = schema_node.get("properties")
    if isinstance(properties, dict):
        required_names = set(cast(list[str], schema_node.get("required", [])))
        optional_names = [name for name in properties if name not in required_names]
        optional_here = len(optional_names)
    nested_optional = sum(
        _count_optional_parameters(value) for value in schema_node.values()
    )
    return optional_here + nested_optional


def test_the_strict_tools_stay_under_the_api_limit_of_strict_tools() -> None:
    """The API accepts at most 20 strict tools in one request, so the list cannot grow past it."""
    strict_tool_names = [
        tool_definition["name"] for tool_definition in _strict_tool_definitions()
    ]

    assert len(strict_tool_names) <= MAX_STRICT_TOOLS_PER_REQUEST, (
        f"{len(strict_tool_names)} strict tools, the limit is "
        f"{MAX_STRICT_TOOLS_PER_REQUEST}: {strict_tool_names}. {LIMIT_FIX_HINT}"
    )


def test_the_strict_tools_stay_under_the_api_limit_of_optional_parameters() -> None:
    """The API accepts at most 24 optional parameters across the strict schemas of one request."""
    optional_counts_by_tool = {
        tool_definition["name"]: _count_optional_parameters(tool_definition["input_schema"])
        for tool_definition in _strict_tool_definitions()
    }
    total_optional_parameters = sum(optional_counts_by_tool.values())

    assert total_optional_parameters <= MAX_OPTIONAL_PARAMETERS_PER_REQUEST, (
        f"{total_optional_parameters} optional parameters, the limit is "
        f"{MAX_OPTIONAL_PARAMETERS_PER_REQUEST}: {optional_counts_by_tool}. {LIMIT_FIX_HINT}"
    )


def test_the_strict_tools_stay_under_the_api_limit_of_union_parameters() -> None:
    """The API accepts at most 16 union-typed parameters across the strict schemas of one request.

    A nullable field (`str | None`) is a union, so each one counts.
    `propose_schedule_change` alone uses all 16.
    """
    union_counts_by_tool = {
        tool_definition["name"]: _count_union_parameters(tool_definition["input_schema"])
        for tool_definition in _strict_tool_definitions()
    }
    total_union_parameters = sum(union_counts_by_tool.values())

    assert total_union_parameters <= MAX_UNION_PARAMETERS_PER_REQUEST, (
        f"{total_union_parameters} union parameters, the limit is "
        f"{MAX_UNION_PARAMETERS_PER_REQUEST}: {union_counts_by_tool}. {LIMIT_FIX_HINT}"
    )


def test_the_limit_counters_count_what_the_api_counts() -> None:
    """A nullable field is one union, and a field missing from `required` is one optional parameter.

    Without this check, a counter that always returned 0 would let the limit
    tests pass while the API rejected the request.
    """
    nullable_optional_schema = {
        "type": "object",
        "properties": {
            "subject": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "locality": {"type": ["string", "null"]},
            "note": {"type": "string"},
        },
        "required": ["subject"],
    }

    assert _count_union_parameters(nullable_optional_schema) == 2
    assert _count_optional_parameters(nullable_optional_schema) == 2


def test_no_tool_input_schema_has_an_id_field() -> None:
    """A model-supplied id could reach another person's plan, so none of the tools takes one."""
    for session_tool in _session_turn(plan=_approved_plan()).session_tools:
        field_names = list(session_tool.input_model.model_fields)

        assert not [name for name in field_names if name.endswith("_id")], session_tool.name


def test_every_plan_tool_refuses_in_a_session_with_no_plan() -> None:
    """A general session gets the plan tools too, and each one tells Claude to start a plan."""
    general_session_turn = _session_turn(plan=_approved_plan(), plan_id=None)
    tool_inputs_by_name: dict[str, BaseModel] = {
        "get_shoot_schedule": NoToolInput(),
        "propose_schedule_change": ShootScheduleChange(subject="architecture"),
        "get_shoot_location": NoToolInput(),
        "get_plan_description": NoToolInput(),
        "offer_choices": ChoiceOfferInput.model_validate(
            obj={
                "options": [
                    {"chip_label": "Earlier", "content": "2 PM", "reply_text": "Earlier"},
                    {"chip_label": "Later", "content": "4 PM", "reply_text": "Later"},
                ]
            }
        ),
        "revise_location_options": ReviseLocationOptionsInput(user_request="quieter"),
        "scout_locations": ScoutLocationsInput(user_request="architecture"),
    }

    for tool_name, tool_input in tool_inputs_by_name.items():
        session_tool = _tool(session_turn_tools=general_session_turn, tool_name=tool_name)

        with pytest.raises(ToolRefused, match="no plan yet"):
            session_tool.handler(tool_input=tool_input)


def test_create_plan_refuses_in_a_session_that_already_has_a_plan() -> None:
    """A plan session gets `create_plan` too, but a session belongs to one plan only."""
    fake_plan_service = FakePlanService(plan=_approved_plan())
    plan_session_turn = _session_turn(plan=_approved_plan(), fake_plan_service=fake_plan_service)

    with pytest.raises(ToolRefused, match="already belongs to a plan"):
        _run(
            session_turn_tools=plan_session_turn,
            tool_name="create_plan",
            tool_input=CreatePlanInput(user_request="portraits in Paris"),
        )

    assert fake_plan_service.started_plan_requests == []


def test_create_plan_in_a_session_with_no_plan_starts_one() -> None:
    """The started plan waits on the message for its schedule step."""
    fake_plan_service = FakePlanService(plan=_approved_plan())
    general_session_turn = _session_turn(
        plan=_approved_plan(), plan_id=None, fake_plan_service=fake_plan_service
    )

    _run(
        session_turn_tools=general_session_turn,
        tool_name="create_plan",
        tool_input=CreatePlanInput(user_request="portraits in Paris"),
    )

    assert fake_plan_service.started_plan_requests == ["portraits in Paris"]
    assert general_session_turn.started_plan is not None


def test_a_named_session_refuses_to_be_renamed() -> None:
    """A session is named once, so the title does not keep changing."""
    named_session_turn = _session_turn(plan=_approved_plan(), session_is_still_unnamed=False)

    with pytest.raises(ToolRefused, match="already has a name"):
        _run(
            session_turn_tools=named_session_turn,
            tool_name="set_session_name",
            tool_input=SetSessionNameInput(session_name="Another title"),
        )


def test_the_schedule_tool_returns_the_set_fields_only() -> None:
    """The result is small: unset fields are left out, and the stage is stated."""
    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan()), tool_name="get_shoot_schedule"
    )

    assert '"subject":"architecture"' in result_text
    assert "null" not in result_text
    assert "Plan stage: approved" in result_text


def test_the_schedule_tool_says_so_when_nothing_is_confirmed() -> None:
    """The backend safeguard for a session opened before the first confirmation."""
    for plan in (build_stored_plan(), plan_at_schedule_collected()):
        result_text = _run(
            session_turn_tools=_session_turn(plan=plan), tool_name="get_shoot_schedule"
        )

        assert result_text == "No confirmed shoot schedule yet."


def _expected_evening_golden_hour_text(*, latitude: float, longitude: float) -> str:
    """Return the "HH:MM to HH:MM" of the evening golden hour on the plan's date, seen from these coordinates."""
    sun_events = look_up_sun_events_for_dates(
        observer=Observer(latitude=latitude, longitude=longitude),
        timezone=ZoneInfo("Europe/Lisbon"),
        event_dates=[RESOLVED_TOMORROW],
    ).events
    evening_golden_hours = [
        sun_event for sun_event in sun_events if sun_event.kind == "evening_golden_hour"
    ]
    evening_golden_hour = evening_golden_hours[0]
    assert evening_golden_hour.end is not None
    start_clock_time = evening_golden_hour.start.strftime("%H:%M")
    end_clock_time = evening_golden_hour.end.strftime("%H:%M")
    return f"Evening golden hour {start_clock_time} to {end_clock_time}"


def test_the_schedule_tool_gives_the_sun_times_at_the_approved_location() -> None:
    """Claude reads the real golden hour, so "when is golden hour?" needs no guess.

    The approved location's coordinates are used, so the times match the sun chart.
    """
    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan()), tool_name="get_shoot_schedule"
    )

    assert "Sun times on 2026-10-08 at the shoot place, in local clock time (Europe/Lisbon)" in result_text
    assert _expected_evening_golden_hour_text(latitude=25.74, longitude=-80.21) in result_text
    assert "Sunset " in result_text


def _approved_plan_at_polar_coordinates(
    *, latitude: float, longitude: float, shoot_date: date, window_start: time, window_end: time
) -> Plan:
    """Return the approved plan moved to a polar place, a date, and a clock window.

    The cached city stays Lisbon, so the sun times are given in Lisbon's clock
    time, but the sun is seen from the coordinates given here.
    """
    approved_plan = _approved_plan()
    assert approved_plan.shoot_location is not None
    assert approved_plan.shoot_schedule is not None
    return approved_plan.model_copy(
        update={
            "shoot_location": approved_plan.shoot_location.model_copy(
                update={"latitude": latitude, "longitude": longitude}
            ),
            "shoot_schedule": approved_plan.shoot_schedule.model_copy(
                update={
                    "shoot_date": shoot_date,
                    "window_start_local": window_start,
                    "window_end_local": window_end,
                }
            ),
        }
    )


def test_the_schedule_tool_includes_the_next_dates_sunset_for_a_window_past_midnight() -> None:
    """In Reykjavik at midsummer the sunset after midnight is inside the window, and is marked as next day.

    Without the next date's events Claude says there is no sunset in the window.
    """
    plan = _approved_plan_at_polar_coordinates(
        latitude=64.1466,
        longitude=-21.9426,
        shoot_date=date(year=2027, month=6, day=21),
        window_start=time(hour=22),
        window_end=time(hour=2),
    )

    result_text = _run(session_turn_tools=_session_turn(plan=plan), tool_name="get_shoot_schedule")

    assert "Sunset 01:02 (next day)" in result_text


def test_the_schedule_tool_gives_claude_the_reason_an_event_is_missing() -> None:
    """On Svalbard at midsummer the tool says why there is no golden hour, so Claude can say it."""
    plan = _approved_plan_at_polar_coordinates(
        latitude=78.22,
        longitude=15.65,
        shoot_date=date(year=2026, month=6, day=21),
        window_start=time(hour=20),
        window_end=time(hour=21),
    )

    result_text = _run(session_turn_tools=_session_turn(plan=plan), tool_name="get_shoot_schedule")

    assert "Events that do not happen:" in result_text
    assert "There is no evening golden hour on this date" in result_text
    assert "There is no sunset on this date: the sun stays above the horizon all day (midnight sun)." in result_text


def test_the_schedule_tool_uses_the_city_center_before_a_location_is_approved() -> None:
    """A confirmed schedule with no approved location still gets sun times, from the cached city."""
    confirmed_plan_without_location = plan_at_schedule_collected().model_copy(
        update={"plan_status": "location_scouting", "shoot_schedule_status": "confirmed"}
    )

    result_text = _run(
        session_turn_tools=_session_turn(plan=confirmed_plan_without_location),
        tool_name="get_shoot_schedule",
    )

    assert _expected_evening_golden_hour_text(latitude=38.72, longitude=-9.14) in result_text


def test_the_schedule_tool_says_the_sun_times_are_unavailable_when_the_city_is_missing() -> None:
    """Without a stored city there is no timezone, so Claude is told to ask instead of estimating."""
    plan_with_unknown_city = _approved_plan().model_copy(
        update={"locality_id": "city-that-is-not-cached"}
    )

    result_text = _run(
        session_turn_tools=_session_turn(plan=plan_with_unknown_city),
        tool_name="get_shoot_schedule",
    )

    assert "Sun times are not available for this plan" in result_text
    assert "Evening golden hour" not in result_text


def test_the_location_tool_returns_the_approved_place() -> None:
    """Only the name, label, and coordinates that are set come back."""
    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan()), tool_name="get_shoot_location"
    )

    assert result_text == (
        'Approved location: {"name": "Vizcaya", "label": "Gardens", '
        '"latitude": 25.74, "longitude": -80.21}'
    )


def test_the_location_tool_says_so_when_no_location_is_approved() -> None:
    """A plan that is still scouting has no place to report."""
    scouting_plan = _approved_plan().model_copy(
        update={
            "plan_status": "location_scouting",
            "shoot_location": None,
            "location_approved_at": None,
        }
    )

    result_text = _run(
        session_turn_tools=_session_turn(plan=scouting_plan), tool_name="get_shoot_location"
    )

    assert result_text == "No location approved yet. Plan stage: location_scouting."


def test_the_description_tool_returns_the_plan_description_as_plain_text() -> None:
    """Claude reads what the person wrote under the hero photo."""
    described_plan = _approved_plan().model_copy(
        update={"description_text": "A calm, editorial look.\nNo flash."}
    )

    result_text = _run(
        session_turn_tools=_session_turn(plan=described_plan), tool_name="get_plan_description"
    )

    assert result_text == "A calm, editorial look.\nNo flash."


def test_the_description_tool_says_so_when_the_plan_has_no_description() -> None:
    """A plan nobody described gives Claude a sentence and not an empty result."""
    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan()), tool_name="get_plan_description"
    )

    assert result_text == "The plan has no description yet."


SCOUT_INPUT = ScoutLocationsInput(user_request="a cool architectural location")


def test_scouting_in_a_session_with_cards_offers_a_new_session_button() -> None:
    """A session holds one set of cards, so the tool queues a button and no search.

    The button keeps the user's words, so the new session's search uses them.
    """
    session_turn_tools = _session_turn(plan=_approved_plan(), session_has_cards=True)

    result_text = _run(
        session_turn_tools=session_turn_tools, tool_name="scout_locations", tool_input=SCOUT_INPUT
    )

    assert session_turn_tools.location_scout_request is None
    assert session_turn_tools.new_session_scout_offer == NewSessionScoutOffer(
        user_request="a cool architectural location"
    )
    assert "Scout in a new session" in result_text


def test_scouting_is_refused_while_a_search_runs() -> None:
    """Only one search runs at a time for a plan."""
    searching_plan = _approved_plan().model_copy(
        update={"location_search_in_progress": True}
    )

    with pytest.raises(ToolRefused, match="search is running"):
        _run(
            session_turn_tools=_session_turn(plan=searching_plan),
            tool_name="scout_locations",
            tool_input=SCOUT_INPUT,
        )


def test_scouting_is_refused_before_the_schedule_is_confirmed() -> None:
    """There is no schedule to search with until the first confirmation."""
    with pytest.raises(ToolRefused, match="no confirmed schedule"):
        _run(
            session_turn_tools=_session_turn(plan=plan_at_schedule_collected()),
            tool_name="scout_locations",
            tool_input=SCOUT_INPUT,
        )


def test_scouting_a_plan_that_names_a_landmark_queues_the_search() -> None:
    """The landmark stays the approved location, and the user can still look for another place."""
    landmark_plan = _approved_plan().model_copy(update={"poi_id": "poi-1"})
    session_turn_tools = _session_turn(plan=landmark_plan)

    _run(
        session_turn_tools=session_turn_tools,
        tool_name="scout_locations",
        tool_input=SCOUT_INPUT,
    )

    assert session_turn_tools.location_scout_request == "a cool architectural location"


def test_scouting_on_an_approved_plan_only_queues_the_search() -> None:
    """The tool changes nothing itself. The search runs after the reply."""
    session_turn_tools = _session_turn(plan=_approved_plan())

    result_text = _run(
        session_turn_tools=session_turn_tools, tool_name="scout_locations", tool_input=SCOUT_INPUT
    )

    assert session_turn_tools.location_scout_request == "a cool architectural location"
    assert session_turn_tools.new_session_scout_offer is None
    assert "nothing about the plan changes" in result_text


def test_save_gear_refuses_in_a_plans_session() -> None:
    """A plan's session changes the plan's kit list, not the person's own gear, so it stores no card."""
    fake_gear_service = FakeGearService()
    plan_session_turn = _session_turn(plan=_approved_plan(), fake_gear_service=fake_gear_service)

    with pytest.raises(ToolRefused, match="plan's session"):
        _run(
            session_turn_tools=plan_session_turn,
            tool_name="save_gear",
            tool_input=SONY_BODY_MENTIONS,
        )

    assert fake_gear_service.proposed_gear_mentions == []


def test_save_gear_queues_the_cards_and_says_nothing_is_saved_yet() -> None:
    """The cards are shown after the answer, and Claude is told the person still has to press Save."""
    fake_gear_service = FakeGearService()
    gear_proposal = build_gear_proposal(session_id=SESSION_ID)
    fake_gear_service.offered_gear_proposals = [gear_proposal]
    general_session_turn = _session_turn(
        plan=_approved_plan(), plan_id=None, fake_gear_service=fake_gear_service
    )

    result_text = _run(
        session_turn_tools=general_session_turn,
        tool_name="save_gear",
        tool_input=SONY_BODY_MENTIONS,
    )

    assert general_session_turn.gear_proposals_to_show == [gear_proposal]
    assert "Sony ILCE-7M4 (Sony E): Save button, starting at quantity 1" in result_text
    assert "Never say the gear is saved" in result_text


def test_save_gear_tells_claude_which_facts_to_ask_for() -> None:
    """An item that still misses a fact gets no card, and Claude is told what to ask."""
    fake_gear_service = FakeGearService()
    fake_gear_service.offered_issues = [
        GearIssue(
            issue_kind="missing_details",
            subject="Acme X1",
            detail="not in the catalog, so it still needs: mount_name",
        )
    ]
    general_session_turn = _session_turn(
        plan=_approved_plan(), plan_id=None, fake_gear_service=fake_gear_service
    )

    result_text = _run(
        session_turn_tools=general_session_turn,
        tool_name="save_gear",
        tool_input=SONY_BODY_MENTIONS,
    )

    assert general_session_turn.gear_proposals_to_show == []
    assert "Acme X1: not in the catalog, so it still needs: mount_name" in result_text
    assert "call save_gear again" in result_text


def test_get_plan_gear_returns_the_inventory_and_kit_text_of_the_plan() -> None:
    """Claude reads the same text the service describes, for this plan and this person."""
    fake_plan_gear_service = FakePlanGearService()
    fake_plan_gear_service.context_text = "Gear the person owns:\n- lens: Sony FE 24-70mm"

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_gear_service=fake_plan_gear_service
        ),
        tool_name="get_plan_gear",
    )

    assert result_text == "Gear the person owns:\n- lens: Sony FE 24-70mm"


def test_suggest_plan_gear_stores_the_items_and_tells_claude_what_was_skipped() -> None:
    """The result lists what waits on the Kit tab, each skipped reason, and each fit warning."""
    fake_plan_gear_service = FakePlanGearService()
    fake_plan_gear_service.suggestion_outcome = PlanGearSuggestionOutcome(
        stored_gear=[
            PlanGear(
                plan_gear_id=UUID(int=1),
                plan_id=PLAN_ID,
                item_id=None,
                gear_type="other",
                display_name="Carbon tripod",
                gear_source="rented",
                rental_cost=None,
                rental_currency=None,
                plan_gear_status="suggested",
                created_at=datetime(year=2026, month=10, day=19, tzinfo=UTC),
            )
        ],
        skipped_reasons=["Sigma 14mm is not in the person's gear."],
        fit_warnings=["Old 28mm does not fit any camera body on this plan."],
    )

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_gear_service=fake_plan_gear_service
        ),
        tool_name="suggest_plan_gear",
        tool_input=PlanGearSuggestions(
            suggestions=[
                PlanGearSuggestion(
                    display_name="Carbon tripod",
                    gear_type="other",
                    gear_source="rented",
                    reason="Long exposure at blue hour.",
                )
            ]
        ),
    )

    assert "1 item(s) now wait on the Kit tab" in result_text
    assert "Stored: Carbon tripod (rented)." in result_text
    assert "Skipped: Sigma 14mm is not in the person's gear." in result_text
    assert "Warning: Old 28mm does not fit any camera body on this plan." in result_text
    assert fake_plan_gear_service.suggested_for == [(PLAN_ID, PERSON_ID)]


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("get_plan_gear", None),
        (
            "suggest_plan_gear",
            PlanGearSuggestions(
                suggestions=[
                    PlanGearSuggestion(
                        display_name="Carbon tripod",
                        gear_type="other",
                        gear_source="rented",
                        reason="Long exposure.",
                    )
                ]
            ),
        ),
    ],
)
def test_the_plan_gear_tools_refuse_in_a_session_with_no_plan(
    tool_name: str, tool_input: PlanGearSuggestions | None
) -> None:
    """A general session has no kit list, so Claude is told to start a plan."""
    session_turn_tools = _session_turn(plan=_approved_plan(), plan_id=None)

    with pytest.raises(ToolRefused):
        _run(session_turn_tools=session_turn_tools, tool_name=tool_name, tool_input=tool_input)


def test_get_shot_context_gives_the_sun_times_the_place_and_the_shot_text() -> None:
    """Claude plans shots for the real light that day, so it reads the sun times, the place, and the shots together."""
    fake_shot_service = FakeShotService()
    fake_shot_service.context_text = "Shots on this plan:\n- Skyline (accepted)"

    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan(), fake_shot_service=fake_shot_service),
        tool_name="get_shot_context",
    )

    assert _expected_evening_golden_hour_text(latitude=25.74, longitude=-80.21) in result_text
    assert 'Approved location: {"name": "Vizcaya"' in result_text
    assert "Shots on this plan:\n- Skyline (accepted)" in result_text


def test_get_shot_context_says_where_shots_sit_on_the_shoot_day_schedule() -> None:
    """A shot has no time of its own, so the schedule text from the timeline service rides along."""
    fake_timeline_service = FakeTimelineService()
    fake_timeline_service.shot_schedule_text = (
        "On the Shoot Day schedule (local time):\n- Skyline: 17:00-17:25"
    )

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_timeline_service=fake_timeline_service
        ),
        tool_name="get_shot_context",
    )

    assert "On the Shoot Day schedule (local time):\n- Skyline: 17:00-17:25" in result_text


def test_get_shot_context_says_so_when_no_schedule_is_confirmed() -> None:
    """Without a confirmed schedule there are no sun times, and Claude is told not to guess."""
    result_text = _run(
        session_turn_tools=_session_turn(plan=plan_at_schedule_collected()),
        tool_name="get_shot_context",
    )

    assert result_text.startswith("No confirmed shoot schedule yet, so the sun times are not known.")


def test_suggest_shots_passes_the_creative_fields_and_tells_claude_what_was_stored_skipped_and_unmatched() -> None:
    """The result lists the shots waiting on the Shots tab, each skipped reason, and each unmatched kit note."""
    fake_shot_service = FakeShotService()
    fake_shot_service.suggestion_outcome = ShotSuggestionOutcome(
        stored_shots=[
            build_shot_row(
                shot_id=UUID(int=7),
                plan_id=PLAN_ID,
                title="Skyline from the pier",
                shot_status="suggested",
            )
        ],
        skipped_reasons=["Reflections was removed by the person."],
        unmatched_gear_notes=["Sigma 14mm is not on the kit list."],
    )

    result_text = _run(
        session_turn_tools=_session_turn(plan=_approved_plan(), fake_shot_service=fake_shot_service),
        tool_name="suggest_shots",
        tool_input=ShotSuggestions(
            suggestions=[
                ShotSuggestion(
                    title="Skyline from the pier",
                    description="Wide, low angle.",
                    pose="Looking over the shoulder",
                    lighting="Backlit by the sunset",
                    reason="The sky is deep blue.",
                )
            ]
        ),
    )

    assert "1 shot(s) now wait on the Shots tab" in result_text
    assert "Stored: Skyline from the pier." in result_text
    assert "Skipped: Reflections was removed by the person." in result_text
    assert "Note: Sigma 14mm is not on the kit list." in result_text
    assert fake_shot_service.suggested_for == [PLAN_ID]


def test_get_plan_references_returns_the_board_description() -> None:
    """Claude reads the captions of the mood board, for the plan of the session."""
    fake_plan_reference_service = FakePlanReferenceService()
    fake_plan_reference_service.description_text = "1. Uploaded picture: moody pier at dusk"

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_reference_service=fake_plan_reference_service
        ),
        tool_name="get_plan_references",
    )

    assert result_text == "1. Uploaded picture: moody pier at dusk"
    assert fake_plan_reference_service.described_plan_ids == [PLAN_ID]


def test_get_shot_context_includes_the_mood_board_captions() -> None:
    """Shots are planned with the look the person collected, so the captions ride along."""
    fake_plan_reference_service = FakePlanReferenceService()
    fake_plan_reference_service.description_text = "1. neon reflections"

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_reference_service=fake_plan_reference_service
        ),
        tool_name="get_shot_context",
    )

    assert "Mood board:\n1. neon reflections" in result_text


def test_get_day_context_gives_the_window_the_sun_times_and_the_timeline_text() -> None:
    """Claude builds the day around the confirmed window and the light, so it reads them with the steps."""
    fake_timeline_service = FakeTimelineService()
    fake_timeline_service.context_text = "Steps:\n- 17:15-18:00 Arrive (accepted)"

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_timeline_service=fake_timeline_service
        ),
        tool_name="get_day_context",
    )

    assert result_text.startswith("Confirmed shoot window: 16:00 to 18:00 local time.")
    assert _expected_evening_golden_hour_text(latitude=25.74, longitude=-80.21) in result_text
    assert "Steps:\n- 17:15-18:00 Arrive (accepted)" in result_text


def test_get_day_context_says_so_when_no_window_is_confirmed() -> None:
    """Without a confirmed schedule, Claude is told there is no window and no sun times."""
    result_text = _run(
        session_turn_tools=_session_turn(plan=plan_at_schedule_collected()),
        tool_name="get_day_context",
    )

    assert result_text.startswith("No confirmed shoot window yet.")
    assert "No confirmed shoot schedule yet, so the sun times are not known." in result_text


def test_suggest_day_timeline_tells_claude_what_was_stored_skipped_and_overlapping() -> None:
    """The result lists the blocks waiting on the Shoot Day tab, by the description the service built, and every problem Claude should know about."""
    fake_timeline_service = FakeTimelineService()
    fake_timeline_service.suggestion_outcome = TimelineSuggestionOutcome(
        stored_entries=[
            build_timeline_entry_row(
                plan_id=PLAN_ID,
                timeline_entry_id=UUID(int=9),
                timeline_status="suggested",
            ),
            build_timeline_entry_row(
                plan_id=PLAN_ID,
                timeline_entry_id=UUID(int=10),
                title=None,
                entry_kind="shot",
                shot_id=UUID(int=7),
                timeline_status="suggested",
            ),
        ],
        stored_descriptions=[
            "Arrive and scout (17:15-18:00, location Production)",
            "Skyline from the pier (18:00-18:25, location Rooftop)",
        ],
        skipped_reasons=[
            "Pack up was removed by the person.",
            "Not a real shot is not on the plan's shot list, so it was not scheduled.",
        ],
        overlap_warnings=["Arrive and scout overlaps Set up in the same location."],
    )

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_timeline_service=fake_timeline_service
        ),
        tool_name="suggest_day_timeline",
        tool_input=TimelineSuggestions(
            entries=[
                TimelineSuggestion(
                    entry_kind="arrive",
                    title="Arrive and scout",
                    starts_at_local=time(hour=17, minute=15),
                    ends_at_local=time(hour=18),
                    reason="Time to find the angle before the light.",
                )
            ]
        ),
    )

    assert "2 block(s) now wait on the Shoot Day tab" in result_text
    assert "Stored: Arrive and scout (17:15-18:00, location Production)." in result_text
    assert "Stored: Skyline from the pier (18:00-18:25, location Rooftop)." in result_text
    assert "Skipped: Pack up was removed by the person." in result_text
    assert "Skipped: Not a real shot is not on the plan's shot list" in result_text
    assert "Warning: Arrive and scout overlaps Set up in the same location." in result_text
    assert fake_timeline_service.suggested_for == [PLAN_ID]


def test_suggest_day_timeline_passes_shot_setup_and_activity_suggestions_to_the_service() -> None:
    """A suggestion may be a shot, a whole setup, or an activity, and each reaches the service as written."""
    fake_timeline_service = FakeTimelineService()

    _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_timeline_service=fake_timeline_service
        ),
        tool_name="suggest_day_timeline",
        tool_input=TimelineSuggestions(
            entries=[
                TimelineSuggestion(
                    entry_kind="shot_setup",
                    shot_setup_name="Natural light",
                    starts_at_local=time(hour=16),
                    ends_at_local=time(hour=17),
                    reason="Soft light before sunset.",
                ),
                TimelineSuggestion(
                    entry_kind="shot",
                    shot_title="Skyline from the pier",
                    starts_at_local=time(hour=17, minute=30),
                    ends_at_local=time(hour=17, minute=55),
                    reason="Golden hour.",
                ),
                TimelineSuggestion(
                    entry_kind="travel",
                    title="Drive to the rooftop",
                    starts_at_local=time(hour=18),
                    ends_at_local=time(hour=18, minute=20),
                    reason="Move for the blue hour.",
                ),
            ]
        ),
    )

    sent_suggestions = fake_timeline_service.received_suggestions[0]
    assert [suggestion.entry_kind for suggestion in sent_suggestions] == [
        "shot_setup",
        "shot",
        "travel",
    ]
    assert sent_suggestions[0].shot_setup_name == "Natural light"
    assert sent_suggestions[1].shot_title == "Skyline from the pier"
    assert sent_suggestions[2].title == "Drive to the rooftop"


def test_find_plans_answers_in_a_session_that_has_no_plan() -> None:
    """The tool reads the person's plans, so a session with no plan can use it.

    A person who has not started a plan yet asks "how many shoots do I have
    coming up". Every other plan tool refuses in that session because it has no
    plan to read, so only a tool that reads all of the person's plans can
    answer the question.
    """
    fake_plan_service = FakePlanService(plan=_approved_plan())
    fake_plan_service.search_result = PlanSearchResult(
        total_matching_count=1,
        matches=[build_plan_search_row(total_matching_count=1)],
    )

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), plan_id=None, fake_plan_service=fake_plan_service
        ),
        tool_name="find_plans",
        tool_input=FindPlansFilterInput(is_past=False),
    )

    assert result_text.splitlines()[0] == "1 plan matches. Showing all 1."
    assert '- "Miami roofs":' in result_text


def test_find_plans_reads_the_plans_of_the_person_who_owns_the_session() -> None:
    """The person id comes from the session, and the input has no field for it.

    Claude could otherwise ask for another person's plans by sending their id.
    """
    fake_plan_service = FakePlanService(plan=_approved_plan())
    find_plans_filter_input = FindPlansFilterInput(is_past=True)

    _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_service=fake_plan_service
        ),
        tool_name="find_plans",
        tool_input=find_plans_filter_input,
    )

    assert fake_plan_service.searches == [(PERSON_ID, find_plans_filter_input)]
    assert "person_id" not in FindPlansFilterInput.model_fields


def test_find_plans_with_group_by_returns_a_count_per_group_and_lists_no_plan() -> None:
    """A grouped question gets the counts the database made, not a list to tally."""
    fake_plan_service = FakePlanService(plan=_approved_plan())
    fake_plan_service.plan_group_counts = [
        PlanGroupCount(group_value="Miami", plan_count=4),
        PlanGroupCount(group_value=None, plan_count=1),
    ]
    find_plans_filter_input = FindPlansFilterInput(group_by="locality")

    result_text = _run(
        session_turn_tools=_session_turn(
            plan=_approved_plan(), fake_plan_service=fake_plan_service
        ),
        tool_name="find_plans",
        tool_input=find_plans_filter_input,
    )

    assert result_text == "5 plans match, grouped by locality: Miami 4; not set 1."
    assert fake_plan_service.group_searches == [(PERSON_ID, find_plans_filter_input)]
    assert fake_plan_service.searches == []


def test_find_plans_is_not_strict_so_its_many_optional_filters_fit_the_api_limits() -> None:
    """The API limits the optional and nullable fields of strict tools across one request.

    The filters are all optional, so the tool is sent without `strict`. The
    arguments are still checked with `FindPlansFilterInput` before the handler runs.
    """
    tool_definitions = build_tool_definitions(
        session_tools=_session_turn(plan=_approved_plan()).session_tools
    )

    find_plans_definition = next(
        tool_definition
        for tool_definition in tool_definitions
        if tool_definition["name"] == "find_plans"
    )
    assert find_plans_definition["strict"] is False

