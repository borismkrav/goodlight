"""Fakes and builders shared by the `PlanService` tests.

The fakes record the call order. They do not open Postgres or call Claude.
`build_plan_service` wires them into a `PlanService`.
"""

from collections.abc import Callable
from datetime import (
    UTC,
    date,
    datetime,
    time,
)
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

from backend.agent.agent_service import AgentService
from backend.bin.db_service import DbService
from backend.place.place_resolution_service import (
    PlaceNameIsAmbiguous,
    PlaceResolutionService,
)
from backend.plan.plan_location_service import PlanLocationService
from backend.plan.plan_service import (
    PlanNotFound,
    PlanService,
)
from backend.plan.shoot_schedule_service import (
    ExtractedShootSchedule,
    ShootScheduleService,
)
from backend.schemas.models import (
    CachedLocality,
    CachedPoi,
    Session,
    SessionMessage,
    ClientClock,
    DeletedPlan,
    LocationOptionCard,
    PlaceMatch,
    Plan,
    RelativeDay,
    ResolvedPlace,
    ShootLocation,
    ShootSchedule,
    ShootScheduleLocationEntry,
    ShootScheduleProposal,
    SunWindow,
    TokenUsage,
)
from backend.schemas.plan_search_models import PlanGroupCount, PlanSearchRow
from backend.user.agent_archetype_service import AgentArchetypeService
from tests.unit.agent_archetype_service_fake import FakeAgentArchetypeService
from tests.unit.stored_function_db_fake import StoredFunctionDbFake


class RecordingPlanLocation:
    """Stand-in for `PlanLocationService` that records each card call."""

    def __init__(
        self, *, call_order: list[str], build_error: Exception | None = None
    ) -> None:
        """Keep the call order.

        Args:
            call_order: Shared list the test reads for call order.
            build_error: When set, `build_location_options` raises this after
                recording the call, as a failed card search would.
        """
        self._call_order = call_order
        self._build_error = build_error
        self.approved_location_option_ids: list[str] = []
        self.cards: list[LocationOptionCard] = []
        self.user_messages: list[str] = []
        self.build_steerings: list[str | None] = []
        self.cached_photo_plan_ids: list[UUID] = []

    def cache_hero_photos(self, *, plan) -> None:
        """Record which plan the hero photos were stored for.

        Not added to the call order, so tests that check the order of
        writes do not see it.

        Args:
            plan: The plan whose photos would be looked up.
        """
        self.cached_photo_plan_ids.append(plan.plan_id)

    def build_location_options(self, *, plan, session, user_steering: str | None = None) -> list:
        """Record the location search call and the user's words for it.

        Args:
            plan: Unused. The plan whose schedule is complete.
            session: Unused in the fake.
            user_steering: The user's words for the search, recorded in
                `build_steerings` so a test can check they reached the search.

        Returns:
            An empty card list. The real service fills cards.
        """
        del plan, session
        self.build_steerings.append(user_steering)
        self._call_order.append("build_location_options")
        if self._build_error is not None:
            raise self._build_error
        return []

    def require_card_open_for_approval(
        self, *, plan, session_id: UUID, location_option_id: str
    ) -> None:
        """Record the check and accept every card.

        Args:
            plan: Unused. The plan that owns the card.
            session_id: Unused. The session the user approved in.
            location_option_id: The card the user approved.
        """
        del plan, session_id
        self._call_order.append("require_card_open_for_approval")
        self.approved_location_option_ids.append(location_option_id)

    def list_location_cards(self, *, plan, session_id: UUID) -> list:
        """Return the cards the test set, or none.

        Args:
            plan: Unused.
            session_id: Unused. Every session gets the same cards.
        """
        del plan, session_id
        self._call_order.append("list_location_cards")
        return self.cards

    def revise_location_options(self, *, plan, session, user_message: str) -> list:
        """Record a card revision and leave the stored schedule on the plan.

        Args:
            plan: Unused. The plan whose cards are being replaced.
            session: Unused in the fake.
            user_message: The sentence that steers the next cards.

        Returns:
            An empty card list.
        """
        del plan, session
        self._call_order.append("revise_location_options")
        self.user_messages.append(user_message)
        return []


PERSON_ID = UUID("00000000-0000-0000-0000-000000000001")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
NEWER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
OLDER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a3")
MISSING_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a4")
SHOOT_SCHEDULE_ID = UUID("00000000-0000-0000-0000-0000000000b1")
SHOOT_SCHEDULE_LOCATION_ID = UUID("00000000-0000-0000-0000-0000000000d1")
PROPOSED_SHOOT_SCHEDULE_ID = UUID("00000000-0000-0000-0000-0000000000f1")
SHOOT_LOCATION_ID = UUID("00000000-0000-0000-0000-0000000000e1")
# The `caches.poi` row of the place the fake approved card shows. `RecordingDb`
# joins a stored shoot location to it, as the view `planner.shoot_locations` does.
VIZCAYA_POI = CachedPoi(
    poi_id="poi-vizcaya",
    poi_name="Vizcaya",
    locality_id="city-1",
    latitude=25.74,
    longitude=-80.21,
    provider="nominatim",
    retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
    photo_url="https://example.test/vizcaya.jpg",
)
SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c1")
OTHER_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c2")
SCOUT_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c3")
FIXED_NOW = datetime(year=2026, month=10, day=7, hour=15, tzinfo=UTC)
RESOLVED_TOMORROW = date(year=2026, month=10, day=8)


