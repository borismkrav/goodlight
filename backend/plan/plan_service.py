"""Run one plan from the user's request through approval, and let it change afterwards.

`PlanService` is the API the routes and the command-line runner call, and it
is the only class that writes a plan's rows: `planner.plan`, its schedule
versions, its locations, and the pairings between them. The step services
(`ShootScheduleService`, `PlanLocationService`) return results and never save the
plan. Keeping every plan write here means one file shows when a plan changes.
The HTTP routes only turn a request into one of these calls and map exceptions
to status codes.

Words used below:

- **Stage.** Where the plan is overall: `shoot_schedule` (the user is giving
  the date, time, subject, and city for the first time), `location_scouting`
  (the schedule is confirmed and a location is being picked), `draft_submitted`
  (location cards are ready), `approved`, or `failed`. It is `Plan.plan_status`.
- **Schedule version.** One row of `planner.shoot_schedule`. It has its own
  status (`Plan.shoot_schedule_status`), for example `gathering_schedule` while
  Claude waits for an answer, or `confirmed`. Changing a confirmed schedule adds
  a new version and keeps the old one. Each schedule field is its own column,
  and `build_shoot_schedule_column_arguments` spreads a `ShootSchedule` into
  one stored-function argument per column.
- **Location.** One row of `planner.shoot_location`: a place the user approved
  from the location cards. It points at the place's `caches.poi` row, and the
  view `planner.shoot_locations` joins in the place's name, coordinates, and
  photo.
- **Pairing.** One row of `planner.shoot_schedule_location`: a schedule version
  together with a location (or with no location yet). The plan always has
  exactly one `current` pairing, which is the version the screen shows. Every
  other pairing is `previous` and stays as history.
- **Session.** A session of the plan. Every session is the same kind of
  session: a list of messages that belongs to the plan, and a plan has as many as
  the user opens.
- **Proposal.** A schedule version with status `proposed`: a schedule change
  Claude proposed in a session, waiting for the user to press Approve on its card.
  It is not paired with a location, so the plan does not show it.

How a plan moves:

1. `create_plan` inserts the plan, its first schedule version (`started`), its
   first session, and its first current pairing in one call, then runs the
   schedule step on the user's request. A plan can also start from a session the
   person already had (`SessionService`): `start_plan` then attaches that session as
   the plan's first session, and the schedule step reads the request from the
   session's stored turns.
2. At the `shoot_schedule` stage a message goes to
   `add_schedule_collection_message`, which calls
   `ShootScheduleService.collect_shoot_schedule` to correct the schedule the
   user was asked to confirm. At every later stage `SessionService` runs the
   message through Claude with tools. Those tools call back into this class.
3. When every schedule group is filled, the schedule is `schedule_collected`.
   `confirm_shoot_schedule` marks it `confirmed`. A schedule that names a
   landmark is approved in the same call with that landmark as the location,
   because the user already chose the place, so the plan becomes `approved`.
   Any other plan moves to `location_scouting` and builds nothing.
   `build_location_options` then builds the cards. Approving a card
   (`approve_location_option`) stores a `planner.shoot_location` that points
   at the card's place and sets it on the current pairing.

Changing a plan after it was confirmed:

- A message in a session never changes the plan's stage or its schedule. Claude
  proposes a change (`propose_schedule_change`), which stores a `proposed`
  schedule version, and the session shows a card. Only
  `approve_shoot_schedule_proposal` makes that version `confirmed` and the
  plan's current one. The stage does not go back to `shoot_schedule`.
- The person can also change the subject, the date, or the time on the
  Overview tab. `edit_shoot_schedule` runs the same checks and merge as a
  proposal and stores the result as a `confirmed` version at once, because
  pressing Save is the approval.
- If the approved change moved the city or the named place, the earlier
  location no longer fits, so it is dropped and the plan goes to
  `location_scouting`. If it changed only the date, time, or subject, the
  approved location stays and so does the stage.

Choosing a location works the same way, from any number of sessions:

- A plan can be scouted at any time after its schedule is confirmed, also when
  its schedule names a landmark and that landmark is the approved location.
  The landmark stays the location until the user approves a card.
- Scouting never changes the plan. `build_location_options` stores a set of
  cards in the session it runs in, and a plan that already has an approved
  location keeps it, and its stage, until the user approves a card.
- Each session has its own cards. Every session shares one list of the places the
  plan has shown or rejected for its current city and landmark.
- `approve_location_option` makes the card's place the plan's location. A plan
  that already has one is overwritten, and the earlier location stays in the
  history. Whoever approves last wins.
- `list_shoot_schedule_locations` and `restore_shoot_schedule_location` show the
  history and bring an earlier confirmed version back.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel

from backend.agent.agent_service import (
    AgentSession,
    AgentService,
    SessionNotFound,
    message_text,
)
from backend.base_service import BaseService
from backend.bin.db_service import DbService
from backend.plan.plan_failure_reason import failure_reason_for_step
from backend.plan.plan_location_service import (
    LOCATION_OPTIONS_INTRO,
    LocationOptionRejected,
    PlanLocationService,
)
from backend.plan.shoot_schedule_service import (
    AppliedScheduleChange,
    ShootScheduleCollectionFailed,
    ShootScheduleService,
)
from backend.plan.shoot_window import (
    format_shoot_window_clock_range,
    read_shoot_window,
)
from backend.schemas.models import (
    AddressSuggestion,
    Session,
    SessionDetail,
    SessionMessage,
    ChoiceOffer,
    ClientClock,
    DeletedPlan,
    MessageKind,
    NewSessionScoutOffer,
    PhotoDisplayMode,
    Plan,
    ShootSchedule,
    ShootScheduleChange,
    ShootScheduleLocationEntry,
    ShootScheduleProposal,
)
from backend.schemas.plan_description_models import PlanDescriptionUpdate
from backend.schemas.plan_search_models import (
    MAX_PLANS_IN_ONE_ANSWER,
    FindPlansFilterInput,
    PlanGroupCount,
    PlanSearchResult,
    PlanSearchRow,
)

# The stages where a location card search can run: the schedule is confirmed.
# A plan that already has an approved location can search again, and it stays
# approved while it does.
LOCATION_SEARCH_STAGES = frozenset({"location_scouting", "draft_submitted", "approved"})

# A session the user opens is called this until Claude names it after the first
# exchange. `SessionService` asks for a title only while the name is still this.
NEW_SESSION_NAME = "New Session"

# The refusal when a schedule change names a place the geocoder cannot find.
# Claude and the person on the Overview tab both read it. The session agent
# eval sends the same text, so its case grades the refusal production gives.
PLACE_NOT_FOUND_REFUSAL = (
    "That place was not found. Name the city or place again."
)


class PlanNotFound(Exception):
    """Raised when no `planner.plan` row has the requested id."""


class PlanDescriptionChangedElsewhere(Exception):
    """Raised when a description save started from an older revision.

    Another browser tab or window saved the description after this editor
    opened it, so storing this save would silently erase that newer text. The
    route answers 409, and the screen keeps the person's words.

    Attributes:
        detail: The sentence the 409 carries.
    """

    def __init__(self) -> None:
        """Keep the sentence the route returns as HTTP 409."""
        self.detail = (
            "This description was changed in another tab or window since you "
            "opened it."
        )
        super().__init__(self.detail)


class ReplyRejected(Exception):
    """Raised when a user reply cannot be added to the plan.

    The route returns this as HTTP 409. A plan that is not waiting on a
    follow-up question has nothing for the reply to fill.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the route returns as HTTP 409.

        Args:
            detail: Why this reply cannot be stored.
        """
        self.detail = detail
        super().__init__(detail)


class ScheduleChangeRejected(Exception):
    """Raised when a schedule change cannot be proposed or saved.

    Two callers raise it for the same reasons. The `propose_schedule_change`
    tool turns it into the tool result Claude reads, so Claude can tell the
    user why or ask for a different change. The route
    `PATCH /api/plans/{plan_id}/shoot-schedule` returns it as HTTP 409, so the
    Overview tab can show the reason next to the field the person edited.

    Attributes:
        detail: Why the change cannot be made, in words both Claude and the
            person can read.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the tool result or the HTTP 409 carries.

        Args:
            detail: Why the change cannot be made.
        """
        self.detail = detail
        super().__init__(detail)


def build_shoot_schedule_column_arguments(
    *, shoot_schedule: ShootSchedule | None
) -> dict[str, object]:
    """Spread a schedule into one stored-function argument per schedule column.

    `planner.shoot_schedule` stores each `ShootSchedule` field as its own
    column, so the database can sort by the date and compare clock times.
    `planner.update_plan` and `planner.insert_shoot_schedule_proposal` take one
    argument per column (`_subject` through `_sun_window_end_offset_from`).
    This function is the one place that maps the model onto those arguments,
    so a new schedule field is added here once and both writes get it.
    `relative_day` is a small object, so it becomes the three `_relative_day_`
    arguments, and `sun_window` becomes the four `_sun_window_` arguments the
    same way. A schedule of None, before extraction has stored anything,
    writes every column as null, except `_window_starts_next_day`, which is
    never null and is false.
    The view `planner.shoot_schedules` does the reverse when the schedule is
    read back.

    Args:
        shoot_schedule: The schedule to store, or None when there is none yet.

    Returns:
        The schedule arguments, keyed by stored-function argument name.
    """
    schedule_to_store = shoot_schedule
    if schedule_to_store is None:
        schedule_to_store = ShootSchedule()
    relative_day_offset_days = None
    relative_day_weekday = None
    relative_day_occurrence = None
    if schedule_to_store.relative_day is not None:
        relative_day_offset_days = schedule_to_store.relative_day.offset_days
        relative_day_weekday = schedule_to_store.relative_day.weekday
        relative_day_occurrence = schedule_to_store.relative_day.occurrence
    sun_window_event = None
    sun_window_start_offset_minutes = None
    sun_window_end_offset_minutes = None
    sun_window_end_offset_from = None
    if schedule_to_store.sun_window is not None:
        sun_window_event = schedule_to_store.sun_window.sun_event
        sun_window_start_offset_minutes = (
            schedule_to_store.sun_window.start_offset_minutes
        )
        sun_window_end_offset_minutes = schedule_to_store.sun_window.end_offset_minutes
        sun_window_end_offset_from = schedule_to_store.sun_window.end_offset_from
    return {
        "_subject": schedule_to_store.subject,
        "_place_name": schedule_to_store.place_name,
        "_neighborhood": schedule_to_store.neighborhood,
        "_sublocality": schedule_to_store.sublocality,
        "_locality": schedule_to_store.locality,
        "_administrative_area_level_1": schedule_to_store.administrative_area_level_1,
        "_country": schedule_to_store.country,
        "_shoot_date": schedule_to_store.shoot_date,
        "_relative_day_offset_days": relative_day_offset_days,
        "_relative_day_weekday": relative_day_weekday,
        "_relative_day_occurrence": relative_day_occurrence,
        "_window_start_local": schedule_to_store.window_start_local,
        "_window_end_local": schedule_to_store.window_end_local,
        "_window_starts_next_day": schedule_to_store.window_starts_next_day,
        "_time_of_day": schedule_to_store.time_of_day,
        "_sun_window_event": sun_window_event,
        "_sun_window_start_offset_minutes": sun_window_start_offset_minutes,
        "_sun_window_end_offset_minutes": sun_window_end_offset_minutes,
        "_sun_window_end_offset_from": sun_window_end_offset_from,
    }


def _describe_stated_schedule_values(*, shoot_schedule: ShootSchedule) -> str:
    """List each schedule detail the user stated as `name: value`, joined by semicolons.

    Fields the user never gave are left out, so Claude does not read a
    missing schedule detail as a stated one. The confirmation turn and the
    proposal turn both state their schedule this way.

    Args:
        shoot_schedule: The schedule to describe.

    Returns:
        Text such as `shoot_date: 2026-06-21; locality: Reykjavik`.
    """
    stated_schedule_values = shoot_schedule.model_dump(
        mode="json", exclude_none=True, exclude=shoot_schedule.false_flags_to_leave_out
    )
    schedule_value_descriptions = [
        f"{schedule_field_name}: {schedule_field_value}"
        for schedule_field_name, schedule_field_value in stated_schedule_values.items()
    ]
    return "; ".join(schedule_value_descriptions)


def build_confirmed_schedule_text(*, shoot_schedule: ShootSchedule) -> str:
    """Write the sentence stored as the text of the confirmation turn.

    The session screen draws the turn from its payload, but `content` is what
    Claude reads when the session is replayed, so it must state the confirmed
    schedule in words. Fields the user never gave are left out, so Claude does
    not read a missing schedule detail as a confirmed one.

    Args:
        shoot_schedule: The schedule the user confirmed.

    Returns:
        One sentence that lists each stated schedule detail as `name: value`.
    """
    stated_schedule_text = _describe_stated_schedule_values(shoot_schedule=shoot_schedule)
    return "Shoot schedule confirmed. " + stated_schedule_text


def build_schedule_applied_text(
    *, shoot_schedule: ShootSchedule, location_was_dropped: bool
) -> str:
    """Write the visible sentence that tells the user a schedule change was saved.

    The session shows this turn right after the user presses Approve on a proposal
    or Apply on an option card. It names each detail the schedule states, so the
    user sees what is now saved. A detail the schedule does not state is left
    out. The place lists every level from the landmark out to the locality,
    such as "in Brooklyn Bridge Park, DUMBO, Brooklyn, New York", so a
    borough the user named is shown back to them.

    Args:
        shoot_schedule: The schedule that was just saved.
        location_was_dropped: True when the change removed the approved
            location, so the user has to choose a location again.

    Returns:
        A short confirmation sentence.
    """
    saved_details: list[str] = []
    if shoot_schedule.subject is not None:
        saved_details.append(shoot_schedule.subject)
    place_levels = (
        shoot_schedule.place_name,
        shoot_schedule.neighborhood,
        shoot_schedule.sublocality,
        shoot_schedule.locality,
    )
    place_parts = [
        place_level for place_level in place_levels if place_level is not None
    ]
    if place_parts:
        saved_details.append("in " + ", ".join(place_parts))
    if shoot_schedule.shoot_date is not None:
        saved_details.append(
            f"on {shoot_schedule.shoot_date:%b} {shoot_schedule.shoot_date.day}"
        )
    shoot_window = read_shoot_window(shoot_schedule=shoot_schedule)
    if shoot_window is not None:
        clock_range = format_shoot_window_clock_range(shoot_window=shoot_window)
        saved_details.append(f"from {clock_range}")
    confirmation = "Done. Your shoot schedule is updated"
    if saved_details:
        confirmation += ": " + " ".join(saved_details)
    confirmation += "."
    if location_was_dropped:
        confirmation += (
            " Because the place changed, you will need to choose a location again."
        )
    return confirmation


def build_proposed_schedule_text(*, shoot_schedule: ShootSchedule) -> str:
    """Write the sentence stored as the text of a proposal card's session turn.

    The session screen draws the card from the proposal row, but `content` is what
    Claude reads when the session is replayed, so it must state the proposed
    schedule in words and say that nothing is saved until the user approves.

    Args:
        shoot_schedule: The complete schedule the proposal would save.

    Returns:
        One sentence that lists each stated schedule detail as `name: value`.
    """
    stated_schedule_text = _describe_stated_schedule_values(shoot_schedule=shoot_schedule)
    return (
        "Schedule change proposed, waiting for the user to approve it. "
        "Nothing is saved until they do. " + stated_schedule_text
    )


def clean_session_name(*, session_name: str) -> str:
    """Remove the spaces around a session title and check that it can be stored.

    The user types a title in the session list, which `SessionService` stores, and
    Claude sends one through the `set_session_name` tool of `ToolRegistryService`.
    Both call this, so every session has the same title rules. A blank title would
    leave the session list with a name nobody can read, and a very long one would
    not fit on the screen, so both are refused before anything is written.

    Args:
        session_name: The title as typed or as Claude sent it.

    Returns:
        The title with surrounding spaces removed.

    Raises:
        ValueError: The title is empty after spaces are removed, or longer than
            100 characters.
    """
    stripped_session_name = session_name.strip()
    if not stripped_session_name:
        raise ValueError("session_name is required")
    if len(stripped_session_name) > 100:
        raise ValueError("session_name is too long")
    return stripped_session_name


def _require_plan_accepts_schedule_change(*, plan: Plan) -> None:
    """Refuse a schedule change when the plan is in a state that cannot take one.

    A failed plan is over. A plan with no confirmed schedule has nothing to
    change yet, and its schedule is still collected through the session. A
    plan with a location search running has cards built for the current
    schedule, which a new version would make outdated while they are shown.

    Args:
        plan: The plan loaded by `_load_open_plan`.

    Raises:
        ScheduleChangeRejected: The plan has failed, has no confirmed
            schedule, or has a location search running.
    """
    if plan.plan_status == "failed":
        raise ScheduleChangeRejected(
            detail="The plan has failed, so its schedule cannot change."
        )
    has_confirmed_schedule = (
        plan.plan_status != "shoot_schedule"
        and plan.shoot_schedule_status == "confirmed"
        and plan.shoot_schedule is not None
    )
    if not has_confirmed_schedule:
        raise ScheduleChangeRejected(
            detail="There is no confirmed shoot schedule yet, so there is nothing to change."
        )
    if plan.location_search_in_progress:
        raise ScheduleChangeRejected(
            detail="A location search is running. Wait until it finishes."
        )


class _PlanPersonId(BaseModel):
    """The `person_id` column of one plan, the only field an ownership check reads.

    `planner.get_plan_person_id` returns this instead of a full plan, so a
    route can check the owner without loading sessions or pricing them.
    """

    person_id: UUID


class _PlanSessionId(BaseModel):
    """The `session_id` of one session that belongs to a plan.

    `planner.get_plan_session_id` returns this when the session is one of the
    plan's sessions, and no row when it is not.
    """

    session_id: UUID


class PlanService(BaseService):
    """Own one plan from the user request through approval.

    Callers pass the user request, a plan id, or a plan version. This class
    stores the request, asks `ShootScheduleService` for the schedule, asks
    `PlanLocationService` for location cards once that schedule is complete,
    saves each status change, and applies the approval rule. It does not
    know about HTTP. `AgentService` stores and reloads the session turns.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        agent_service: AgentService,
        shoot_schedule_service: ShootScheduleService,
        plan_location_service: PlanLocationService,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Keep the database, the session service, the two step services, and the clock.

        Args:
            db_service: Runs the `planner.*` stored functions for plan rows.
            agent_service: Reloads the plan's session, and reads its turns and
                token totals.
            shoot_schedule_service: Collects schedule from each user message.
            plan_location_service: Builds and updates location option cards.
            clock: Returns the current instant. Tests pass a fixed one. When
                None, the current time in UTC is used.
        """
        super().__init__(clock=clock)
        self._db_service = db_service
        self._agent_service = agent_service
        self._shoot_schedule_service = shoot_schedule_service
        self._plan_location_service = plan_location_service

    def create_plan(
        self,
        *,
        user_request: str,
        person_id: UUID,
        client_clock: ClientClock | None = None,
    ) -> Plan:
        """Store the request and collect the schedule, stopping at `schedule_collected` when it is complete.

        The plan belongs to the person who started it, so `person_id` is stored
        on the row. The plan insert happens before any model call, so a crash
        during extraction still leaves the request in `planner.plan`. The
        plan's first session is created by the insert and starts with an empty
        message list, because its turns are stored one by one as they happen. A
        complete schedule is not turned into location cards here, because the
        user confirms it first through `confirm_shoot_schedule`.
        `add_user_message` runs the same schedule step for each later message.

        Args:
            user_request: The shoot request in the user's words.
            person_id: The person the plan belongs to.
            client_clock: The visitor's current time and timezone, used to
                turn a named day into a date.

        Returns:
            The stored plan, with its first session on `sessions`.
            `follow_up_question` is Claude's question when the user still has
            to answer, and the status is `schedule_collected` when the user
            only has to confirm.

        Raises:
            Exception: Whatever extraction or resolution raised, after the
                row is marked failed.
        """
        plan = self.start_plan(
            user_request=user_request,
            person_id=person_id,
            session_id=None,
        )
        session = AgentSession(session_id=plan.sessions[0].session_id)
        return self.collect_and_save_shoot_schedule(
            plan=plan,
            session=session,
            user_message=user_request,
            client_clock=client_clock,
        )

    def load_plan_for_message(self, *, plan_id: UUID, session_id: UUID) -> Plan:
        """Load a plan and check that one of its sessions can take a user message.

        Both ways a message is handled start here: the schedule collection of
        `add_schedule_collection_message` and the tool loop of
        `SessionService`. Rejecting before any model call means a refused
        message costs nothing and leaves no turn behind. The checks apply to
        every session of the plan, because the archived and past flags, the
        `failed` stage, and the running card search are state of the plan row,
        not of a session.

        Args:
            plan_id: The plan the user is continuing.
            session_id: The session the message is sent to.

        Returns:
            The stored plan, with its sessions.

        Raises:
            PlanNotFound: No row has this id.
            SessionNotFound: The plan has no session with this id.
            ReplyRejected: The plan is archived, past, or `failed`, the
                session is archived, or a location search is running.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.plan_status == "failed":
            raise ReplyRejected(detail="plan is not waiting for an answer")
        target_session = self._session_of_plan(plan=plan, session_id=session_id)
        if target_session.is_archived:
            raise ReplyRejected(detail="this session is archived")
        if plan.location_search_in_progress:
            raise ReplyRejected(detail="a location search is running")
        return plan

    def add_schedule_collection_message(
        self,
        *,
        plan_id: UUID,
        session_id: UUID,
        message: str,
        client_clock: ClientClock | None = None,
    ) -> Plan:
        """Apply a message sent while the plan is still collecting its first schedule.

        At the `shoot_schedule` stage the user is giving or correcting the
        schedule they will confirm, so the message goes to
        `ShootScheduleService.collect_shoot_schedule`. At any later stage a
        message is a session with Claude and goes through `SessionService`, which
        never changes the stage.

        Args:
            plan_id: The plan the user is continuing.
            session_id: The session the sentence is stored under.
            message: The user's latest sentence.
            client_clock: The visitor's current time and timezone.

        Returns:
            The plan after the reply is applied. `follow_up_question` is
            Claude's new question when another schedule detail is still required.

        Raises:
            PlanNotFound: No row has this id.
            SessionNotFound: The plan has no session with this id.
            ReplyRejected: The message cannot be taken (see
                `load_plan_for_message`), or the schedule is already confirmed.
            Exception: Whatever extraction raised, after the plan is marked
                failed.
        """
        plan = self.load_plan_for_message(plan_id=plan_id, session_id=session_id)
        if plan.plan_status != "shoot_schedule":
            raise ReplyRejected(detail="the shoot schedule is already confirmed")
        session = self._agent_service.reload_session(session_id=session_id)
        return self.collect_and_save_shoot_schedule(
            plan=plan,
            session=session,
            user_message=message,
            client_clock=client_clock,
        )

    def revise_location_options(
        self, *, plan_id: UUID, session_id: UUID, user_message: str
    ) -> Plan:
        """Replace the pending location cards using what the user asked for.

        The user steers the session's cards ("show me something more indoors") while
        they wait for approval. The stored schedule stays as it is. The plan is
        marked as searching while the location service runs, and put back as it was
        when the search raises. After the new cards are stored, the fixed
        sentence above the cards is appended, so the session that asked for the
        revision shows the cards.

        Args:
            plan_id: The plan whose cards are replaced.
            session_id: The session the sentence above the cards is stored in.
            user_message: What the user asked for, in their words.

        Returns:
            The plan saved with the search finished.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, a search is running, or this
                session has no cards waiting for approval.
            Exception: Whatever the card search raised, after the row is
                put back.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.location_search_in_progress:
            raise ReplyRejected(detail="a location search is running")
        if not self.session_cards_await_approval(plan=plan, session_id=session_id):
            raise ReplyRejected(
                detail="location cards can only be revised while they await approval"
            )
        session = AgentSession(session_id=session_id)
        with self._location_search(plan=plan) as searching_plan:
            self._plan_location_service.revise_location_options(
                plan=searching_plan,
                session=session,
                user_message=user_message,
            )
            self._append_visible_assistant_message(
                session=session,
                content=LOCATION_OPTIONS_INTRO,
                message_kind="location_options_intro",
            )
        return self._mark_location_search_finished(plan=searching_plan)

    def confirm_shoot_schedule(self, *, plan_id: UUID, session_id: UUID) -> SessionDetail:
        """Record the confirmed schedule and move the plan to `location_scouting`.

        The user presses Confirm on the schedule summary the screen shows while
        the schedule is `schedule_collected`. This method:

        1. Stores the confirmation as a visible assistant turn of kind
           `shoot_schedule_confirmed`, with a copy of the schedule. The copy
           keeps the session showing what was confirmed even after the schedule
           changes later.
        2. Marks the schedule version `confirmed` and the plan
           `location_scouting`.
        3. Looks up and stores the city photo, and the landmark photo for a
           landmark plan, so the plan screen's hero has an image. A failed
           photo lookup does not fail the confirmation.
        4. When the schedule names a landmark, approves that landmark as the
           plan's location, which makes the plan `approved`. The user already
           chose the place, so a search would only show it back to them as a
           single card to approve. `approve_shoot_schedule_proposal` applies
           the same rule when a later change names a landmark.

        This is the plan's first confirmation. After it the plan never goes
        back to the `shoot_schedule` stage, so a later change goes through a
        schedule proposal (`approve_shoot_schedule_proposal`) instead.

        No location search runs here. For a plan without a landmark the screen
        calls `build_location_options` next, so a slow or failed search never
        undoes the confirmation.

        Args:
            plan_id: The plan whose schedule the user confirmed.
            session_id: The session the confirmation is stored under.

        Returns:
            The session at `location_scouting` with no cards yet, or at `approved`
            when the schedule names a landmark.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, or its schedule is not
                `schedule_collected`, so there is no schedule to confirm.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if (
            plan.plan_status != "shoot_schedule"
            or plan.shoot_schedule_status != "schedule_collected"
            or plan.shoot_schedule is None
        ):
            raise ReplyRejected(detail="plan has no collected schedule to confirm")
        session = self._agent_service.reload_session(session_id=session_id)
        self._append_visible_assistant_message(
            session=session,
            content=build_confirmed_schedule_text(shoot_schedule=plan.shoot_schedule),
            message_kind="shoot_schedule_confirmed",
            message_payload=plan.shoot_schedule.model_dump(mode="json"),
        )
        confirmed_plan = self._update_plan(
            plan=plan.model_copy(
                update={
                    "plan_status": "location_scouting",
                    "shoot_schedule_status": "confirmed",
                    "schedule_confirmed_at": self._clock(),
                }
            )
        )
        self._plan_location_service.cache_hero_photos(plan=confirmed_plan)
        if confirmed_plan.poi_id is not None:
            self._approve_place_as_shoot_location(
                plan=confirmed_plan, poi_id=confirmed_plan.poi_id
            )
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def build_location_options(
        self, *, plan_id: UUID, session_id: UUID, user_request: str | None = None
    ) -> SessionDetail:
        """Build the location cards for a plan whose schedule is confirmed.

        This is the second step after `confirm_shoot_schedule`, and it is also
        what the Scout different location button, the session's "Scout in a new
        session" button, and the session tool run on a plan that already has an
        approved location. That plan keeps its location and its stage until
        the user approves a card. The search can run in any session of the plan,
        so the screen opens a new session with `create_session` first and passes its
        id here. A plan whose search is already marked in progress is accepted
        too, so a search that crashed can be started again.

        A plan whose schedule names a landmark is searched like any other. The
        landmark stays the approved location, and the search offers other
        places in the same city and area. Approving a card is what replaces it.

        Args:
            plan_id: The plan whose cards to build.
            session_id: The session the cards belong to and the
                search writes its turns under.
            user_request: What the user asked the location to be like, in their
                words, or None for a search from the schedule alone. The
                "Scout in a new session" button sends the words the user typed in
                the old session, so the new session's cards match them.

        Returns:
            The session after the card search, including the cards.

        Raises:
            PlanNotFound: No row has this id.
            SessionNotFound: The plan has no session with this id.
            ReplyRejected: The plan is archived, its schedule is not confirmed,
                or a location was already approved from this session.
            Exception: Whatever the card search raised, after the row is
                marked failed.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.plan_status not in LOCATION_SEARCH_STAGES:
            raise ReplyRejected(detail="plan has no confirmed schedule to search with")
        self._session_of_plan(plan=plan, session_id=session_id)
        session_cards = self._plan_location_service.list_location_cards(
            plan=plan, session_id=session_id
        )
        if any(card.selection_status == "approved" for card in session_cards):
            raise ReplyRejected(detail="a location was already approved from this session")
        session = self._agent_service.reload_session(session_id=session_id)
        self._plan_location_service.cache_hero_photos(plan=plan)
        self._build_location_cards(plan=plan, session=session, user_steering=user_request)
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def list_shoot_schedule_locations(
        self, *, plan_id: UUID
    ) -> list[ShootScheduleLocationEntry]:
        """Return the versions of a plan the user can see and go back to.

        Each entry is a pairing of one schedule and the location that went
        with it, newest first. The current one is included so the screen can
        mark it. Versions the user discarded and versions whose extraction
        failed stay in the database as a record, but cannot be restored, so
        they are not listed.

        Args:
            plan_id: The plan whose history to read.

        Returns:
            The current pairing and every previous pairing of a confirmed
            schedule.

        Raises:
            PlanNotFound: No row has this id.
        """
        self._load_plan(plan_id=plan_id)
        stored_entries = self._db_service.call_sp_many(
            sp_name="planner.list_shoot_schedule_locations",
            parameters={"_plan_id": plan_id},
            row_model=ShootScheduleLocationEntry,
        )
        return [
            stored_entry
            for stored_entry in stored_entries
            if stored_entry.plan_association == "current"
            or stored_entry.shoot_schedule_status == "confirmed"
        ]

    def restore_shoot_schedule_location(
        self,
        *,
        plan_id: UUID,
        session_id: UUID,
        shoot_schedule_location_id: UUID,
    ) -> SessionDetail:
        """Bring an earlier schedule and its location back as the current ones.

        The chosen pairing is an earlier (`previous`) pairing whose schedule was
        confirmed. It keeps its own schedule and its own location, so no new
        scouting is needed. The plan goes to the stage that pairing was at, and
        the version the plan showed before stays in the history.

        Args:
            plan_id: The plan whose history the user picked from.
            session_id: The session whose turns the response carries.
            shoot_schedule_location_id: The pairing to bring back.

        Returns:
            The session with the restored version shown.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, a search is running, or the
                pairing is not an earlier confirmed version of this plan.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.location_search_in_progress:
            raise ReplyRejected(detail="a location search is running")
        restored_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.restore_shoot_schedule_location",
            parameters={
                "_plan_id": plan_id,
                "_shoot_schedule_location_id": shoot_schedule_location_id,
            },
            row_model=Plan,
        )
        if restored_plan is None:
            raise ReplyRejected(detail="that version cannot be restored")
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Load one stored plan with the sessions it owns.

        The plan screen calls this first to learn which `session_id` values exist,
        then reads one session with `get_plan_session`. `follow_up_question` is left
        empty here, because the question is the last assistant turn of one session
        and a plan can have several.

        Args:
            plan_id: The id returned when the plan was created.

        Returns:
            The stored plan, with `sessions` oldest first.

        Raises:
            PlanNotFound: No row has this id.
        """
        return self._load_plan(plan_id=plan_id)

    def list_plans(self, *, person_id: UUID) -> list[Plan]:
        """Return one person's stored plans for the plans screen, earliest shoot first.

        That screen shows each row's name, shoot criteria, created date,
        status, and thumbnail. The first four are columns on `planner.plan`, so
        this does not load message rows. The thumbnail is the same photo the
        plan's hero shows. `planner.plans_with_current_pairing` reads both hero
        photos with the plan, so the whole list, photos included, is one
        database call and not one call per plan.
        `planner.list_plans` keeps only the rows whose `person_id` matches and
        orders them by shoot date and start time, earliest first, so the next
        shoot is at the top. A plan with no shoot date yet comes last. The
        sessions are not read, because the list never shows them and the query
        would run for every listed plan.

        Args:
            person_id: The person whose plans to list.

        Returns:
            That person's plans, earliest shoot first. `sessions` is empty.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_plans",
            parameters={"_person_id": person_id},
            row_model=Plan,
        )

    def find_plans(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> PlanSearchResult:
        """Return the first plans of one person that match the filters, with the exact match count.

        This answers the agent's questions about many plans at once, such as
        "how many shoots are coming up". `planner.find_plans` does the
        filtering, the sorting, and the counting inside Postgres, so a person
        with hundreds of plans costs one query that returns at most
        `result_limit` slim rows and no sessions or photos. Postgres repeats the
        total on every row (a window count), and this method reads it once so
        callers get the count and the rows as separate values. No row means
        no plan matched, so the total is zero.

        Args:
            person_id: The person whose plans are read. The stored function
                keeps only that person's rows.
            find_plans_filter_input: The filters, the sort order, and the row limit.

        Returns:
            The exact number of matching plans and the first rows in the
            requested order.
        """
        stored_function_parameters = find_plans_filter_input.build_filter_parameters(
            person_id=person_id
        )
        stored_function_parameters["_sort_order"] = find_plans_filter_input.sort_order
        stored_function_parameters["_result_limit"] = find_plans_filter_input.result_limit
        plan_search_rows = self._db_service.call_sp_many(
            sp_name="planner.find_plans",
            parameters=stored_function_parameters,
            row_model=PlanSearchRow,
        )
        if not plan_search_rows:
            return PlanSearchResult(total_matching_count=0, matches=[])
        return PlanSearchResult(
            total_matching_count=plan_search_rows[0].total_matching_count,
            matches=plan_search_rows,
        )

    def list_other_confirmed_plans_on_same_day(self, *, plan_id: UUID) -> list[PlanSearchRow]:
        """Return the person's other confirmed shoots that fall on this plan's shoot day.

        The app lets a person confirm a second shoot on a day that already has
        one, because two shoots in one day can be fine. The screens warn about
        it, so the person decides knowing it. A plan counts as a clash when its
        schedule is `confirmed`, it is not archived, its shoot is not over, and
        its shoot date equals this plan's. A plan with no date has no day to
        clash on, so the result is empty. The search runs in Postgres
        (`find_plans`), and this plan is removed from the rows because it
        always matches its own date once it is confirmed.

        Args:
            plan_id: The plan whose shoot day is checked.

        Returns:
            The other plans on that day, earliest start first. Empty when the
            plan has no date or nothing else is booked that day.

        Raises:
            PlanNotFound: No row has this id.
        """
        plan = self._load_plan(plan_id=plan_id)
        shoot_date = plan.shoot_schedule.shoot_date if plan.shoot_schedule else None
        if shoot_date is None:
            return []
        same_day_filter = FindPlansFilterInput(
            shoot_date_from=shoot_date,
            shoot_date_to=shoot_date,
            shoot_schedule_statuses=["confirmed"],
            include_archived=False,
            is_past=False,
            sort_order="earliest_shoot_first",
            result_limit=MAX_PLANS_IN_ONE_ANSWER,
        )
        same_day_result = self.find_plans(
            person_id=plan.person_id, find_plans_filter_input=same_day_filter
        )
        return [
            same_day_plan
            for same_day_plan in same_day_result.matches
            if same_day_plan.plan_id != plan_id
        ]

    def list_plan_counts_by_group(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> list[PlanGroupCount]:
        """Return how many of one person's matching plans fall in each group.

        This answers "how many shoots per city" or "how many plans per
        month". `planner.list_plan_counts_by_group` applies the same filters as
        `find_plans` and groups the matches in Postgres, so Claude gets the
        counts and never has to tally a long list of plans itself.

        Args:
            person_id: The person whose plans are read.
            find_plans_filter_input: The filters, and `group_by` naming the field to
                group by.

        Returns:
            One row per group. Plans with no value for the field form one
            group whose `group_value` is None.

        Raises:
            ValueError: `find_plans_filter_input.group_by` is not set.
        """
        if find_plans_filter_input.group_by is None:
            raise ValueError("group_by is required to count plans by group")
        stored_function_parameters = find_plans_filter_input.build_filter_parameters(
            person_id=person_id
        )
        stored_function_parameters["_group_by"] = find_plans_filter_input.group_by
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_counts_by_group",
            parameters=stored_function_parameters,
            row_model=PlanGroupCount,
        )

    def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
        """Check that a plan belongs to the person asking for it.

        A plan owned by someone else is reported as missing, so a person
        cannot learn that another person's plan id exists.

        Args:
            plan_id: The plan the request names.
            person_id: The person making the request.

        Raises:
            PlanNotFound: No plan has this id, or it belongs to someone else.
        """
        owner_person_id = self._load_plan_owner_id(plan_id=plan_id)
        if owner_person_id != person_id:
            raise PlanNotFound

    def assert_session_in_plan(self, *, plan_id: UUID, session_id: UUID) -> None:
        """Check that a session belongs to the plan named in the same URL.

        A route with both ids in its path calls this, so one plan's URL cannot
        read or write another plan's session. A session that belongs to a different
        plan is reported as missing, so a caller cannot learn that another
        plan's session id exists.

        Args:
            plan_id: The plan the request names.
            session_id: The session the request names.

        Raises:
            PlanNotFound: No plan has this id.
            SessionNotFound: The plan has no session with this id.
        """
        self._load_plan_owner_id(plan_id=plan_id)
        stored_session = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan_session_id",
            parameters={"_plan_id": plan_id, "_session_id": session_id},
            row_model=_PlanSessionId,
        )
        if stored_session is None:
            raise SessionNotFound


    def _load_plan_owner_id(self, *, plan_id: UUID) -> UUID:
        """Read the id of the person who owns a plan by calling `planner.get_plan_person_id`.

        The ownership checks read only this one column, not the whole plan
        row, because a route runs them before every request.

        Args:
            plan_id: The plan to look up.

        Returns:
            The owner's `person_id`.

        Raises:
            PlanNotFound: No plan has this id.
        """
        owner = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan_person_id",
            parameters={"_plan_id": plan_id},
            row_model=_PlanPersonId,
        )
        if owner is None:
            raise PlanNotFound
        return owner.person_id

    def create_session(self, *, plan_id: UUID, session_name: str = NEW_SESSION_NAME) -> Session:
        """Add a new session to the plan, and return it.

        The user presses New, or presses Scout locations and the screen needs
        the new session's id at once, so it can open the drawer with placeholder
        cards while the slow search runs. Creating the row here, in a call of
        its own, keeps the search call from being the only way to learn the id.
        Every call adds a session, because a plan can have as many sessions as the
        user opens, and no session is special. The shoot schedule is not copied
        into the new session. It lives on the plan row, and Claude reads it
        through a tool when it needs it.

        Args:
            plan_id: The plan the new session belongs to.
            session_name: The title the session starts with. `New Session` for
                a session the user opens, so Claude names it after the first
                exchange, and `Scout Locations` for the location search.

        Returns:
            The stored session, empty and not archived.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived.
            ValueError: The title is empty after spaces are removed, or
                longer than 100 characters.
        """
        self._load_open_plan(plan_id=plan_id)
        return self._db_service.call_sp_one(
            sp_name="planner.insert_plan_session",
            parameters={
                "_plan_id": plan_id,
                "_session_name": clean_session_name(session_name=session_name),
                "_created_at": self._clock(),
            },
            row_model=Session,
        )

    def update_plan_name(self, *, plan_id: UUID, plan_name: str) -> Plan:
        """Replace the title of one stored plan.

        The plans screen edits `plan_name` and leaves the plan alone.
        `planner.update_plan` writes every column, so this calls
        `planner.update_plan_name`, which writes only the title. A blank title
        would leave the list with a name the user cannot read, so spaces around
        the title are removed and the result is checked. The plan page shows
        the returned plan in place of the one on screen, so it carries its
        sessions and hero photos.

        Args:
            plan_id: The plan whose title is changing.
            plan_name: The title the user typed.

        Returns:
            The stored plan with the new title, its sessions, and its hero photos.

        Raises:
            PlanNotFound: No row has this id.
            ValueError: The title is empty after spaces are removed, or
                longer than 200 characters.
        """
        stripped_plan_name = plan_name.strip()
        if not stripped_plan_name:
            raise ValueError("plan_name is required")
        if len(stripped_plan_name) > 200:
            raise ValueError("plan_name is too long")
        renamed_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_name",
            parameters={
                "_plan_id": plan_id,
                "_plan_name": stripped_plan_name,
            },
            row_model=Plan,
        )
        if renamed_plan is None:
            raise PlanNotFound
        return self._attach_sessions_to_plan(plan=renamed_plan)

    def delete_plan(self, *, plan_id: UUID) -> None:
        """Delete one plan, its sessions, their session turns, and its location cards.

        The plans screen asks for this after the user confirms.
        `planner.delete_plan` removes those rows together. Cached cities
        and landmarks stay, because a later plan can reuse the same place.

        Args:
            plan_id: The plan the user confirmed for deletion.

        Raises:
            PlanNotFound: No row has this id.
        """
        deleted_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_plan",
            parameters={"_plan_id": plan_id},
            row_model=DeletedPlan,
        )
        if deleted_plan is None:
            raise PlanNotFound

    def set_plan_archived(self, *, plan_id: UUID, is_archived: bool) -> Plan:
        """Archive one plan, or put an archived plan back in the list.

        The plans screen, the left nav, and the plan page call this from the
        archive icon. The session turns and the location cards stay. While
        `is_archived` is true, `add_user_message` rejects a new sentence before
        any model call. The plan page keeps showing the archived plan, dimmed,
        with the returned plan in place of the old one, so the result carries
        its sessions and hero photos. Without the photos the hero would fall back
        to a plain gradient.

        Args:
            plan_id: The plan the user archived or restored.
            is_archived: True archives the plan. False restores it.

        Returns:
            The stored plan with the new flag, its sessions, and its hero photos.

        Raises:
            PlanNotFound: No row has this id.
        """
        archived_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_plan_archived",
            parameters={
                "_plan_id": plan_id,
                "_is_archived": is_archived,
            },
            row_model=Plan,
        )
        if archived_plan is None:
            raise PlanNotFound
        return self._attach_sessions_to_plan(plan=archived_plan)

    def set_plan_photo_display_mode(
        self, *, plan_id: UUID, photo_display_mode: PhotoDisplayMode
    ) -> Plan:
        """Store which hero photo the plan screen shows for this plan.

        The screen's hero photo menu calls this. The choice is a
        column on the plan, so every view and every later visit shows the
        same photo. Only the mode is written, so the menu cannot change
        the status or the schedule.

        Args:
            plan_id: The plan whose hero photo the user changed.
            photo_display_mode: `city`, `location`, `custom`, or `default`.

        Returns:
            The stored plan with the new mode and both photo URLs.

        Raises:
            PlanNotFound: No row has this id.
        """
        stored_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_plan_photo_display_mode",
            parameters={
                "_plan_id": plan_id,
                "_photo_display_mode": photo_display_mode,
            },
            row_model=Plan,
        )
        if stored_plan is None:
            raise PlanNotFound
        return self._attach_sessions_to_plan(plan=stored_plan)

    def set_plan_ripple_shots(self, *, plan_id: UUID, ripple_shots: bool) -> Plan:
        """Store whether this plan's Shoot Day shifts later shots automatically.

        The Ripple shots switch calls this. The choice is a column on the plan,
        so it is the same on every visit and never leaks to another plan. Only
        this column is written, so the switch cannot change the status or the
        schedule.

        Args:
            plan_id: The plan whose switch the user flipped.
            ripple_shots: True to shift later shots automatically, false to ask.

        Returns:
            The stored plan with the new value.

        Raises:
            PlanNotFound: No row has this id.
        """
        stored_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_plan_ripple_shots",
            parameters={"_plan_id": plan_id, "_ripple_shots": ripple_shots},
            row_model=Plan,
        )
        if stored_plan is None:
            raise PlanNotFound
        return self._attach_sessions_to_plan(plan=stored_plan)

    def set_plan_description(
        self, *, plan_id: UUID, plan_description_update: PlanDescriptionUpdate
    ) -> Plan:
        """Store the plan's description, or remove it when the text is blank.

        The Overview tab's description editor calls this when the person
        presses Save. A description with no text besides whitespace is stored
        as no description (null editor state, empty text), so the screen and
        the PDF never show an empty block and `get_plan_description` reports
        that the plan has none. Only the description columns are written,
        so saving cannot change the status or the schedule. The save is stored
        only while the plan still has the description revision the editor
        opened; when nothing is written, the plan is read once to tell a
        missing plan from a description another tab changed.

        Args:
            plan_id: The plan whose description the person saved.
            plan_description_update: The editor state, its plain text, and the
                revision the editor opened.

        Returns:
            The stored plan with the new description and revision.

        Raises:
            PlanNotFound: No row has this id.
            PlanDescriptionChangedElsewhere: The description has a newer
                revision than the one the editor opened.
        """
        if plan_description_update.has_text:
            description_json = Jsonb(obj=plan_description_update.description_json)
            description_text = plan_description_update.description_text
        else:
            description_json = None
            description_text = ""
        stored_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_plan_description",
            parameters={
                "_plan_id": plan_id,
                "_base_description_revision": (
                    plan_description_update.base_description_revision
                ),
                "_description_json": description_json,
                "_description_text": description_text,
            },
            row_model=Plan,
        )
        if stored_plan is None:
            self._load_plan(plan_id=plan_id)
            raise PlanDescriptionChangedElsewhere
        return self._attach_sessions_to_plan(plan=stored_plan)

    def get_plan_session(self, *, plan_id: UUID, session_id: UUID) -> SessionDetail:
        """Load one plan session as a `SessionDetail`: the session row, the plan, the turns, the cost, proposals, and cards.

        The session screen shows all of these together, and `Plan` holds none of
        them. `planner.get_session_token_usage` adds the `cost_usd` each row
        stored when it was saved, so the cost is not added again here. The plan
        create route, every plan card action, and `SessionService` for a session that
        belongs to a plan all return this, so every session response has the same
        shape. The session row is taken from the plan's own `sessions`, which also
        checks that the session belongs to the plan.

        Args:
            plan_id: The id returned when the plan was created.
            session_id: The session whose turns and token totals
                are read.

        Returns:
            The session row, the plan, the session's turns in the order they were
            stored, the token totals with their USD cost, the schedule
            proposals of that session, and that session's visible location cards.

        Raises:
            PlanNotFound: No row has this id.
            SessionNotFound: The plan has no session with this id.
        """
        plan = self._load_plan(plan_id=plan_id)
        session = self._session_of_plan(plan=plan, session_id=session_id)
        messages = self._agent_service.list_messages(
            session_id=session_id,
            only_visible_to_user=True,
        )
        plan = self._with_follow_up_question(plan=plan, messages=messages)
        token_usage = self._agent_service.get_session_token_usage(session_id=session_id)
        shoot_schedule_proposals = self._db_service.call_sp_many(
            sp_name="planner.list_shoot_schedule_proposals",
            parameters={"_session_id": session_id},
            row_model=ShootScheduleProposal,
        )
        location_cards = self._plan_location_service.list_location_cards(
            plan=plan, session_id=session_id
        )
        return SessionDetail(
            session=session,
            plan=plan,
            messages=messages,
            token_usage=token_usage,
            shoot_schedule_proposals=shoot_schedule_proposals,
            location_options=location_cards,
        )

    def propose_schedule_change(
        self,
        *,
        plan_id: UUID,
        session_id: UUID,
        shoot_schedule_change: ShootScheduleChange,
    ) -> ShootScheduleProposal:
        """Store a schedule change as a proposal, without changing the plan.

        Claude calls the `propose_schedule_change` tool, or `offer_choices` with
        a schedule option, with only the fields the user wants changed, plus
        `removes_place_name` when the user wants other places than the named
        landmark. This method applies that change to the plan's
        current confirmed schedule and stores the complete result as a
        `proposed` schedule version of the plan, so the card the user sees shows
        everything Approve will save. The place is looked up here, so a place
        that cannot be found is refused now and Claude tells the user before
        they press Approve. A place name that fits several places is refused
        with the list, so Claude asks which one the user means. Nothing the plan shows changes: the version is not
        paired with a location, a message never moves the plan back to the
        `shoot_schedule` stage, and only `approve_shoot_schedule_proposal` makes
        the version the plan's current one.

        The caller stores the card turn afterwards with `append_proposal_card`,
        once the tool call is answered, so the session keeps the order Claude's
        API requires.

        Args:
            plan_id: The plan whose schedule would change.
            session_id: The session the proposal card appears in.
            shoot_schedule_change: The fields to change. Every field left null
                keeps its current value. `removes_place_name` drops the
                landmark and keeps the city.

        Returns:
            The stored proposal, `proposed`, holding the complete schedule.

        Raises:
            PlanNotFound: No row has this id.
            ScheduleChangeRejected: The plan has no confirmed schedule yet, it
                has failed, a location search is running, the named place was
                not found or fits several places, the new window has already
                ended, or the change leaves the schedule as it is.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        applied_change = self._apply_checked_schedule_change(
            plan=plan, shoot_schedule_change=shoot_schedule_change
        )
        return self._db_service.call_sp_one(
            sp_name="planner.insert_shoot_schedule_proposal",
            parameters={
                "_plan_id": plan_id,
                "_proposed_in_session_id": session_id,
                **build_shoot_schedule_column_arguments(
                    shoot_schedule=applied_change.shoot_schedule
                ),
                "_locality_id": applied_change.locality_id,
                "_poi_id": applied_change.poi_id,
                "_created_at": self._clock(),
            },
            row_model=ShootScheduleProposal,
        )

    def edit_shoot_schedule(
        self, *, plan_id: UUID, shoot_schedule_change: ShootScheduleChange
    ) -> Plan:
        """Save a schedule change the person typed on the Overview tab, with no session step.

        The Overview tab lets the person change the subject, the date, or the
        time with a pencil, so they do not have to ask Claude for it. The
        person pressing Save is the approval, so there is no proposal card.
        This method runs the same checks and the same merge as
        `propose_schedule_change` (`_apply_checked_schedule_change`), which
        also works out the clock window of a time tied to the sun, then stores
        the result as a new `confirmed` schedule version with
        `planner.insert_confirmed_shoot_schedule`. The old version stays as
        history, the same as after an approved proposal. The place never
        changes here, so the approved location and the plan stage stay. The
        returned plan still carries its sessions and hero photos, because the
        plan page replaces the plan on screen with it, and a plan without the
        photos would show a plain gradient instead of the hero.

        Args:
            plan_id: The plan whose schedule changes.
            shoot_schedule_change: The fields to change. Every field left null
                keeps its current value.

        Returns:
            The plan with the new schedule as its current one.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived or its shoot is over.
            ScheduleChangeRejected: The plan has failed, has no confirmed
                schedule, has a location search running, the change moves the
                shoot into the past, or the change leaves the schedule as it is.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        applied_change = self._apply_checked_schedule_change(
            plan=plan, shoot_schedule_change=shoot_schedule_change
        )
        return self._insert_confirmed_schedule_version(
            plan_id=plan_id, applied_change=applied_change
        )

    def enter_shoot_location(
        self, *, plan_id: UUID, address_suggestion: AddressSuggestion
    ) -> Plan:
        """Make an address the person picked the plan's approved location, with no scouting.

        The Enter Location button on the Overview lets the person say where
        the shoot is instead of asking Claude to scout. The person picking a
        suggestion is the approval, so there is no card. The address is stored
        as a landmark (`PlaceResolutionService.store_picked_place`, called
        inside `apply_schedule_change`) and saved as a new confirmed schedule
        version with `planner.insert_confirmed_shoot_schedule`, the same way
        a schedule edit is. Because the new version carries a `poi_id`, the
        stored function `planner.make_shoot_schedule_version_current` also
        creates the plan's shoot location and moves the plan to `approved`,
        exactly as it does when a session change names a landmark. The sun
        window is worked out again for the new place, and the hero photos are
        looked up again, because the city may have changed. The earlier
        schedule and location stay as history.

        While the plan is still collecting its first schedule
        (`shoot_schedule` stage), nothing is confirmed yet, so the address is
        stored as the schedule's place instead
        (`_enter_location_while_collecting_schedule`). That is the way out
        when the geocoder cannot find the place the person typed in the session.

        Args:
            plan_id: The plan whose location the person entered.
            address_suggestion: The suggestion the person picked.

        Returns:
            The plan with the address as its approved location, or, while the
            schedule is still collected, as the schedule's place.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived or its shoot is over.
            ScheduleChangeRejected: The plan has failed, has a location search
                running, the address cannot be stored, or the new place leaves
                the shoot in the past.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.plan_status == "shoot_schedule":
            return self._enter_location_while_collecting_schedule(
                plan=plan, address_suggestion=address_suggestion
            )
        applied_change = self._apply_checked_schedule_change(
            plan=plan,
            shoot_schedule_change=ShootScheduleChange(
                place_name=address_suggestion.place_name,
                neighborhood=address_suggestion.address.neighborhood,
                sublocality=address_suggestion.address.sublocality,
                locality=address_suggestion.address.locality,
                administrative_area_level_1=address_suggestion.address.administrative_area_level_1,
                country=address_suggestion.address.country,
            ),
            picked_address=address_suggestion,
        )
        return self._insert_confirmed_schedule_version(
            plan_id=plan_id, applied_change=applied_change
        )

    def _enter_location_while_collecting_schedule(
        self, *, plan: Plan, address_suggestion: AddressSuggestion
    ) -> Plan:
        """Store a picked address as the place of a schedule that is not confirmed yet.

        The schedule is collected in the plan's first session, so the choice is
        added to that session (`ShootScheduleService.collect_picked_location`),
        and Claude's next question, if any, comes from it. The plan is saved
        the same way as after a typed message.

        Args:
            plan: The plan at the `shoot_schedule` stage.
            address_suggestion: The suggestion the person picked.

        Returns:
            The saved plan, with `follow_up_question` set when a schedule
            group is still empty.
        """
        schedule_session_id = plan.sessions[0].session_id
        session = self._agent_service.reload_session(session_id=schedule_session_id)
        return self._save_plan_after_schedule_step(
            run_schedule_step=lambda: self._shoot_schedule_service.collect_picked_location(
                plan=plan,
                session=session,
                picked_address=address_suggestion,
            )
        )

    def _insert_confirmed_schedule_version(
        self, *, plan_id: UUID, applied_change: AppliedScheduleChange
    ) -> Plan:
        """Store a merged schedule as the plan's next `confirmed` version and return the plan page's plan.

        `edit_shoot_schedule` and `enter_shoot_location` both save a change the
        person made directly, so both write through
        `planner.insert_confirmed_shoot_schedule`. The old version stays as history.
        The plan page replaces the plan on screen with the returned one, so
        this method reads the plan again after the hero photos are stored.
        That read brings the photos and the sessions. The photos are stored first
        because the city or landmark may be new (`enter_shoot_location`), and
        the row the stored function returned was read before they existed. A
        photo that is already stored and fresh is not looked up again, so a
        change of time or date costs no lookup.

        Args:
            plan_id: The plan whose schedule gets a new version.
            applied_change: The checked result of `_apply_checked_schedule_change`.

        Returns:
            The plan with the new version as its current schedule, its sessions,
            and its hero photos.
        """
        stored_plan = self._db_service.call_sp_one(
            sp_name="planner.insert_confirmed_shoot_schedule",
            parameters={
                "_plan_id": plan_id,
                **build_shoot_schedule_column_arguments(
                    shoot_schedule=applied_change.shoot_schedule
                ),
                "_locality_id": applied_change.locality_id,
                "_poi_id": applied_change.poi_id,
                "_confirmed_at": self._clock(),
            },
            row_model=Plan,
        )
        self._plan_location_service.cache_hero_photos(plan=stored_plan)
        return self._load_plan(plan_id=stored_plan.plan_id)

    def _apply_checked_schedule_change(
        self,
        *,
        plan: Plan,
        shoot_schedule_change: ShootScheduleChange,
        picked_address: AddressSuggestion | None = None,
    ) -> AppliedScheduleChange:
        """Merge a change onto the plan's confirmed schedule, or refuse it with the reason.

        A session proposal (`propose_schedule_change`) and a direct edit
        (`edit_shoot_schedule`) must accept and refuse the same changes, so
        the checks live here once, in two steps: the plan must be in a state
        that accepts a change (`_require_plan_accepts_schedule_change`), and
        the merged result must be usable (`_require_applied_change_is_usable`).
        The refusal messages are written so both Claude and the person on the
        Overview tab can read them.

        Args:
            plan: The plan loaded by `_load_open_plan`.
            shoot_schedule_change: The fields to change.
            picked_address: The address the person picked in the Enter
                Location box, or None. It is stored as the place instead of
                being searched by name.

        Returns:
            The merged schedule with its place, date, and sun window resolved.

        Raises:
            ScheduleChangeRejected: One of the refusals in the two steps.
        """
        _require_plan_accepts_schedule_change(plan=plan)
        applied_change = self._shoot_schedule_service.apply_schedule_change(
            stored_schedule=plan.shoot_schedule,
            stored_locality_id=plan.locality_id,
            stored_poi_id=plan.poi_id,
            extracted_schedule=shoot_schedule_change.schedule_fields(),
            removes_place_name=shoot_schedule_change.removes_place_name,
            picked_address=picked_address,
        )
        self._require_applied_change_is_usable(
            plan=plan, applied_change=applied_change
        )
        return applied_change

    def _require_applied_change_is_usable(
        self, *, plan: Plan, applied_change: AppliedScheduleChange
    ) -> None:
        """Refuse a merged schedule that cannot be saved as the plan's next version.

        The place must be found and not ambiguous, every schedule group must
        still be filled, and the window must not have ended already, because
        `planner.plans_with_current_pairing` marks such a plan `is_past` and
        `_load_open_plan` then treats it as read-only the moment it is saved.
        A change that matches the current schedule is refused because it would
        only add an identical version. When a group is empty because the sun
        event does not happen that day, the refusal carries the reason.

        Args:
            plan: The plan the change applies to.
            applied_change: The result of `apply_schedule_change`.

        Raises:
            ScheduleChangeRejected: The place is ambiguous or not found, a
                group is empty, the window has ended, or nothing changed.
        """
        if applied_change.ambiguous_place_descriptions:
            raise ScheduleChangeRejected(
                detail=(
                    "That place name fits several places: "
                    + "; ".join(applied_change.ambiguous_place_descriptions)
                    + ". Ask the user which one they mean, then propose again with "
                    "its city, state, or country."
                )
            )
        place_was_not_resolved = (
            applied_change.named_place_was_not_found
            or applied_change.locality_id is None
        )
        if place_was_not_resolved:
            raise ScheduleChangeRejected(detail=PLACE_NOT_FOUND_REFUSAL)
        if applied_change.missing_schedule_groups:
            rejection_detail = (
                "The change would leave these schedule details empty: "
                + ", ".join(applied_change.missing_schedule_groups)
            )
            if applied_change.shoot_schedule.sun_window_leaves_morning_or_evening_open:
                rejection_detail += (
                    ". The sun window says golden hour or blue hour without morning "
                    "or evening. Ask the user which one they mean, then propose again."
                )
            if applied_change.sun_window_unavailable_reason is not None:
                rejection_detail += (
                    ". The sun window was dropped. "
                    + applied_change.sun_window_unavailable_reason
                    + " Tell the user this and ask for clock times, then propose again."
                )
            raise ScheduleChangeRejected(detail=rejection_detail)
        new_window_has_ended = self._shoot_schedule_service.window_has_ended(
            shoot_schedule=applied_change.shoot_schedule,
            locality_id=applied_change.locality_id,
        )
        if new_window_has_ended:
            raise ScheduleChangeRejected(
                detail="That date and time are already over, so choose a time that is still ahead."
            )
        change_leaves_schedule_as_it_is = (
            applied_change.shoot_schedule == plan.shoot_schedule
            and applied_change.locality_id == plan.locality_id
            and applied_change.poi_id == plan.poi_id
        )
        if change_leaves_schedule_as_it_is:
            raise ScheduleChangeRejected(
                detail="That change matches the current schedule, so there is nothing to change."
            )

    def append_proposal_card(
        self, *, session: AgentSession, proposal: ShootScheduleProposal
    ) -> None:
        """Store the session turn that places a proposal's card in the session.

        The turn is a pointer, kind `shoot_schedule_proposal`, with the id of
        the proposed schedule version in its payload as
        `proposed_shoot_schedule_id`. The card reads its schedule and its status
        from that row, because the status changes after the turn is stored and
        a stored turn is not edited. `content` states the proposal in words, so
        Claude reads it when the session is replayed.

        Args:
            session: The session the proposal belongs to.
            proposal: The stored proposal to show.
        """
        self._append_visible_assistant_message(
            session=session,
            content=build_proposed_schedule_text(
                shoot_schedule=proposal.shoot_schedule
            ),
            message_kind="shoot_schedule_proposal",
            message_payload={
                "proposed_shoot_schedule_id": str(proposal.shoot_schedule_id)
            },
        )

    def append_choice_options_card(
        self, *, session: AgentSession, choice_offer: ChoiceOffer
    ) -> None:
        """Store the session turn that places a card of options in the session.

        The options are small, so the whole `ChoiceOffer` is the payload and no
        row of its own is needed. A schedule option points at its `proposed`
        schedule version, which Apply approves. `content` lists the options in
        words, so Claude reads them when the session is replayed.

        Args:
            session: The session the card appears in.
            choice_offer: The options to show.
        """
        option_descriptions = [
            f"{choice_option.chip_label}: {choice_option.content}"
            for choice_option in choice_offer.options
        ]
        self._append_visible_assistant_message(
            session=session,
            content="Options shown to the user, each with an Apply button that "
            "saves a schedule change at once or sends a reply. "
            + "; ".join(option_descriptions),
            message_kind="choice_options",
            message_payload=choice_offer.model_dump(mode="json"),
        )

    def append_new_session_scout_offer(
        self, *, session: AgentSession, new_session_scout_offer: NewSessionScoutOffer
    ) -> None:
        """Store the session turn that shows a "Scout in a new session" button.

        The user asked for a new location in a session that already holds a set of
        cards, and a session holds one set. The search does not start on its own,
        because a session that opens without the user asking would be confusing.
        The button lets the user open the new session when they choose. The
        payload keeps the user's words, so the search in the new session uses
        them. `content` says what the button does, so Claude reads it when the
        session is replayed.

        Args:
            session: The session the button appears in.
            new_session_scout_offer: The user's words the new search will use.
        """
        self._append_visible_assistant_message(
            session=session,
            content="A button was shown to the user. It opens a new session and "
            "searches for locations there for: " + new_session_scout_offer.user_request,
            message_kind="new_session_scout_offer",
            message_payload=new_session_scout_offer.model_dump(mode="json"),
        )

    def approve_shoot_schedule_proposal(
        self, *, plan_id: UUID, session_id: UUID, proposed_shoot_schedule_id: UUID
    ) -> SessionDetail:
        """Make a proposed schedule version the plan's new confirmed schedule.

        The user presses Approve on a proposal card. Claude never approves for
        the user: that button press is the human check that makes the last
        approval win when the user has several sessions open. The stored function
        `planner.approve_shoot_schedule_proposal` changes the proposed version
        to `confirmed` and makes it the plan's current one, so the plan gets
        exactly the schedule the card showed, and it keeps the old version as
        history. The plan stage does not go back to
        `shoot_schedule`. A changed city or named place drops the approved
        location and sends the plan to `location_scouting`, and the hero photos
        are looked up again, as `confirm_shoot_schedule` does. A hidden note in
        the session tells Claude the user approved, so it does not offer the same
        card again.

        Args:
            plan_id: The plan whose schedule changes.
            session_id: The session whose turns the response carries.
            proposed_shoot_schedule_id: The proposed schedule version the user
                approved.

        Returns:
            The session with the plan showing the new schedule.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, has failed, or has a location
                search running, or the version is not a `proposed` version of
                this plan, or the plan has no confirmed schedule to change.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.plan_status == "failed":
            raise ReplyRejected(detail="plan is not waiting for an answer")
        if plan.location_search_in_progress:
            raise ReplyRejected(detail="a location search is running")
        approved_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.approve_shoot_schedule_proposal",
            parameters={
                "_plan_id": plan_id,
                "_proposed_shoot_schedule_id": proposed_shoot_schedule_id,
                "_approved_at": self._clock(),
            },
            row_model=Plan,
        )
        if approved_plan is None:
            raise ReplyRejected(detail="that schedule change cannot be approved")
        approved_plan.sessions = plan.sessions
        self._plan_location_service.cache_hero_photos(plan=approved_plan)
        session = AgentSession(session_id=session_id)
        self._agent_service.append_message(
            session=session,
            role="user",
            is_visible_to_user=False,
            content=(
                "The user approved the proposed schedule change. "
                "The shoot schedule is now the proposed one."
            ),
        )
        location_was_dropped = (
            plan.plan_status == "approved"
            and approved_plan.plan_status == "location_scouting"
        )
        if approved_plan.shoot_schedule is not None:
            self._append_visible_assistant_message(
                session=session,
                content=build_schedule_applied_text(
                    shoot_schedule=approved_plan.shoot_schedule,
                    location_was_dropped=location_was_dropped,
                ),
                message_kind="text",
            )
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def retry_location_options(self, *, plan_id: UUID, session_id: UUID) -> SessionDetail:
        """Fill location slots that are unresolved or empty after a rejection.

        The plan is marked as searching while the location service runs, and
        put back as it was when the search raises, so a failed retry does
        not leave the screen showing a search that never ends.

        Args:
            plan_id: The plan whose visible cards are short of a full set.
            session_id: The session the search writes its turns under.

        Returns:
            The session after the retry, including the new cards.

        Raises:
            PlanNotFound: No row has this id.
            LocationOptionRejected: Every slot already has a visible card.
        """
        plan = self._load_plan_for_card_action(plan_id=plan_id)
        session = self._agent_service.reload_session(session_id=session_id)
        with self._location_search(plan=plan) as searching_plan:
            self._plan_location_service.retry_location_options(
                plan=searching_plan,
                session=session,
            )
        self._mark_location_search_finished(plan=searching_plan)
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def approve_location_option(
        self, *, plan_id: UUID, session_id: UUID, location_option_id: str
    ) -> SessionDetail:
        """Approve one location card and make its place the plan's location.

        `PlanLocationService.require_card_open_for_approval` checks the card
        first. Then one stored function, `planner.approve_location_option`,
        marks the card approved, stores a `planner.shoot_location` row that
        points at the card's place, and sets it on the plan. It is one call so
        the three writes are kept or thrown away together: a failure part way
        would otherwise leave the card approved and the plan without a
        location, and the session would refuse every retry. A plan
        that already has an approved location takes the new one too, whichever
        session the card is in: whoever approves last wins, and the screen asks the
        user to confirm the replacement before it calls this. The earlier
        location stays in the plan's history. The location points at the
        place's `caches.poi` row and not at the card, because the card can be
        replaced by another search and the `caches.poi` row is never deleted.

        Args:
            plan_id: The plan that owns the card.
            session_id: The session whose turns the response carries,
                and the session the card belongs to.
            location_option_id: The card to approve.

        Returns:
            The session after approval.

        Raises:
            PlanNotFound: No plan has this id.
            LocationOptionNotFound: No card has this id.
            LocationOptionRejected: The card cannot be approved, a location
                search is running, or the card or the plan changed between the
                check and the approval (another tab approved first).
        """
        plan = self._load_plan_for_card_action(plan_id=plan_id)
        self._plan_location_service.require_card_open_for_approval(
            plan=plan,
            session_id=session_id,
            location_option_id=location_option_id,
        )
        approved_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.approve_location_option",
            parameters={
                "_plan_id": plan.plan_id,
                "_location_option_id": location_option_id,
                "_approved_at": self._clock(),
            },
            row_model=Plan,
        )
        if approved_plan is None:
            raise LocationOptionRejected(
                detail="the card or the plan changed; reload and try again"
            )
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def session_has_location_cards(self, *, plan: Plan, session_id: UUID) -> bool:
        """Say whether a session already holds a set of location cards.

        A session holds one set. A session tool reads this to decide whether it can
        start a search in the session or must send the user to a new one. The
        plan is passed in because the tool just loaded it, and loading it
        again would price every session a second time.

        Args:
            plan: The stored plan the session belongs to.
            session_id: The session to check.

        Returns:
            True when the session has at least one visible card.
        """
        return bool(
            self._plan_location_service.list_location_cards(plan=plan, session_id=session_id)
        )

    def session_cards_await_approval(self, *, plan: Plan, session_id: UUID) -> bool:
        """Say whether a session has location cards the user can still act on.

        The cards wait when the session has some, none of them was approved, and
        none is outdated. An approved session is finished, and outdated cards were
        scouted for a city or landmark the plan no longer has. A session tool
        calls this with the plan it just loaded, so the plan is passed in
        instead of loaded again.

        Args:
            plan: The stored plan.
            session_id: The session to check.

        Returns:
            True when the session's cards can still be approved, rejected, or revised.
        """
        session_cards = self._plan_location_service.list_location_cards(
            plan=plan, session_id=session_id
        )
        return bool(session_cards) and not any(
            card.selection_status == "approved" or card.is_outdated
            for card in session_cards
        )

    def reject_location_option(
        self, *, plan_id: UUID, session_id: UUID, location_option_id: str
    ) -> SessionDetail:
        """Reject one location card and fill its slot with a different place.

        The plan is marked as searching while the replacement search runs,
        and put back as it was when the rejection or the search raises. The
        rejected place goes on the list every session of the plan shares, so no
        session shows it again.

        Args:
            plan_id: The plan that owns the card.
            session_id: The session the replacement search writes
                its turns under, and the session the card belongs to.
            location_option_id: The card to reject.

        Returns:
            The session after the replacement search, including the new card.

        Raises:
            PlanNotFound: No plan has this id.
            LocationOptionNotFound: No card has this id.
            LocationOptionRejected: The card cannot be rejected, or a location
                search is running.
        """
        plan = self._load_plan_for_card_action(plan_id=plan_id)
        session = self._agent_service.reload_session(session_id=session_id)
        with self._location_search(plan=plan) as searching_plan:
            self._plan_location_service.reject_location_option(
                plan=searching_plan,
                location_option_id=location_option_id,
                session=session,
            )
        self._mark_location_search_finished(plan=searching_plan)
        return self.get_plan_session(plan_id=plan_id, session_id=session_id)

    def collect_and_save_shoot_schedule(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        user_message: str | None,
        client_clock: ClientClock | None,
    ) -> Plan:
        """Ask `ShootScheduleService` for the schedule from one message, then save the plan it returns.

        `ShootScheduleService.collect_shoot_schedule` reads the schedule details
        from the message and returns an updated copy of the plan: the merged
        schedule, plus a new `plan_status` and schedule status that say what
        happened (for example the schedule is still `gathering_schedule`
        because a question is waiting, it is `schedule_collected`, or the plan
        is `failed`). It only returns that copy and never writes it to the
        database, so this method does the save. The save has to come from here
        because Claude's follow-up question must be stored first, so the
        stored status never claims a question was asked before it exists.

        If collection raises, the plan is saved as `failed`, with whatever
        schedule was gathered before the failure, so it does not look like it
        is still in progress. The original error is raised again. This only
        runs at the `shoot_schedule` stage, before any schedule is confirmed,
        so there is no earlier version for the plan to fall back to.

        Args:
            plan: The stored plan before this message.
            session: The plan's Claude message list.
            user_message: The user's latest sentence, or None when the
                session already ends with it (a plan started from a general session).
            client_clock: The visitor's current time and timezone, or None.

        Returns:
            The saved plan, with `follow_up_question` kept from the schedule
            step. The question is set on a copy of the saved row because
            `follow_up_question` is not a column, so the row `update_plan`
            returned stays without it.

        Raises:
            Exception: Whatever extraction, resolution, or the question call
                raised, after the plan is marked failed.
        """
        return self._save_plan_after_schedule_step(
            run_schedule_step=lambda: self._shoot_schedule_service.collect_shoot_schedule(
                plan=plan,
                session=session,
                user_message=user_message,
                client_clock=client_clock,
            )
        )

    def _save_plan_after_schedule_step(
        self, *, run_schedule_step: Callable[[], Plan]
    ) -> Plan:
        """Run one step of the schedule collection and save the plan it returns.

        `collect_and_save_shoot_schedule` (a typed message) and
        `_enter_location_while_collecting_schedule` (a picked place) both change
        the plan through `ShootScheduleService`, which never writes. They save
        here so a failure is handled once: the plan is saved as `failed`, with
        whatever schedule was gathered before it, and the original error is
        raised again.

        Args:
            run_schedule_step: Calls the `ShootScheduleService` method that
                returns the plan to save.

        Returns:
            The saved plan, with `follow_up_question` kept from the step.

        Raises:
            Exception: Whatever the step raised, after the plan is marked failed.
        """
        try:
            collected_plan = run_schedule_step()
        except ShootScheduleCollectionFailed as collection_failure:
            self._update_plan_as_failed(
                plan=collection_failure.plan,
                run_error=collection_failure.original_error,
                failed_step="schedule",
            )
            raise collection_failure.original_error from collection_failure
        saved_plan = self._update_plan(plan=collected_plan)
        saved_plan = saved_plan.model_copy(
            update={"follow_up_question": collected_plan.follow_up_question}
        )
        return saved_plan

    def _load_plan_for_card_action(self, *, plan_id: UUID) -> Plan:
        """Load a plan for a location-card action and reject it when that action cannot run.

        Approving, rejecting, and retrying a card all change the plan, so they
        share the closed-plan check in `_load_open_plan`. They also share the
        search check: a second search in the same session fills the same card
        positions, and the unique-position constraint then fails the plan.

        Args:
            plan_id: The plan the card belongs to.

        Returns:
            The stored plan, with its sessions.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, or its shoot is over.
            LocationOptionRejected: A location search is already running.
        """
        plan = self._load_open_plan(plan_id=plan_id)
        if plan.location_search_in_progress:
            raise LocationOptionRejected(detail="a location search is running")
        return plan

    def _load_open_plan(self, *, plan_id: UUID) -> Plan:
        """Load a plan and reject it when it is archived or its shoot is over.

        Every method that changes a plan or adds to its sessions starts here, so
        this is the one place that decides a plan is closed. An archived plan
        and a past plan are both kept for reference only: `is_past` is true
        once the shoot window has ended, and a new message, schedule change, or
        location search would plan a shoot that has already happened. The plan
        page reads the same two flags to show the plan greyed out with no reply
        box.

        Raises:
            PlanNotFound: No row has this id.
            ReplyRejected: The plan is archived, or its shoot is over.
        """
        plan = self._load_plan(plan_id=plan_id)
        if plan.is_archived:
            raise ReplyRejected(detail="The session is archived.")
        if plan.is_past:
            raise ReplyRejected(detail="This shoot is over, so the plan is read-only.")
        return plan

    def _session_of_plan(self, *, plan: Plan, session_id: UUID) -> Session:
        """Find one of the plan's sessions by id.

        A session that belongs to another plan is reported as missing, so a caller
        cannot learn that another plan's session id exists.

        Args:
            plan: The plan with its `sessions` filled in.
            session_id: The session to find.

        Returns:
            That session row.

        Raises:
            SessionNotFound: The plan has no session with this id.
        """
        for stored_session in plan.sessions:
            if stored_session.session_id == session_id:
                return stored_session
        raise SessionNotFound

    def _attach_sessions_to_plan(self, *, plan: Plan) -> Plan:
        """Return a plan row just written by a stored function, ready for the plan page.

        A stored function such as `planner.set_plan_archived` returns the
        plan's columns, which include the hero photos, but not `sessions`. The
        plan page replaces the plan on screen with the returned one, so
        every edit that returns a plan to that page calls this one method, and
        none of them can leave the session list empty.

        Args:
            plan: The plan row the stored function returned.
        """
        self._attach_sessions(plans=[plan])
        return plan

    def _with_follow_up_question(
        self, *, plan: Plan, messages: list[SessionMessage]
    ) -> Plan:
        """Return the plan with Claude's open question, when it is waiting.

        `follow_up_question` is not a column. While the schedule is
        `gathering_schedule` it is the text of the last assistant turn.

        Args:
            plan: The stored plan.
            messages: The plan's visible turns, oldest first.
        """
        if plan.shoot_schedule_status != "gathering_schedule":
            return plan
        plan.follow_up_question = self._last_assistant_text(messages=messages)
        return plan

    @contextmanager
    def _location_search(self, *, plan: Plan) -> Iterator[Plan]:
        """Mark a card search as running, and put the plan back if it raises.

        A failed search must not leave the screen showing a search that never
        ends, so the plan row is restored as it was and the error is raised
        again. On success the caller marks the search finished, once it has
        written anything else that belongs before that save.

        Args:
            plan: The plan as stored before the search.

        Yields:
            The plan saved at `location_scouting` with the search in progress.
        """
        searching_plan = self._mark_location_search_started(plan=plan)
        try:
            yield searching_plan
        except Exception:
            self._update_plan(plan=plan)
            raise

    def _build_location_cards(
        self, *, plan: Plan, session: AgentSession, user_steering: str | None
    ) -> Plan:
        """Build location cards for a plan whose schedule is confirmed.

        The plan is saved with the search in progress before the search, so a
        crash during the search can resume it on the next message. After the
        search, the fixed sentence above the cards is appended and the row
        is saved as `draft_submitted`, or stays `approved` when the plan
        already had an approved location. An open slot does not fail the plan.
        A caught exception marks a plan with no location `failed`. A plan with
        an approved location stays approved, and the failure is only recorded.

        Args:
            plan: The plan at `location_scouting` or `approved`, with the search
                not yet started, or already marked in progress when a crashed
                search resumes.
            session: The session the cards are stored in.
            user_steering: What the user asked the location to be like, or
                None for a search from the schedule alone.

        Returns:
            The saved plan, with the search finished.

        Raises:
            Exception: Whatever the card search raised, after the failure is
                recorded.
        """
        try:
            searching_plan = self._mark_location_search_started(plan=plan)
            self._plan_location_service.build_location_options(
                plan=searching_plan,
                session=session,
                user_steering=user_steering,
            )
            self._append_visible_assistant_message(
                session=session,
                content=LOCATION_OPTIONS_INTRO,
                message_kind="location_options_intro",
            )
            return self._mark_location_search_finished(plan=searching_plan)
        except Exception as run_error:
            self._update_plan_as_failed(
                plan=plan, run_error=run_error, failed_step="scouting"
            )
            raise

    def _mark_location_search_started(self, *, plan: Plan) -> Plan:
        """Save the plan with a card search in progress.

        The screen reads `location_search_in_progress` to show that cards
        are loading. A plan with no approved location is saved at
        `location_scouting`. A plan that is `approved` keeps its stage and its
        location, because a search changes nothing until the user approves a
        card.
        """
        stage_while_searching = (
            "approved" if plan.plan_status == "approved" else "location_scouting"
        )
        return self._update_plan(
            plan=plan.model_copy(
                update={
                    "plan_status": stage_while_searching,
                    "location_search_in_progress": True,
                }
            )
        )

    def _mark_location_search_finished(self, *, plan: Plan) -> Plan:
        """Save the plan with no card search in progress.

        A plan with no approved location goes to `draft_submitted`, the stage
        where its cards wait for the user. A plan that is `approved` stays
        approved. The plan passed in is the row just saved with the search in
        progress. The new stage is written on a copy so that saved row keeps
        its stage.
        """
        stage_after_search = (
            "approved" if plan.plan_status == "approved" else "draft_submitted"
        )
        return self._update_plan(
            plan=plan.model_copy(
                update={
                    "plan_status": stage_after_search,
                    "location_search_in_progress": False,
                }
            )
        )

    def _append_visible_assistant_message(
        self,
        *,
        session: AgentSession,
        content: str,
        message_kind: MessageKind,
        message_payload: dict[str, object] | None = None,
    ) -> None:
        """Store an assistant turn the application wrote and the session shows.

        The confirmation of the shoot schedule and the sentence above the
        location cards are both fixed text, not model calls, so the turn has
        no token counts or model id. `message_kind` and `message_payload`
        let the session screen draw the turn with its own layout.

        Args:
            session: The plan's message list.
            content: The text Claude reads when the session is replayed.
            message_kind: How the session screen draws the turn.
            message_payload: Structured data for that layout, or None.
        """
        self._agent_service.append_message(
            session=session,
            role="assistant",
            content=content,
            is_visible_to_user=True,
            input_tokens=None,
            output_tokens=None,
            agent_model_id=None,
            message_kind=message_kind,
            message_payload=message_payload,
        )

    def _last_assistant_text(self, *, messages: list[SessionMessage]) -> str | None:
        """Return the text of the latest assistant turn, or None when it has none.

        Only used while the schedule is `gathering_schedule`, where the latest assistant turn is
        Claude's follow-up question. The question call sends no tools, so
        that turn's text blocks are the question. Walking from the end and
        stopping at the first assistant role skips any user turn stored after
        it.

        Args:
            messages: The plan's turns, oldest first.

        Returns:
            The joined text, or None when that turn has no text.
        """
        for message in reversed(messages):
            if message.message_role != "assistant":
                continue
            return message_text(content=message.content)
        return None

    def start_plan(
        self,
        *,
        user_request: str,
        person_id: UUID,
        session_id: UUID | None,
    ) -> Plan:
        """Insert a new plan by calling `planner.insert_plan`.

        `create_plan` calls this and then collects the schedule. A general
        session calls it alone, because the session has to store the answer to its
        `create_plan` tool call before the schedule step adds its own turns:
        the Messages API rejects a session in which a `tool_use` is not answered
        right away.

        The database assigns the `plan_id`, and `created_at` is assigned here.
        One call creates the plan at the `shoot_schedule` stage, its first
        session, its first schedule version with status `started`, and its first
        current pairing with no location. The failure reason is empty. The
        insert commits, so a crash during the run still leaves the request.

        Args:
            user_request: The shoot request in the user's words.
            person_id: The person the plan belongs to.
            session_id: A session of this person that has no plan yet, which
                becomes the plan's first session with its turns kept, or None to
                create a new session named `Shoot Schedule`.

        Returns:
            The row `planner.insert_plan` returned, with schedule status
            `started` and the first session on `sessions`.
        """
        created_at = self._clock()
        inserted_plan = self._db_service.call_sp_one(
            sp_name="planner.insert_plan",
            parameters={
                "_person_id": person_id,
                "_created_at": created_at,
                "_user_request": user_request,
                "_session_id": session_id,
            },
            row_model=Plan,
        )
        self._attach_sessions(plans=[inserted_plan])
        return inserted_plan

    def _approve_place_as_shoot_location(
        self, *, plan: Plan, poi_id: str
    ) -> Plan:
        """Store a landmark as a `planner.shoot_location` and make it the plan's approved location.

        `confirm_shoot_schedule` calls this when the confirmed schedule names
        a landmark: the user already chose the place, so no cards are built.
        `planner.approve_shoot_location` stores the place's `caches.poi` id
        with no label (a landmark has no card), sets the new location on the
        plan's current pairing, and moves the plan to `approved`, all in one
        call so a failure leaves no location row that the plan does not use.
        The place's name, coordinates, and photo stay on the `caches.poi` row
        and are joined in when the location is read.

        Args:
            plan: The plan whose location is approved.
            poi_id: The `caches.poi` row of the landmark.

        Returns:
            The plan with its new approved location.

        Raises:
            PlanNotFound: The plan has no current pairing to set the location on.
        """
        approved_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.approve_shoot_location",
            parameters={
                "_plan_id": plan.plan_id,
                "_poi_id": poi_id,
                "_label": None,
                "_approved_at": self._clock(),
            },
            row_model=Plan,
        )
        if approved_plan is None:
            raise PlanNotFound
        return approved_plan

    def _load_plan(self, *, plan_id: UUID) -> Plan:
        """Load one plan row by calling `planner.get_plan`.

        No row becomes `PlanNotFound` so the route can answer 404 without
        this class knowing about HTTP. Message rows are not loaded. The
        plan's sessions are attached so a caller can name one.

        Raises:
            PlanNotFound: No row has this id.
        """
        stored_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan",
            parameters={"_plan_id": plan_id},
            row_model=Plan,
        )
        if stored_plan is None:
            raise PlanNotFound
        self._attach_sessions(plans=[stored_plan])
        return stored_plan

    def _attach_sessions(self, *, plans: list[Plan]) -> None:
        """Set `sessions` on each plan from `planner.list_plan_sessions`.

        `sessions` is not a column on `planner.plan`. One call reads the sessions of
        every plan passed in, so the plans list does not run one query per
        plan. The sessions arrive oldest first, and that order is kept on each
        plan. Each session arrives with its `cost_usd`, which the stored function
        prices, so the session list can show it beside the title.

        Args:
            plans: The plans to fill. Each is changed in place.
        """
        plan_ids = [plan.plan_id for plan in plans]
        stored_sessions = self._db_service.call_sp_many(
            sp_name="planner.list_plan_sessions",
            parameters={"_plan_ids": plan_ids},
            row_model=Session,
        )
        for plan in plans:
            plan.sessions = [
                stored_session
                for stored_session in stored_sessions
                if stored_session.plan_id == plan.plan_id
            ]

    def _update_plan(self, *, plan: Plan) -> Plan:
        """Save the plan's state by calling `planner.update_plan`.

        One call writes the plan row, its current schedule version, and its
        current pairing. `created_at` and `user_request` stay as they were
        inserted. `plan_name` is written only while the stored title is still
        `Untitled`, so a title the person saved during a slow extraction or
        card search is not replaced by the name on this older copy. While the
        title is still `Untitled`, the name on this plan is the title Claude
        sent.

        Args:
            plan: The new state for a plan id that was already inserted.

        Returns:
            The row `planner.update_plan` returned, with the sessions of the plan
            that was passed in.

        Raises:
            PlanNotFound: No row has this id.
        """
        updated_plan = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan",
            parameters={
                "_plan_id": plan.plan_id,
                "_plan_status": plan.plan_status,
                "_failure_reason": plan.failure_reason,
                "_plan_name": plan.plan_name,
                "_shoot_schedule_status": plan.shoot_schedule_status,
                **build_shoot_schedule_column_arguments(
                    shoot_schedule=plan.shoot_schedule
                ),
                "_locality_id": plan.locality_id,
                "_poi_id": plan.poi_id,
                "_schedule_follow_ups_asked": plan.schedule_follow_ups_asked,
                "_schedule_failure_reason": plan.schedule_failure_reason,
                "_schedule_confirmed_at": plan.schedule_confirmed_at,
                "_shoot_location_id": (
                    plan.shoot_location.shoot_location_id
                    if plan.shoot_location is not None
                    else None
                ),
                "_location_approved_at": plan.location_approved_at,
                "_location_search_in_progress": plan.location_search_in_progress,
                "_scouting_failure_reason": plan.scouting_failure_reason,
            },
            row_model=Plan,
        )
        if updated_plan is None:
            raise PlanNotFound
        updated_plan.sessions = plan.sessions
        return updated_plan

    def _update_plan_as_failed(
        self,
        *,
        plan: Plan,
        run_error: Exception,
        failed_step: Literal["schedule", "scouting"],
    ) -> None:
        """Save the plan as `failed` when a step raises.

        A kill that stops the process never reaches this method, so the row
        stays at whatever was last committed. An exception Python can catch
        means the run is over, and the row should say `failed` instead of
        looking in progress. The reason is written on the plan, and also on the
        record that failed: the schedule version for a schedule step, or the
        current pairing for a card search. That way the history of a plan
        shows which version failed. The reason is the plain sentence from
        `failure_reason_for_step`, because the plan page shows it to the
        person; the exception itself reaches the API log when the caller
        raises it again. When the failure write itself raises, the original
        error is raised instead, and the row stays as it was.

        Args:
            plan: The plan to store as failed, including any schedule gathered
                before the step raised.
            run_error: The exception the step raised.
            failed_step: `schedule` when the schedule step raised, or
                `scouting` when the location card search raised.

        Raises:
            Exception: `run_error`, when the failure row cannot be written.
        """
        failure_reason = failure_reason_for_step(failed_step=failed_step)
        plan.location_search_in_progress = False
        plan_keeps_its_approved_location = (
            failed_step == "scouting" and plan.plan_status == "approved"
        )
        if plan_keeps_its_approved_location:
            # A search for a different location must not fail a plan that
            # already has one, so only the search's own state is written.
            plan.scouting_failure_reason = failure_reason
        else:
            plan.plan_status = "failed"
            plan.failure_reason = failure_reason
            if failed_step == "schedule":
                plan.shoot_schedule_status = "failed"
                plan.schedule_failure_reason = failure_reason
            else:
                plan.scouting_failure_reason = failure_reason
        # Any error from this write is replaced by `run_error`, because the
        # caller needs to see why the run stopped. The catch is broad on purpose.
        try:
            self._update_plan(plan=plan)
        except Exception:  # noqa: BLE001
            raise run_error from None