class RecordingClaude:
    """Stand-in for `AgentService` that records the plan's session turns.

    The plan service reloads the session, appends turns, and reads the stored
    turns and token totals through this class. The fake
    records the text of each appended turn so a test can check what Claude
    was told, and returns the `messages` and `token_usage` a test sets.
    """

    def __init__(self, *, call_order: list[str]) -> None:
        """Start with no recorded turns.

        Args:
            call_order: Shared list the test reads to see where the
                session calls fall among the database and model calls.
        """
        self._call_order = call_order
        self.recorded_messages: list[str] = []
        self.recorded_message_kinds: list[str] = []
        self.recorded_message_payloads: list[dict[str, object] | None] = []
        self.messages: list[SessionMessage] = []
        self.token_usage = TokenUsage(
            input_tokens=0,
            output_tokens=0,
            cost_usd=Decimal(0),
        )

    def list_messages(
        self, *, session_id: UUID, only_visible_to_user: bool
    ) -> list[SessionMessage]:
        """Return the turns the test stored for a session.

        `PlanService.get_plan_session` reads this list.

        Args:
            session_id: Unused because this fake holds one session.
            only_visible_to_user: Unused because the stored turns are all visible.

        Returns:
            The turns set on `messages`, oldest first.
        """
        del session_id, only_visible_to_user
        self._call_order.append("list_messages")
        return self.messages

    def get_session_token_usage(self, *, session_id: UUID) -> TokenUsage:
        """Return the token totals the test stored for this session.

        `planner.get_session_token_usage` adds the counts and the cost each row
        stored when it was saved. This fake returns `token_usage` so the test can
        check that those totals reach the session payload.

        Args:
            session_id: Unused because this fake holds one session.

        Returns:
            The totals set on `token_usage`.
        """
        del session_id
        self._call_order.append("get_session_token_usage")
        return self.token_usage

    def reload_session(self, *, session_id: UUID) -> SimpleNamespace:
        """Return the reloaded session for a stored session.

        Args:
            session_id: The session whose turns would be loaded.

        Returns:
            An object that carries that same session id and an empty `messages` list.
        """
        self._call_order.append("reload_session")
        return SimpleNamespace(session_id=session_id, messages=[])

    def append_message(
        self,
        *,
        session: SimpleNamespace,
        role: str,
        content: str | list[dict[str, object]],
        is_visible_to_user: bool,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        agent_model_id: str | None = None,
        message_kind: str = "text",
        message_payload: dict[str, object] | None = None,
    ) -> None:
        """Record the text of one appended turn, and add the turn to the session.

        The turn is added to `session.messages` as `AgentService.append_message`
        does, because `ShootScheduleService` reads the last turn to decide
        whether the question call needs a hidden user turn first.

        Args:
            session: The session whose `messages` list receives the turn.
            role: `user` for a reply or a tool result, `assistant` for the
                sentence above the location cards.
            content: A string, or one `tool_result` block whose `content` is the text.
            is_visible_to_user: Unused. The test only checks the text.
            input_tokens: Unused. These turns are not model calls.
            output_tokens: Unused. These turns are not model calls.
            agent_model_id: Unused. These turns are not model calls.
            message_kind: The kind stored with the turn, recorded in `recorded_message_kinds`.
            message_payload: The payload stored with the turn, recorded in `recorded_message_payloads`.
        """
        del is_visible_to_user
        del input_tokens, output_tokens, agent_model_id
        session.messages.append({"role": role, "content": content})
        self._call_order.append("append_message")
        self.recorded_message_kinds.append(message_kind)
        self.recorded_message_payloads.append(message_payload)
        if isinstance(content, str):
            self.recorded_messages.append(content)
            return
        tool_result_block = content[0]
        self.recorded_messages.append(str(tool_result_block["content"]))

    def append_tool_result(
        self, *, session: SimpleNamespace, tool_use_id: str, text: str
    ) -> None:
        """Record the text of one tool result turn, and add the turn to the session.

        Args:
            session: The session whose `messages` list receives the turn, as
                `AgentService.append_tool_result` adds it.
            tool_use_id: Unused. The test only checks the text.
            text: The result text Claude would read.
        """
        session.messages.append(
            {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": tool_use_id, "content": text}],
            }
        )
        self._call_order.append("append_message")
        self.recorded_messages.append(text)


class RecordingShootSchedule(ShootScheduleService):
    """`ShootScheduleService` subclass that records extraction and still runs `collect_shoot_schedule`.

    `extract_schedule` and `ask_for_missing_schedule` are scripted so the test
    never calls Claude. `collect_shoot_schedule` is the real method, so place
    resolution, the date, and the next plan status stay the ones
    `ShootScheduleService` uses. The collaborators for that method are attached
    by `_plan_service` after this object is built.
    """

    def __init__(
        self,
        *,
        call_order: list[str],
        extract_error: Exception | None = None,
        scripted_schedules: list[ShootSchedule] | None = None,
        scripted_plan_name: str | None = None,
    ) -> None:
        """Start with no recorded sentences.

        The parent constructor is called with stand-ins. `_plan_service` then
        attaches the session, place, and clock collaborators this test actually
        uses, before `create_plan` runs `collect_shoot_schedule`.

        Args:
            call_order: Shared list the test reads to see insert and extract
                order.
            extract_error: When set, `extract_schedule` raises this after
                recording the call.
            scripted_schedules: Schedule returned by each `extract_schedule` call, in
                order. When omitted, every call returns a complete Lisbon
                shoot.
            scripted_plan_name: Title returned when the plan service
                asks for one. None leaves the row `Untitled`.
        """
        super().__init__(
            agent_service=cast(AgentService, object()),
            place_resolution_service=cast(PlaceResolutionService, object()),
            agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
        )
        self._call_order = call_order
        self._extract_error = extract_error
        self._scripted_schedules = list(scripted_schedules) if scripted_schedules else None
        self._scripted_plan_name = scripted_plan_name
        self.user_requests: list[str] = []
        self.sessions: list[SimpleNamespace] = []
        self.requested_plan_name: list[bool] = []
        self.client_clocks: list[ClientClock | None] = []
        self.recorded_schedules: list[ShootSchedule | None] = []

    def attach_collect_collaborators(
        self,
        *,
        agent_service: AgentService,
        place_resolution_service: PlaceResolutionService,
        clock: Callable[[], datetime],
    ) -> None:
        """Store the collaborators `collect_shoot_schedule` reads.

        The test builds this fake before the other fakes exist. Attaching
        here lets `collect_shoot_schedule` resolve the place and the date
        with the test fakes, which the `ShootScheduleService` constructor did
        not receive.

        Args:
            agent_service: Records the tool result text.
            place_resolution_service: The place fake for this test.
            clock: Returns the pinned instant `resolve_shoot_date` uses.
        """
        self._agent_service = agent_service
        self._place_resolution_service = place_resolution_service
        self._clock = clock

    def extract_schedule(
        self,
        *,
        session: SimpleNamespace,
        user_request: str,
        request_plan_name: bool = False,
        client_clock: ClientClock | None = None,
        recorded_schedule: ShootSchedule | None = None,
    ) -> ExtractedShootSchedule:
        """Record the sentence, then return scripted schedule or raise `extract_error`.

        The plan service must already have stored the request. This
        method appends "extract_schedule" so the test can see that it follows
        the insert. The tool id is fixed because the fake does not call Claude.

        Args:
            session: The session the plan service opened for this plan.
            user_request: The shoot request the plan service passed in.
            request_plan_name: True when the row is still `Untitled`.
            client_clock: The browser clock the plan service passed in.
            recorded_schedule: The schedule stored before this message.

        Returns:
            Schedule for this call, plus a tool id the plan service records.
            The title is included only when one was requested.

        Raises:
            Exception: The error passed to the constructor, when one was set.
        """
        self._call_order.append("extract_schedule")
        self.user_requests.append(user_request)
        self.sessions.append(session)
        self.requested_plan_name.append(request_plan_name)
        self.client_clocks.append(client_clock)
        self.recorded_schedules.append(recorded_schedule)
        if self._extract_error is not None:
            raise self._extract_error
        if self._scripted_schedules:
            shoot_schedule = self._scripted_schedules.pop(0)
        else:
            shoot_schedule = ShootSchedule(
                subject="architecture",
                locality="Lisbon",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="golden_hour",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            )
        plan_name = self._scripted_plan_name if request_plan_name else None
        return ExtractedShootSchedule(
            shoot_schedule=shoot_schedule,
            tool_use_id="tool-1",
            plan_name=plan_name,
        )

    def ask_for_missing_schedule(
        self,
        *,
        session: SimpleNamespace,
        person_id: UUID,
        client_clock: ClientClock | None = None,
    ) -> str:
        """Record the question call and return a fixed question.

        Args:
            session: The session object. Unused beyond keeping the signature.
            client_clock: The visitor's clock. Unused beyond keeping the signature.

        Returns:
            A question the test can find on the returned plan.
        """
        self._call_order.append("ask_for_missing_schedule")
        return "What do you want to photograph?"


def pop_shoot_schedule_from_column_fields(
    *, column_fields: dict[str, object]
) -> ShootSchedule | None:
    """Take the schedule column arguments out of a stored-function call and rebuild the schedule.

    `PlanService` spreads a `ShootSchedule` into one argument per schedule
    column with `build_shoot_schedule_column_arguments`. The real database puts
    them back together in the view `planner.shoot_schedules`. The fakes below
    call this to do the same, so the row they return holds a `ShootSchedule`
    like the real one. The schedule fields are removed from `column_fields`, so
    the arguments left are the ones that are not schedule fields. Like the view,
    it returns None when every schedule field is null.

    Args:
        column_fields: The fake method's keyword arguments. Changed in place.

    Returns:
        The rebuilt schedule, or None when no schedule field was set.
    """
    relative_day_offset_days = column_fields.pop("relative_day_offset_days")
    relative_day_weekday = column_fields.pop("relative_day_weekday")
    relative_day_occurrence = column_fields.pop("relative_day_occurrence")
    relative_day = None
    has_relative_day = (
        relative_day_offset_days is not None
        or relative_day_weekday is not None
        or relative_day_occurrence is not None
    )
    if has_relative_day:
        relative_day = RelativeDay.model_validate(
            {
                "offset_days": relative_day_offset_days,
                "weekday": relative_day_weekday,
                "occurrence": relative_day_occurrence,
            }
        )
    sun_window_event = column_fields.pop("sun_window_event")
    sun_window_start_offset_minutes = column_fields.pop("sun_window_start_offset_minutes")
    sun_window_end_offset_minutes = column_fields.pop("sun_window_end_offset_minutes")
    sun_window_end_offset_from = column_fields.pop("sun_window_end_offset_from")
    sun_window = None
    if sun_window_event is not None:
        sun_window = SunWindow.model_validate(
            {
                "sun_event": sun_window_event,
                "start_offset_minutes": sun_window_start_offset_minutes,
                "end_offset_minutes": sun_window_end_offset_minutes,
                "end_offset_from": sun_window_end_offset_from,
            }
        )
    shoot_schedule = ShootSchedule.model_validate(
        {
            "subject": column_fields.pop("subject"),
            "place_name": column_fields.pop("place_name"),
            "neighborhood": column_fields.pop("neighborhood"),
            "sublocality": column_fields.pop("sublocality"),
            "locality": column_fields.pop("locality"),
            "administrative_area_level_1": column_fields.pop(
                "administrative_area_level_1"
            ),
            "country": column_fields.pop("country"),
            "shoot_date": column_fields.pop("shoot_date"),
            "relative_day": relative_day,
            "window_start_local": column_fields.pop("window_start_local"),
            "window_end_local": column_fields.pop("window_end_local"),
            "time_of_day": column_fields.pop("time_of_day"),
            "sun_window": sun_window,
        }
    )
    if shoot_schedule == ShootSchedule():
        return None
    return shoot_schedule


class RecordingDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that answers the `planner` plan-row stored functions.

    Each method is named after the stored function it answers and records
    its name on the shared call order.
    """

    def __init__(self, *, call_order: list[str]) -> None:
        """Start with no recorded writes.

        Args:
            call_order: Shared list the test reads to see call order.
        """
        self._call_order = call_order
        self.inserted_requests: list[str] = []
        self.inserted_session_ids: list[UUID | None] = []
        self.inserted_plans: list[Plan] = []
        self.updated_plans: list[Plan] = []
        self.renamed_plans: list[Plan] = []
        self.inserted_shoot_locations: list[ShootLocation] = []
        self.approved_location_option_ids: list[str] = []
        self.card_changed_before_approval = False
        self.stored_pois: dict[str, CachedPoi] = {VIZCAYA_POI.poi_id: VIZCAYA_POI}
        self.inserted_sessions: list[Session] = []
        self.inserted_proposals: list[ShootScheduleProposal] = []
        self.approvable_proposed_shoot_schedule_ids: set[UUID] = set()
        self.approved_proposed_shoot_schedule_ids: list[UUID] = []
        self.confirmed_schedule_edits: list[Plan] = []
        self.plan_after_approval: Plan | None = None
        self.history_entries: list[ShootScheduleLocationEntry] = []
        self.restorable_pairing_ids: set[UUID] = set()
        self.restored_pairing_ids: list[UUID] = []
        self.deleted_plan_ids: list[UUID] = []
        self.archived_plans: list[Plan] = []
        self.photo_mode_plans: list[Plan] = []
        self.ripple_shot_plans: list[Plan] = []
        self.description_plans: list[Plan] = []
        self.plans_to_list: list[Plan] = []
        self.plan_search_rows: list[PlanSearchRow] = []
        self.plan_group_counts: list[PlanGroupCount] = []
        self.find_plans_arguments: list[dict[str, object]] = []
        self.list_plan_counts_by_group_arguments: list[dict[str, object]] = []
        self.scout_session_exists = True
        self.archived_session_ids: set[UUID] = set()

    def list_plan_sessions(self, plan_ids: list[UUID]) -> list[Session]:
        """Return the plan's first session, and a second session when it exists.

        `planner.insert_plan` creates a plan's first session, so every stored plan
        has one. A test that needs a plan with only that session sets
        `scout_session_exists` to False. A test that needs an archived session adds
        its id to `archived_session_ids`. The call is not added to `call_order`,
        because the tests that check the order of writes do not care how plans
        are loaded.

        Args:
            plan_ids: The plans whose sessions are read.

        Returns:
            The sessions of each plan id, oldest first.
        """
        sessions: list[Session] = []
        for plan_id in plan_ids:
            sessions.append(
                Session(
                    session_id=SESSION_ID,
                    person_id=PERSON_ID,
                    plan_id=plan_id,
                    session_name="Shoot Schedule",
                    is_archived=SESSION_ID in self.archived_session_ids,
                    created_at=datetime(year=2026, month=10, day=1, tzinfo=UTC),
                )
            )
            if self.scout_session_exists:
                sessions.append(
                    Session(
                        session_id=SCOUT_SESSION_ID,
                        person_id=PERSON_ID,
                        plan_id=plan_id,
                        session_name="Scout Locations",
                        is_archived=SCOUT_SESSION_ID in self.archived_session_ids,
                        created_at=datetime(
                            year=2026, month=10, day=2, tzinfo=UTC
                        ),
                    )
                )
        return sessions

    def insert_plan_session(
        self,
        *,
        plan_id: UUID,
        session_name: str,
        created_at: datetime,
    ) -> Session:
        """Record a session insert and return the row built from its arguments.

        Args:
            plan_id: The plan the session belongs to.
            session_name: The name the service sent.
            created_at: The insert time the service sent.

        Returns:
            The new session, with the fixed `SCOUT_SESSION_ID`.
        """
        self._call_order.append("insert_plan_session")
        inserted_session = Session(
            session_id=SCOUT_SESSION_ID,
            person_id=PERSON_ID,
            plan_id=plan_id,
            session_name=session_name,
            created_at=created_at,
        )
        self.inserted_sessions.append(inserted_session)
        return inserted_session

    def update_session_name(self, *, session_id: UUID, session_name: str) -> Session:
        """Record a rename and return the session with that name.

        Args:
            session_id: The session whose name changes.
            session_name: The name to store.

        Returns:
            The stored session with the new name.
        """
        self._call_order.append("update_session_name")
        return Session(
            session_id=session_id,
            person_id=PERSON_ID,
            plan_id=PLAN_ID,
            session_name=session_name,
            created_at=datetime(year=2026, month=10, day=1, tzinfo=UTC),
        )

    def list_plans(self, person_id: UUID) -> list[Plan]:
        """Return the rows the test stored for one person's plans screen.

        The screen lists one person's `planner.plan` rows. This fake holds
        the list so the test can check `PlanService.list_plans` returns
        it. Order is the order the test put on `plans_to_list`, which is
        the order `planner.list_plans` would return.

        Args:
            person_id: The person whose plans are listed. Only their rows
                are returned.

        Returns:
            The stored plans that belong to that person.
        """
        self._call_order.append("list_plans")
        return [plan for plan in self.plans_to_list if plan.person_id == person_id]

    def find_plans(self, **arguments: object) -> list[PlanSearchRow]:
        """Record the arguments of a `planner.find_plans` call and return the rows the test set.

        Postgres does the filtering in the real function, so this fake does
        not filter. A test sets `plan_search_rows` to what the function would
        return and checks `find_plans_arguments` for what the service sent.

        Args:
            **arguments: The stored function's arguments, without the leading `_`.

        Returns:
            The rows in `plan_search_rows`.
        """
        self._call_order.append("find_plans")
        self.find_plans_arguments.append(arguments)
        return self.plan_search_rows

    def list_plan_counts_by_group(self, **arguments: object) -> list[PlanGroupCount]:
        """Record the arguments of a `planner.list_plan_counts_by_group` call and return the groups the test set.

        Args:
            **arguments: The stored function's arguments, without the leading `_`.

        Returns:
            The groups in `plan_group_counts`.
        """
        self._call_order.append("list_plan_counts_by_group")
        self.list_plan_counts_by_group_arguments.append(arguments)
        return self.plan_group_counts

    def insert_plan(self, **plan_columns: object) -> Plan:
        """Record a plan insert and return the row `planner.insert_plan` would return.

        The real function lets Postgres generate every id and starts the plan
        at the `shoot_schedule` stage, with a `started` schedule and a current
        pairing that has no location. This fake gives the row the fixed ids
        and the same starting state.

        Args:
            **plan_columns: The arguments `planner.insert_plan` takes:
                `person_id`, `created_at`, `user_request`, and `session_id`.

        Returns:
            The stored row.
        """
        self.inserted_session_ids.append(cast(UUID | None, plan_columns.pop("session_id")))
        plan = build_stored_plan(**plan_columns)
        self._call_order.append("insert_plan")
        self.inserted_requests.append(plan.user_request)
        self.inserted_plans.append(plan)
        return plan

    def update_plan(self, **plan_columns: object) -> Plan:
        """Record one update and return the stored row with those columns replaced.

        `planner.update_plan` does not take `created_at`, `user_request`, or
        `person_id`, so they come from the row stored earlier. The schedule
        column arguments are put back together into `shoot_schedule`, as the
        view `planner.shoot_schedules` does. The returned row has no
        `follow_up_question`, because that is not a column. `shoot_location_id` is looked up among the locations stored
        by `approve_shoot_location` and the one already on the stored row, so
        the returned row carries the location the way the joined view does.

        Args:
            **plan_columns: One argument per column `planner.update_plan` writes.

        Returns:
            The stored row after the update.
        """
        self._call_order.append("update_plan")
        stored_plan = self.get_plan(plan_id=cast(UUID, plan_columns["plan_id"]))
        self._call_order.pop()
        incoming_plan_name = cast(str, plan_columns.pop("plan_name"))
        # `planner.update_plan` writes the title only while the stored title
        # is still `Untitled`. A title the person already set stays.
        if stored_plan.plan_name != "Untitled":
            plan_columns["plan_name"] = stored_plan.plan_name
        else:
            plan_columns["plan_name"] = incoming_plan_name
        shoot_schedule = pop_shoot_schedule_from_column_fields(
            column_fields=plan_columns
        )
        shoot_location_id = plan_columns.pop("shoot_location_id", None)
        stored_shoot_location = None
        known_locations = [*self.inserted_shoot_locations]
        if stored_plan.shoot_location is not None:
            known_locations.append(stored_plan.shoot_location)
        for known_location in known_locations:
            if known_location.shoot_location_id == shoot_location_id:
                stored_shoot_location = known_location
        updated_plan = Plan.model_validate(
            {
                **stored_plan.model_dump(),
                **plan_columns,
                "shoot_schedule": shoot_schedule,
                "shoot_location": stored_shoot_location,
                "follow_up_question": None,
            }
        )
        self.updated_plans.append(updated_plan)
        return updated_plan

    def approve_location_option(
        self, *, plan_id: UUID, location_option_id: str, approved_at: datetime
    ) -> Plan | None:
        """Approve the card and store its place, as `planner.approve_location_option` does.

        Every card in these tests points at `VIZCAYA_POI` with the label
        `Gardens`, as a city plan's card does. When `card_changed_before_approval`
        is set, no row comes back, as when another tab approved first.

        Args:
            plan_id: The plan that owns the card.
            location_option_id: The card the user approved.
            approved_at: The approval time.

        Returns:
            The plan with its new location, or None when the card changed.
        """
        self._call_order.append("approve_location_option")
        if self.card_changed_before_approval:
            return None
        self.approved_location_option_ids.append(location_option_id)
        return self.approve_shoot_location(
            plan_id=plan_id,
            poi_id=VIZCAYA_POI.poi_id,
            label="Gardens",
            approved_at=approved_at,
        )

    def approve_shoot_location(
        self, *, plan_id: UUID, poi_id: str, label: str | None, approved_at: datetime
    ) -> Plan:
        """Store the location and return the plan as `planner.approve_shoot_location` would.

        The real function lets Postgres generate `shoot_location_id`; this
        fake gives the row the fixed `SHOOT_LOCATION_ID`. The name,
        coordinates, and photo are read from `stored_pois`, as
        `planner.shoot_locations` reads `caches.poi`. The plan is `approved`
        with the stored location set and stamped with the approval time. The
        real function also adds a pairing when the old one already had a
        location, which the fake does not need to show.

        Args:
            plan_id: The plan whose location is approved.
            poi_id: The place's `caches.poi` row.
            label: The card's tag, or None for a landmark.
            approved_at: The approval time.

        Returns:
            The plan with its new location.
        """
        self._call_order.append("approve_shoot_location")
        stored_plan = self.get_plan(plan_id=plan_id)
        self._call_order.pop()
        location_place = self.stored_pois[poi_id]
        approved_location = ShootLocation(
            shoot_location_id=SHOOT_LOCATION_ID,
            plan_id=plan_id,
            poi_id=poi_id,
            label=label,
            created_at=approved_at,
            location_name=location_place.poi_name,
            latitude=location_place.latitude,
            longitude=location_place.longitude,
            photo_url=location_place.photo_url,
        )
        self.inserted_shoot_locations.append(approved_location)
        approved_plan = stored_plan.model_copy(
            update={
                "plan_status": "approved",
                "shoot_location": approved_location,
                "location_approved_at": approved_at,
            }
        )
        self.updated_plans.append(approved_plan)
        return approved_plan

    def restore_shoot_schedule_location(
        self, *, plan_id: UUID, shoot_schedule_location_id: UUID
    ) -> Plan | None:
        """Return the stored plan when the pairing can be restored, otherwise None.

        The real function only restores an earlier pairing of this plan whose
        schedule is confirmed. A test lists the ids that qualify in
        `restorable_pairing_ids`.

        Args:
            plan_id: The plan whose history the pairing is in.
            shoot_schedule_location_id: The pairing to bring back.

        Returns:
            The stored plan, or None when the pairing cannot be restored.
        """
        self._call_order.append("restore_shoot_schedule_location")
        if shoot_schedule_location_id not in self.restorable_pairing_ids:
            return None
        self.restored_pairing_ids.append(shoot_schedule_location_id)
        stored_plan = self.get_plan(plan_id=plan_id)
        self._call_order.pop()
        return stored_plan

    def list_shoot_schedule_locations(
        self, *, plan_id: UUID
    ) -> list[ShootScheduleLocationEntry]:
        """Return the history entries the test stored for the plan.

        Args:
            plan_id: The plan whose history is read. Only its entries return.
        """
        self._call_order.append("list_shoot_schedule_locations")
        return [entry for entry in self.history_entries if entry.plan_id == plan_id]

    def insert_shoot_schedule_proposal(
        self,
        *,
        plan_id: UUID,
        proposed_in_session_id: UUID,
        locality_id: str,
        poi_id: str | None,
        created_at: datetime,
        **schedule_column_fields: object,
    ) -> ShootScheduleProposal:
        """Record a proposal insert and return the `proposed` row built from its arguments.

        The real function inserts a `planner.shoot_schedule` row with status
        `proposed` and lets Postgres generate its id. This fake gives the row
        `PROPOSED_SHOOT_SCHEDULE_ID` and rebuilds the schedule from the column
        arguments, as the view `planner.shoot_schedules` does.

        Args:
            plan_id: The plan the proposed version belongs to. Unused, because
                the returned row does not carry it.
            proposed_in_session_id: The session the proposal card appears in.
            locality_id: The cached city of that schedule.
            poi_id: The cached landmark, or None.
            created_at: The insert time the service sent.
            **schedule_column_fields: One argument per schedule column.

        Returns:
            The stored proposal, `proposed`.
        """
        del plan_id
        self._call_order.append("insert_shoot_schedule_proposal")
        inserted_proposal = ShootScheduleProposal(
            shoot_schedule_id=PROPOSED_SHOOT_SCHEDULE_ID,
            proposed_in_session_id=proposed_in_session_id,
            shoot_schedule=cast(
                ShootSchedule,
                pop_shoot_schedule_from_column_fields(
                    column_fields=schedule_column_fields
                ),
            ),
            locality_id=locality_id,
            poi_id=poi_id,
            shoot_schedule_status="proposed",
            created_at=created_at,
        )
        self.inserted_proposals.append(inserted_proposal)
        return inserted_proposal

    def list_shoot_schedule_proposals(
        self, *, session_id: UUID
    ) -> list[ShootScheduleProposal]:
        """Return the proposals stored for one session.

        Args:
            session_id: The session whose proposals are read.
        """
        self._call_order.append("list_shoot_schedule_proposals")
        return [
            inserted_proposal
            for inserted_proposal in self.inserted_proposals
            if inserted_proposal.proposed_in_session_id == session_id
        ]

    def approve_shoot_schedule_proposal(
        self,
        *,
        plan_id: UUID,
        proposed_shoot_schedule_id: UUID,
        approved_at: datetime,
    ) -> Plan | None:
        """Return the plan after the approval, or None when the version cannot be approved.

        The real function changes the proposed schedule version to `confirmed`
        and makes it the plan's current one, then returns the plan. A test lists
        the ids that qualify in `approvable_proposed_shoot_schedule_ids` and sets
        `plan_after_approval` to the plan the function should return.

        Args:
            plan_id: The plan whose schedule changes.
            proposed_shoot_schedule_id: The proposed version the user approved.
            approved_at: Unused. The real function stamps the rows with it.

        Returns:
            The plan after approval, or None when the version is not approvable.
        """
        del approved_at
        self._call_order.append("approve_shoot_schedule_proposal")
        if proposed_shoot_schedule_id not in self.approvable_proposed_shoot_schedule_ids:
            return None
        self.approved_proposed_shoot_schedule_ids.append(proposed_shoot_schedule_id)
        stored_plan = self.get_plan(plan_id=plan_id)
        self._call_order.pop()
        approved_plan = self.plan_after_approval or stored_plan
        self.updated_plans.append(approved_plan)
        return approved_plan

    def insert_confirmed_shoot_schedule(
        self,
        *,
        plan_id: UUID,
        locality_id: str,
        poi_id: str | None,
        confirmed_at: datetime,
        **schedule_column_fields: object,
    ) -> Plan:
        """Record a direct schedule edit and return the plan with that schedule.

        The real function inserts a `confirmed` schedule version and makes it the
        plan's current one, keeping the approved location when the place did not
        change. This fake rebuilds the schedule from the column arguments, as the
        view `planner.shoot_schedules` does, and puts it on the stored plan row,
        which keeps its stage and its location like the real function does for a
        change of subject, date, or time.

        Args:
            plan_id: The plan whose schedule changes.
            locality_id: The cached city of the new schedule.
            poi_id: The cached landmark, or None.
            confirmed_at: Unused. The real function stamps the rows with it.
            **schedule_column_fields: One argument per schedule column.

        Returns:
            The stored plan with the new schedule, which is also recorded in
            `confirmed_schedule_edits` and replaces the plan in `inserted_plans`.
        """
        del confirmed_at
        self._call_order.append("insert_confirmed_shoot_schedule")
        stored_plan = self.get_plan(plan_id=plan_id)
        self._call_order.pop()
        edited_plan = stored_plan.model_copy(
            update={
                "shoot_schedule": pop_shoot_schedule_from_column_fields(
                    column_fields=schedule_column_fields
                ),
                "locality_id": locality_id,
                "poi_id": poi_id,
            }
        )
        self.confirmed_schedule_edits.append(edited_plan)
        # The database now holds the edited plan, so a later read of it returns the edit.
        self.inserted_plans = [
            edited_plan if inserted_plan.plan_id == plan_id else inserted_plan
            for inserted_plan in self.inserted_plans
        ]
        return edited_plan

    def update_plan_name(self, *, plan_id: UUID, plan_name: str) -> Plan:
        """Record a title change and return the row with that title.

        A missing id raises `PlanNotFound`, matching `PlanService`. The
        other columns stay as they were on the stored row, so a test can
        see that a rename does not rewrite the plan.

        Args:
            plan_id: The id whose title is changing.
            plan_name: The title to store.

        Returns:
            The stored row with `plan_name` replaced.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("update_plan_name")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
        ]
        for stored_plan in stored_plans:
            if stored_plan.plan_id == plan_id:
                renamed_plan = stored_plan.model_copy(
                    update={"plan_name": plan_name}
                )
                self.renamed_plans.append(renamed_plan)
                return renamed_plan
        raise PlanNotFound

    def delete_plan(self, *, plan_id: UUID) -> DeletedPlan:
        """Record a plan delete and return the deleted plan's id, as `planner.delete_plan` does.

        A missing id raises `PlanNotFound`, matching `PlanService`. The fake
        does not remove cache rows, because the real delete leaves
        `caches.locality` and `caches.poi` in place.

        Args:
            plan_id: The id the caller asked to delete.

        Returns:
            The id of the plan that was deleted.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("delete_plan")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
            *self.renamed_plans,
        ]
        for stored_plan in stored_plans:
            if stored_plan.plan_id == plan_id:
                self.deleted_plan_ids.append(plan_id)
                return DeletedPlan(plan_id=stored_plan.plan_id)
        raise PlanNotFound

    def set_plan_archived(self, *, plan_id: UUID, is_archived: bool) -> Plan:
        """Record an archive change and return the row with that flag.

        A missing id raises `PlanNotFound`, matching `PlanService`.

        Args:
            plan_id: The id whose archive flag is changing.
            is_archived: The flag to store.

        Returns:
            The stored row with `is_archived` replaced.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("set_plan_archived")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
            *self.renamed_plans,
        ]
        for stored_plan in stored_plans:
            if stored_plan.plan_id == plan_id:
                archived_plan = stored_plan.model_copy(
                    update={"is_archived": is_archived}
                )
                self.archived_plans.append(archived_plan)
                return archived_plan
        raise PlanNotFound

    def set_plan_photo_display_mode(
        self, *, plan_id: UUID, photo_display_mode: str
    ) -> Plan:
        """Record a hero photo toggle change and return the row with that mode.

        A missing id raises `PlanNotFound`, matching `PlanService`.

        Args:
            plan_id: The id whose toggle changed.
            photo_display_mode: `city`, `location`, `custom`, or `default`.

        Returns:
            The stored row with `photo_display_mode` replaced.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("set_plan_photo_display_mode")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
        ]
        for stored_plan in reversed(stored_plans):
            if stored_plan.plan_id == plan_id:
                moded_plan = stored_plan.model_copy(
                    update={"photo_display_mode": photo_display_mode}
                )
                self.photo_mode_plans.append(moded_plan)
                return moded_plan
        raise PlanNotFound

    def set_plan_ripple_shots(self, *, plan_id: UUID, ripple_shots: bool) -> Plan:
        """Record a Ripple shots switch change and return the row with that value.

        A missing id raises `PlanNotFound`, matching `PlanService`.

        Args:
            plan_id: The id whose switch changed.
            ripple_shots: True to shift later shots automatically, false to ask.

        Returns:
            The stored row with `ripple_shots` replaced.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("set_plan_ripple_shots")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
        ]
        for stored_plan in reversed(stored_plans):
            if stored_plan.plan_id == plan_id:
                rippling_plan = stored_plan.model_copy(
                    update={"ripple_shots": ripple_shots}
                )
                self.ripple_shot_plans.append(rippling_plan)
                return rippling_plan
        raise PlanNotFound

    def set_plan_description(
        self,
        *,
        plan_id: UUID,
        base_description_revision: int,
        description_json: dict[str, Any] | None,
        description_text: str,
    ) -> Plan | None:
        """Record a description save and return the row with that description.

        A missing id raises `PlanNotFound`, matching `PlanService`. A save whose
        base revision is not the row's revision returns None, as the stored
        function does when another tab saved first.

        Args:
            plan_id: The id whose description was saved.
            base_description_revision: The revision the editor opened.
            description_json: The editor state, or None when the description
                was removed. The fake database unwraps Postgres's JSON wrapper
                before it calls this method.
            description_text: The description as plain text.

        Returns:
            The stored row with the description fields replaced and the
            revision one higher, or None when the base revision is out of date.

        Raises:
            PlanNotFound: No recorded row has this id.
        """
        self._call_order.append("set_plan_description")
        stored_plans = [
            *self.plans_to_list,
            *self.inserted_plans,
            *self.updated_plans,
        ]
        for stored_plan in reversed(stored_plans):
            if stored_plan.plan_id == plan_id:
                if stored_plan.description_revision != base_description_revision:
                    return None
                described_plan = stored_plan.model_copy(
                    update={
                        "description_json": description_json,
                        "description_text": description_text,
                        "description_revision": base_description_revision + 1,
                    }
                )
                self.updated_plans.append(described_plan)
                self.description_plans.append(described_plan)
                return described_plan
        raise PlanNotFound

    def get_plan_person_id(self, *, plan_id: UUID) -> object:
        """Return the owner of a recorded plan, without loading its sessions.

        A plan id with no recorded row still returns the placeholder owner
        `get_plan` uses, so an ownership check in a test behaves as it did
        when the check loaded the whole plan.

        Args:
            plan_id: The plan the route named.
        """
        stored_plan = self.get_plan(plan_id=plan_id)
        self._call_order.pop()
        return SimpleNamespace(person_id=stored_plan.person_id)

    def get_plan_session_id(self, *, plan_id: UUID, session_id: UUID) -> object | None:
        """Return the session id when it is one of the plan's sessions.

        The sessions are the same ones `list_plan_sessions` would attach, so a
        test that turns the scout session off still rejects that session id.

        Args:
            plan_id: The plan the route named.
            session_id: The session the route named.
        """
        plan_sessions = self.list_plan_sessions(plan_ids=[plan_id])
        for stored_session in plan_sessions:
            if stored_session.session_id == session_id:
                return SimpleNamespace(session_id=session_id)
        return None

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the latest recorded row for this id, or a failed placeholder.

        Args:
            plan_id: The id to look up and to put on the placeholder.

        Returns:
            The newest updated or inserted row with this id. When none was
            recorded, a failed plan with an empty tool trace.
        """
        self._call_order.append("get_plan")
        for stored_plan in reversed(self.updated_plans):
            if stored_plan.plan_id == plan_id:
                return stored_plan
        for stored_plan in reversed(self.inserted_plans):
            if stored_plan.plan_id == plan_id:
                return stored_plan
        return build_stored_plan(
            plan_id=plan_id,
            user_request="stored request",
            plan_status="failed",
            shoot_schedule_status="failed",
            failure_reason="test",
        )


class RecordingPlaceResolution:
    """Stand-in for `PlaceResolutionService` that resolves any named city."""

    def __init__(
        self,
        *,
        unresolved_cities: set[str] | None = None,
        call_order: list[str] | None = None,
        ambiguous_place_names: dict[str, list[str]] | None = None,
    ) -> None:
        """Start with no recorded lookups.

        Args:
            unresolved_cities: City names that return no place. Any other
                named city resolves to Lisbon's cached row.
            call_order: Shared list the test reads for call order. None
                keeps a private list.
            ambiguous_place_names: Neighborhood or locality names that fit
                several places, each with the descriptions `resolve` raises
                `PlaceNameIsAmbiguous` with, unless a state or a country was
                also given.
        """
        self._unresolved_cities = unresolved_cities or set()
        self._ambiguous_place_names = ambiguous_place_names or {}
        self._call_order = call_order if call_order is not None else []
        self.calls: list[tuple[str | None, str | None]] = []
        self.wider_area_calls: list[tuple[str | None, str | None]] = []
        self.stored_picked_places: list[tuple[str, str | None]] = []

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Return the Lisbon city row a later day reply resolves against.

        A reply that names a day and not a place does not call the geocoder.
        The schedule step reads this timezone so it can store a calendar date.
        Any other id is missing.

        Args:
            locality_id: The cached city id on the plan.

        Returns:
            Lisbon when the id is `city-1`, otherwise None.
        """
        self._call_order.append("get_locality")
        if locality_id != "city-1":
            return None
        return CachedLocality(
            locality_id="city-1",
            locality="Lisbon",
            administrative_area_level_1="Lisbon",
            country="Portugal",
            country_code="PT",
            provider="nominatim",
            retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
            latitude=38.72,
            longitude=-9.14,
            timezone_name="Europe/Lisbon",
        )

    def resolve(
        self,
        *,
        place_name: str | None,
        neighborhood: str | None = None,
        sublocality: str | None = None,
        locality: str | None,
        administrative_area_level_1: str | None = None,
        country: str | None = None,
    ) -> ResolvedPlace | None:
        """Record the lookup and return a cached Lisbon place, or nothing.

        Each call is recorded as `(locality, place_name)`, the two levels the
        plan tests name. The state and the country are recorded in
        `wider_area_calls`, so a test can check that they reach the lookup.

        Args:
            place_name: The landmark the plan service passed in.
            neighborhood: The neighborhood the plan service passed in.
            sublocality: The borough the plan service passed in.
            locality: The locality the plan service passed in.
            administrative_area_level_1: The state the plan service passed in.
            country: The country the plan service passed in.

        Returns:
            A resolved Lisbon place, or None when the locality is unresolved
            or no place level was given.

        Raises:
            PlaceNameIsAmbiguous: The neighborhood or locality is in
                `ambiguous_place_names` and no state or country was given.
        """
        self.calls.append((locality, place_name))
        self.wider_area_calls.append((administrative_area_level_1, country))
        names_a_wider_area = administrative_area_level_1 is not None or country is not None
        for named_area in (neighborhood, locality):
            is_ambiguous = named_area in self._ambiguous_place_names
            if is_ambiguous and not names_a_wider_area:
                raise PlaceNameIsAmbiguous(
                    place_descriptions=self._ambiguous_place_names[named_area]
                )
        named_place_levels = [
            place_level
            for place_level in (place_name, neighborhood, sublocality, locality)
            if place_level is not None
        ]
        if not named_place_levels:
            return None
        if locality in self._unresolved_cities:
            return None
        return ResolvedPlace(
            locality_id="city-1",
            poi_id="poi-1" if place_name else None,
            locality=locality or "San Francisco",
            administrative_area_level_1="Lisbon",
            country="Portugal",
            country_code="PT",
            latitude=38.72,
            longitude=-9.14,
            timezone_name="Europe/Lisbon",
        )

    def store_picked_place(self, *, match: PlaceMatch, place_name: str) -> ResolvedPlace | None:
        """Record a picked address and return the place a real store would give back.

        Each call is recorded as `(place_name, locality)` in
        `stored_picked_places`, so a test can check that the picked address
        was stored and no name search ran (`calls` stays empty).

        Args:
            match: The picked suggestion as a geocoder match.
            place_name: The name the landmark is stored under.

        Returns:
            A resolved place in the match's own locality, with a landmark id.
        """
        self.stored_picked_places.append((place_name, match.address.locality))
        return ResolvedPlace(
            locality_id="picked-city",
            poi_id="picked-poi",
            locality=match.address.locality or "",
            sublocality=match.address.sublocality,
            neighborhood=match.address.neighborhood,
            administrative_area_level_1=match.address.administrative_area_level_1,
            country=match.address.country or "",
            country_code=match.address.country_code or "",
            latitude=match.latitude,
            longitude=match.longitude,
            timezone_name="America/New_York",
        )


def build_plan_service(
    *,
    shoot_schedule: RecordingShootSchedule,
    recording_db: RecordingDb,
    recording_claude: RecordingClaude,
    place_resolution: RecordingPlaceResolution | None = None,
    recording_plan_location: RecordingPlanLocation | None = None,
) -> PlanService:
    """Build a plan service whose collaborators are the test fakes.

    The schedule fake inherits `collect_shoot_schedule`. This attaches the
    session, place, and clock collaborators that method reads, then passes the
    fake to `PlanService`. The place fake shares the database fake's call order
    so a test can see where the city read happens.

    Args:
        shoot_schedule: The schedule fake. Extraction is scripted. Collection is real.
        recording_db: The database fake.
        recording_claude: The session fake.
        place_resolution: The place fake. A new one is built when omitted.
        recording_plan_location: The location fake. A new one is built when omitted.

    Returns:
        The plan service under test.
    """
    resolved_place = place_resolution or RecordingPlaceResolution()
    resolved_place._call_order = recording_db._call_order
    shoot_schedule.attach_collect_collaborators(
        agent_service=cast(AgentService, recording_claude),
        place_resolution_service=cast(PlaceResolutionService, resolved_place),
        clock=lambda: FIXED_NOW,
    )
    return PlanService(
        db_service=cast(DbService, recording_db),
        agent_service=cast(AgentService, recording_claude),
        shoot_schedule_service=shoot_schedule,
        plan_location_service=cast(
            PlanLocationService,
            recording_plan_location
            or RecordingPlanLocation(call_order=recording_db._call_order),
        ),
    )



def build_stored_plan(**plan_fields: object) -> Plan:
    """Build a plan the way `planner.plans_with_current_pairing` returns it.

    Every stored plan has a current schedule version and a current pairing,
    so those ids are always set. The defaults are a new plan: the
    `shoot_schedule` stage with a `started` schedule and no location. A test
    passes only the fields it cares about.

    Args:
        **plan_fields: `Plan` fields that replace the defaults.

    Returns:
        The plan.
    """
    default_plan_fields: dict[str, object] = {
        "plan_id": PLAN_ID,
        "person_id": PERSON_ID,
        "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
        "user_request": "stored request",
        "plan_status": "shoot_schedule",
        "shoot_schedule_id": SHOOT_SCHEDULE_ID,
        "shoot_schedule_status": "started",
        "shoot_schedule_location_id": SHOOT_SCHEDULE_LOCATION_ID,
    }
    return Plan.model_validate({**default_plan_fields, **plan_fields})


def plan_at_schedule_collected() -> Plan:
    """Build a stored plan whose schedule is complete and not yet confirmed."""
    return build_stored_plan(
        user_request="Architecture in Lisbon tomorrow",
        plan_status="shoot_schedule",
        shoot_schedule_status="schedule_collected",
        shoot_schedule=ShootSchedule(
            subject="architecture",
            locality="Lisbon",
            shoot_date=RESOLVED_TOMORROW,
            time_of_day="golden_hour",
            window_start_local=time(hour=16),
            window_end_local=time(hour=18),
        ),
        locality_id="city-1",
    )


def build_plan_search_row(**row_fields: object) -> PlanSearchRow:
    """Build a row of `planner.find_plans`, a dated Miami plan with an approved location by default.

    Args:
        **row_fields: `PlanSearchRow` fields that replace the defaults.

    Returns:
        The row.
    """
    default_row_fields: dict[str, object] = {
        "plan_id": UUID(int=101),
        "plan_name": "Miami roofs",
        "plan_status": "approved",
        "shoot_schedule_status": "confirmed",
        "subject": "architecture",
        "shoot_date": date(year=2026, month=11, day=3),
        "window_start_local": time(hour=16),
        "window_end_local": time(hour=18),
        "window_starts_next_day": False,
        "locality": "Miami",
        "country": "United States",
        "is_past": False,
        "is_archived": False,
        "has_approved_location": True,
        "approved_location_name": "Vizcaya",
        "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
        "total_matching_count": 1,
    }
    return PlanSearchRow.model_validate({**default_row_fields, **row_fields})
