"""HTTP routes for a plan.

A route is a URL the server answers. These functions are that edge: FastAPI
reads the URL and the JSON body, calls `PlanService`, and turns the
return value into the response. The functions do not run the agent or write
the plan. `main.py` builds one `PlanService` when the process starts
and stores it on the app. `PlanServiceDependency` in `plan_dependencies.py`
reads that instance so a route does not open a new Postgres connection, and
`OwnedPlanId` and `OwnedSessionId` there check that the caller owns the ids in
the URL. A new feature gets its
own router module and its own service, and `main.py` includes that router.

The functions are plain `def`, not `async def`. The Claude client, the
geocoder, and the Wikimedia Commons photo lookup block until the network
answers, and FastAPI runs a plain `def` route on a worker thread so that
wait does not freeze other requests.

The services raise plain exceptions for a missing plan, a missing session, or a
request the plan cannot take. `plan_error_handlers.py` turns those into 404 and
409 responses, so the routes below do not catch them.

A plan has one or more sessions. A plan action that writes into a session, such as
confirming the schedule or approving a card, has both ids in its path,
`/plans/{plan_id}/sessions/{session_id}/...`, checks that the session belongs to the
plan, and returns the session as a `SessionDetail`. Reading a session and sending it a
message are not plan routes: every session, with or without a plan, uses
`/sessions/{session_id}/messages` in `session_router.py`.
"""

from datetime import date, time
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator

from backend.api.person_dependencies import ClientClockDependency, PersonIdDependency
from backend.api.plan_dependencies import (
    OwnedSessionId,
    OwnedPlanId,
    PlanServiceDependency,
)
from backend.schemas.models import (
    AddressSuggestion,
    Session,
    SessionDetail,
    SessionName,
    PhotoDisplayMode,
    Plan,
    PlanName,
    ShootScheduleChange,
    ShootScheduleLocationEntry,
)
from backend.schemas.plan_description_models import PlanDescriptionUpdate
from backend.schemas.plan_search_models import PlanSearchRow

plans_router = APIRouter(prefix="/plans", tags=["Plans"])


class CreatePlanBody(BaseModel):
    """JSON body for `POST /api/plans`.

    Pydantic rejects a missing or empty `user_request` before any model
    call, so a blank sentence never creates a plan.
    """

    user_request: str = Field(min_length=1, max_length=2000)


class CreateSessionBody(BaseModel):
    """JSON body for `POST /api/plans/{plan_id}/sessions`.

    `session_name` is optional. The New button sends none and the session starts as
    `New Session`. The Scout locations button sends `Scout Locations`. Pydantic
    removes surrounding spaces and rejects a blank title.
    """

    session_name: SessionName | None = None


class BuildLocationOptionsBody(BaseModel):
    """JSON body for `POST /api/plans/{plan_id}/sessions/{session_id}/build-location-options`.

    The whole body is optional. The plan page's Scout Locations buttons send
    none, and the search uses the schedule alone. The session's "Scout in a new
    session" button sends `user_request`, the words the user typed in the old
    session, so the new session's cards match them.
    """

    user_request: str | None = Field(default=None, min_length=1, max_length=500)


class UpdatePlanNameBody(BaseModel):
    """JSON body for `PATCH /api/plans/{plan_id}`.

    Pydantic rejects a missing title, removes surrounding spaces, and
    rejects a title that is empty after that, so a blank rename does not
    replace the stored name.
    """

    plan_name: PlanName


class EditShootScheduleBody(BaseModel):
    """JSON body for `PATCH /api/plans/{plan_id}/shoot-schedule`.

    The Overview tab sends only what the person changed with a pencil: the
    subject, the date, or the start and end time. Every field is optional, and
    a field left out keeps its stored value. The place is not accepted here,
    because a new place changes the plan's location and goes through Scout or
    the session. The two clock times are one window, so they must arrive together:
    a start with no end, or an end with no start, would store half a window.
    A body with no field at all is rejected, because it would save nothing.

    Attributes:
        subject: What the person will photograph, with surrounding spaces
            removed. Blank is rejected, so a blank edit cannot erase it.
        shoot_date: The calendar date of the shoot in the shoot city.
        window_start_local: Clock time the shoot starts, with no timezone.
        window_end_local: Clock time the shoot ends, with no timezone.
    """

    subject: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ] | None = None
    shoot_date: date | None = None
    window_start_local: time | None = None
    window_end_local: time | None = None

    @model_validator(mode="after")
    def require_a_change_and_a_whole_time_window(self) -> Self:
        """Reject a body that changes nothing or sends half of a time window.

        Returns:
            This body when it has at least one field and either both clock
            times or neither.

        Raises:
            ValueError: No field was sent, or only one clock time was sent.
        """
        sent_fields = [
            field_value
            for field_value in (
                self.subject,
                self.shoot_date,
                self.window_start_local,
                self.window_end_local,
            )
            if field_value is not None
        ]
        if not sent_fields:
            raise ValueError("send at least one field to change")
        sends_only_one_clock_time = (self.window_start_local is None) != (
            self.window_end_local is None
        )
        if sends_only_one_clock_time:
            raise ValueError("send window_start_local and window_end_local together")
        return self

    def to_shoot_schedule_change(self) -> ShootScheduleChange:
        """Turn the body into the change `PlanService` merges onto the schedule.

        Returns:
            A `ShootScheduleChange` holding only the fields this body sent.
        """
        return ShootScheduleChange(
            subject=self.subject,
            shoot_date=self.shoot_date,
            window_start_local=self.window_start_local,
            window_end_local=self.window_end_local,
        )


class SetPlanArchivedBody(BaseModel):
    """JSON body for `POST /api/plans/{plan_id}/archive`.

    `is_archived` is true when the user archives the plan and false when
    the user restores it.
    """

    is_archived: bool


class SetPhotoDisplayModeBody(BaseModel):
    """JSON body for `PUT /api/plans/{plan_id}/photo-display-mode`.

    `photo_display_mode` is `city`, `location`, `custom`, or `default`. Pydantic rejects
    any other value before the plan service runs. `custom` on a plan with no
    uploaded picture is stored as is, and the screen shows the city photo until
    a picture is uploaded, the same way `location` falls back when the place has
    no photo. `default` shows the placeholder with no photo.
    """

    photo_display_mode: PhotoDisplayMode


class SetRippleShotsBody(BaseModel):
    """JSON body for `PUT /api/plans/{plan_id}/ripple-shots`.

    `ripple_shots` is true to shift the later shots automatically when a
    scheduled shot moves or is resized, and false to ask first.
    """

    ripple_shots: bool


# The `Plan` fields the plans list never shows. The description is up to 10,000
# characters of text plus its editor state, the sessions come with a cost each, and
# the chosen location carries an address, coordinates and a photo address of
# which the list uses only the name (to search by it). With hundreds of plans
# these were most of the response, and the plans page and the sidebar both
# downloaded it. The plan's own page reads them from `GET /api/plans/{plan_id}`.
PLAN_LIST_EXCLUDED_FIELDS = {
    "sessions": True,
    "description_json": True,
    "description_text": True,
    "shoot_location": {
        "shoot_location_id",
        "plan_id",
        "poi_id",
        "sublocality",
        "neighborhood",
        "formatted_address",
        "label",
        "latitude",
        "longitude",
        "photo_url",
        "created_at",
    },
}


@plans_router.get(
    path="",
    response_model=list[Plan],
    response_model_exclude={"__all__": PLAN_LIST_EXCLUDED_FIELDS},
)
def list_plans(
    *,
    person_id: PersonIdDependency,
    plan_service: PlanServiceDependency,
) -> list[Plan]:
    """Return the plans of the person in `X-Person-Id`, without the fields the list does not show.

    The screen lists these rows in both the list view and the card view.
    `PlanService.list_plans` reads `planner.plan`. It does not
    start a model call. `PLAN_LIST_EXCLUDED_FIELDS` are left out of the
    response, so the list stays small as the number of plans grows.

    Args:
        person_id: The person from the `X-Person-Id` header.
        plan_service: The process-wide plan service.

    Returns:
        That person's plans, earliest shoot date first, with undated plans last.
    """
    return plan_service.list_plans(person_id=person_id)


@plans_router.patch(path="/{plan_id}", response_model=Plan)
def update_plan_name(
    *,
    plan_id: OwnedPlanId,
    body: UpdatePlanNameBody,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Replace one plan's title and return the stored row.

    The plans screen calls this when the user finishes editing the name.
    `PlanService.update_plan_name` writes only `plan_name`. A
    missing id is HTTP 404. A blank title never reaches this function:
    `UpdatePlanNameBody` rejects it first.

    Args:
        plan_id: The plan whose title is changing.
        body: The JSON body. `plan_name` is the new title.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan with the new title.
    """
    return plan_service.update_plan_name(
        plan_id=plan_id,
        plan_name=body.plan_name,
    )


@plans_router.patch(path="/{plan_id}/shoot-schedule", response_model=Plan)
def edit_shoot_schedule(
    *,
    plan_id: OwnedPlanId,
    body: EditShootScheduleBody,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Change a plan's subject, date, or time and return the plan.

    The Overview tab calls this when the person saves a pencil edit, so a small
    change does not need a session with Claude. `PlanService.edit_shoot_schedule`
    adds a new confirmed schedule version, keeps the old one as history, and
    keeps the approved location. A plan that is archived, over, failed, still
    collecting its schedule, or searching for locations, a date that has
    already passed, and a change that matches the stored schedule are all
    HTTP 409, with the reason in `detail`.

    Args:
        plan_id: The plan whose schedule is changing.
        body: The JSON body. Each field sent replaces the stored value.
        plan_service: The process-wide plan service.

    Returns:
        The plan with the new schedule as its current one.
    """
    return plan_service.edit_shoot_schedule(
        plan_id=plan_id,
        shoot_schedule_change=body.to_shoot_schedule_change(),
    )


@plans_router.post(path="/{plan_id}/entered-location", response_model=Plan)
def enter_shoot_location(
    *,
    plan_id: OwnedPlanId,
    address_suggestion: AddressSuggestion,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Make an address the person picked the plan's approved location.

    The Enter Location box on the Overview calls this after the person picks a
    suggestion from `GET /api/places/addresses`. The body is that suggestion
    as it was returned. `PlanService.enter_shoot_location` stores it as a
    landmark, saves a new confirmed schedule version for it, and approves it,
    so the plan skips scouting. While the plan is still collecting its first
    schedule, the address becomes the schedule's place instead, and the session
    asks for whatever is still missing. A plan that is archived, over, failed,
    or searching for locations, an address that cannot be stored, and a place
    that leaves the shoot in the past are all HTTP 409, with the reason in
    `detail`.

    Args:
        plan_id: The plan whose location the person entered.
        address_suggestion: The JSON body: the suggestion the person picked.
        plan_service: The process-wide plan service.

    Returns:
        The plan with the address as its approved location, or as its
        schedule's place while the schedule is still collected.
    """
    return plan_service.enter_shoot_location(
        plan_id=plan_id, address_suggestion=address_suggestion
    )


@plans_router.delete(path="/{plan_id}", status_code=204)
def delete_plan(
    *,
    plan_id: OwnedPlanId,
    plan_service: PlanServiceDependency,
) -> Response:
    """Delete one plan, its session, and its location cards.

    The plans screen calls this after the user confirms. Cached cities and
    landmarks stay. A missing id is HTTP 404. The response has no body.

    Args:
        plan_id: The plan the user confirmed for deletion.
        plan_service: The process-wide plan service.

    Returns:
        An empty 204 response.
    """
    plan_service.delete_plan(plan_id=plan_id)
    return Response(status_code=204)


@plans_router.post(path="/{plan_id}/archive", response_model=Plan)
def set_plan_archived(
    *,
    plan_id: OwnedPlanId,
    body: SetPlanArchivedBody,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Archive one plan, or put an archived plan back in the list.

    The plans screen calls this from the archive icon. The session and the
    location cards stay. A missing id is HTTP 404.

    Args:
        plan_id: The plan the user archived or restored.
        body: The JSON body. `is_archived` is the flag to store.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan with the new flag.
    """
    return plan_service.set_plan_archived(
        plan_id=plan_id,
        is_archived=body.is_archived,
    )


@plans_router.put(path="/{plan_id}/photo-display-mode", response_model=Plan)
def set_plan_photo_display_mode(
    *,
    plan_id: OwnedPlanId,
    body: SetPhotoDisplayModeBody,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Store which photo the plan screen's hero shows.

    The screen's toggle calls this. The mode is saved on the plan, so the
    same photo shows on every view and every later visit. A missing id is
    HTTP 404.

    Args:
        plan_id: The plan whose hero photo the user changed.
        body: The JSON body. `photo_display_mode` is `city`, `location`, `custom`, or `default`.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan with the new mode and both photo URLs.
    """
    return plan_service.set_plan_photo_display_mode(
        plan_id=plan_id,
        photo_display_mode=body.photo_display_mode,
    )


@plans_router.put(path="/{plan_id}/ripple-shots", response_model=Plan)
def set_plan_ripple_shots(
    *,
    plan_id: OwnedPlanId,
    body: SetRippleShotsBody,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Store whether this plan's Shoot Day shifts later shots automatically.

    The Ripple shots switch on the Shoot Day tab calls this. The value is saved
    on the plan, so every visit and every device uses the same behavior. A
    missing id is HTTP 404.

    Args:
        plan_id: The plan whose switch the user flipped.
        body: The JSON body. `ripple_shots` is true or false.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan with the new value.
    """
    return plan_service.set_plan_ripple_shots(
        plan_id=plan_id,
        ripple_shots=body.ripple_shots,
    )


@plans_router.put(path="/{plan_id}/description", response_model=Plan)
def set_plan_description(
    *,
    plan_id: OwnedPlanId,
    body: PlanDescriptionUpdate,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Store the plan's description, or remove it when its text is blank.

    The Overview tab's description editor calls this when the person presses
    Save. An editor state without a `root`, or one that is too large, is a 422.
    A missing id is HTTP 404.

    Args:
        plan_id: The plan whose description the person saved.
        body: The JSON body. `description_json` is the editor state and
            `description_text` is the same content as plain text.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan with the new description.
    """
    return plan_service.set_plan_description(
        plan_id=plan_id,
        plan_description_update=body,
    )


@plans_router.post(path="", response_model=SessionDetail)
def create_plan(
    *,
    body: CreatePlanBody,
    person_id: PersonIdDependency,
    client_clock: ClientClockDependency,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Start a plan for the person in `X-Person-Id` and return the session screen's payload.

    The route hands `user_request` to `PlanService.create_plan`. That method
    extracts `ShootSchedule`, resolves the place, and either stores a follow-up
    question or builds the location cards, so a non-HTTP caller uses the same
    path. `get_plan_session` then loads the turns, token sums, USD cost, and
    location cards of the plan's first session, the one the insert created. `Plan`
    alone does not hold those.

    Args:
        body: The JSON body. `user_request` is the shoot sentence.
        person_id: The person from the `X-Person-Id` header. The plan
            belongs to them.
        client_clock: The visitor's time and timezone from the
            `X-Client-Time` and `X-Client-Timezone` headers, or None.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan, its turns, the token totals with their USD cost,
        and the location cards.
    """
    plan = plan_service.create_plan(
        user_request=body.user_request,
        person_id=person_id,
        client_clock=client_clock,
    )
    return plan_service.get_plan_session(
        plan_id=plan.plan_id,
        session_id=plan.sessions[0].session_id,
    )


@plans_router.post(
    path="/{plan_id}/sessions/{session_id}/confirm-shoot-schedule",
    response_model=SessionDetail,
)
def confirm_shoot_schedule(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Confirm the collected shoot schedule without building any cards.

    The session screen shows a schedule summary with a Confirm button while the
    schedule is `schedule_collected`. This route only records the
    confirmation and moves the plan to `location_scouting`. It is the plan's
    first confirmation, and a later change goes through a schedule proposal.
    The screen then calls `POST .../build-location-options` to build the cards.

    Args:
        plan_id: The plan whose schedule the user confirmed.
        session_id: The session the confirmation is stored under.
        plan_service: The process-wide plan service.

    Returns:
        The session at `location_scouting`.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        ReplyRejected: The plan is archived, or the schedule is not
            `schedule_collected` (HTTP 409).
    """
    return plan_service.confirm_shoot_schedule(plan_id=plan_id, session_id=session_id)


@plans_router.post(
    path=(
        "/{plan_id}/sessions/{session_id}"
        "/shoot-schedule-proposals/{proposed_shoot_schedule_id}/approve"
    ),
    response_model=SessionDetail,
)
def approve_shoot_schedule_proposal(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    proposed_shoot_schedule_id: UUID,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Make a proposed schedule version the plan's new confirmed schedule.

    This is the Approve button on a proposal card. The server confirms the
    schedule version stored when Claude proposed it, as the card showed it, and
    never reads values from the browser. The plan keeps its stage, except that a changed
    city or named place drops the approved location and sends the plan back to
    `location_scouting`.

    Args:
        plan_id: The plan whose schedule changes.
        session_id: The session whose turns the response carries.
        proposed_shoot_schedule_id: The proposed schedule version the user
            approved.
        plan_service: The process-wide plan service.

    Returns:
        The session with the plan showing the new schedule.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        ReplyRejected: The plan is archived, has failed, or has a search
            running, or the version is not a `proposed` version of this plan
            (HTTP 409).
    """
    return plan_service.approve_shoot_schedule_proposal(
        plan_id=plan_id,
        session_id=session_id,
        proposed_shoot_schedule_id=proposed_shoot_schedule_id,
    )


@plans_router.get(
    path="/{plan_id}/shoot-schedule-locations",
    response_model=list[ShootScheduleLocationEntry],
)
def list_shoot_schedule_locations(
    *,
    plan_id: OwnedPlanId,
    plan_service: PlanServiceDependency,
) -> list[ShootScheduleLocationEntry]:
    """Return the plan's versions the user can see and go back to.

    Each entry pairs one confirmed schedule with the location that went with
    it, newest first. The `current` entry is the one the plan shows.

    Args:
        plan_id: The plan whose history to read.
        plan_service: The process-wide plan service.

    Returns:
        The current pairing and every earlier pairing of a confirmed schedule.
    """
    return plan_service.list_shoot_schedule_locations(plan_id=plan_id)


@plans_router.post(
    path=(
        "/{plan_id}/sessions/{session_id}"
        "/shoot-schedule-locations/{shoot_schedule_location_id}/restore"
    ),
    response_model=SessionDetail,
)
def restore_shoot_schedule_location(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    shoot_schedule_location_id: UUID,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Bring an earlier schedule and its location back as the current ones.

    The restored pairing keeps its own confirmed schedule and location, so no
    new scouting is needed. The version shown before stays in the history.

    Args:
        plan_id: The plan whose history the user picked from.
        session_id: The session whose turns the response carries.
        shoot_schedule_location_id: The pairing to bring back.
        plan_service: The process-wide plan service.

    Returns:
        The session with the restored version shown.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        ReplyRejected: The plan is archived, a search is running, or the
            pairing is not an earlier confirmed version of this plan (HTTP 409).
    """
    return plan_service.restore_shoot_schedule_location(
        plan_id=plan_id,
        session_id=session_id,
        shoot_schedule_location_id=shoot_schedule_location_id,
    )


@plans_router.post(path="/{plan_id}/sessions", response_model=Session)
def create_session(
    *,
    plan_id: OwnedPlanId,
    body: CreateSessionBody,
    plan_service: PlanServiceDependency,
) -> Session:
    """Add a new session to the plan and return it.

    The session rail's New button and the Scout locations button call this. Every
    call adds a session, because a plan can have as many sessions as the user opens,
    and no session is special. The new session is empty. The screen opens it at once,
    and a search or a message then writes its turns under the returned id.

    Args:
        plan_id: The plan the new session belongs to.
        body: The JSON body. `session_name` is the title, or None for
            `New Session`.
        plan_service: The process-wide plan service.

    Returns:
        The stored session.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        ReplyRejected: The plan is archived (HTTP 409).
    """
    if body.session_name is None:
        return plan_service.create_session(plan_id=plan_id)
    return plan_service.create_session(plan_id=plan_id, session_name=body.session_name)


@plans_router.post(
    path="/{plan_id}/sessions/{session_id}/build-location-options",
    response_model=SessionDetail,
)
def build_location_options(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    plan_service: PlanServiceDependency,
    body: BuildLocationOptionsBody | None = None,
) -> SessionDetail:
    """Build the location cards for a plan whose schedule is confirmed.

    Call this after `confirm-shoot-schedule`, from the Scout different
    location button on a plan that already has an approved location, or from
    the session's "Scout in a new session" button. The plan keeps an approved
    location and its stage until the user approves a card. A plan whose search
    is already marked in progress is accepted too, so a search that crashed can
    be started again. Each session holds one set of cards.

    Args:
        plan_id: The plan whose cards to build.
        session_id: The session the search writes its turns under.
        plan_service: The process-wide plan service.
        body: The optional JSON body. `user_request` steers the search with
            the user's words.

    Returns:
        The session after the card search, including the cards.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        ReplyRejected: The plan is archived, its schedule is not confirmed,
            or a location was already approved from this session (HTTP 409).
    """
    user_request = None if body is None else body.user_request
    return plan_service.build_location_options(
        plan_id=plan_id, session_id=session_id, user_request=user_request
    )


@plans_router.get(path="/{plan_id}", response_model=Plan)
def get_plan(
    *,
    plan_id: OwnedPlanId,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Return one plan with the sessions it owns.

    The plan screen calls this to find the `session_id` to open, then reads that
    session's turns with `GET /sessions/{session_id}/messages`.

    Args:
        plan_id: The id returned when the plan was created.
        plan_service: The process-wide plan service.

    Returns:
        The stored plan, with `sessions` oldest first.
    """
    return plan_service.get_plan(plan_id=plan_id)


@plans_router.get(path="/{plan_id}/same-day-plans", response_model=list[PlanSearchRow])
def list_same_day_plans(
    *,
    plan_id: OwnedPlanId,
    plan_service: PlanServiceDependency,
) -> list[PlanSearchRow]:
    """Return the person's other confirmed shoots on this plan's shoot day.

    The schedule confirmation card and the Overview call this to warn the
    person that another shoot is already booked that day. It only informs:
    confirming is never blocked. A plan with no date gets an empty list.

    Args:
        plan_id: The plan whose shoot day is checked.
        plan_service: The process-wide plan service.

    Returns:
        The other plans on that day, earliest start first.
    """
    return plan_service.list_other_confirmed_plans_on_same_day(plan_id=plan_id)


@plans_router.post(
    path="/{plan_id}/sessions/{session_id}/location-options/retry",
    response_model=SessionDetail,
)
def retry_location_options(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Search again for location slots that are unresolved or empty.

    A missing id is HTTP 404. A plan whose slots all hold a visible card
    is HTTP 409, because there is nothing for the search to fill.

    Args:
        plan_id: The plan whose visible cards are short of a full set.
        session_id: The session the search writes its turns under.
        plan_service: The process-wide plan service.

    Returns:
        The session after the retry, including the new cards.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        LocationOptionRejected: Every slot already has a visible card
            (HTTP 409).
    """
    return plan_service.retry_location_options(plan_id=plan_id, session_id=session_id)


@plans_router.post(
    path="/{plan_id}/sessions/{session_id}/location-options/{location_option_id}/approve",
    response_model=SessionDetail,
)
def approve_location_option(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    location_option_id: str,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Approve one location card and make its place the plan's location.

    A plan that already has an approved location takes the new one too, from any
    session: whoever approves last wins. The earlier location stays in the plan's
    history. The screen asks the user to confirm before it calls this route.

    Args:
        plan_id: The plan that owns the card.
        session_id: The session whose turns the response carries.
        location_option_id: The card to approve.
        plan_service: The process-wide plan service.

    Returns:
        The session after approval.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        LocationOptionNotFound: No card has this id (HTTP 404).
        LocationOptionRejected: The card cannot be approved (it is outdated,
            in another session, or this session already approved a card), a location
            search is running, or another tab approved first (HTTP 409).
    """
    return plan_service.approve_location_option(
        plan_id=plan_id,
        session_id=session_id,
        location_option_id=location_option_id,
    )


@plans_router.post(
    path="/{plan_id}/sessions/{session_id}/location-options/{location_option_id}/reject",
    response_model=SessionDetail,
)
def reject_location_option(
    *,
    plan_id: OwnedPlanId,
    session_id: OwnedSessionId,
    location_option_id: str,
    plan_service: PlanServiceDependency,
) -> SessionDetail:
    """Reject one location card and fill its slot with a different place.

    Args:
        plan_id: The plan that owns the card.
        session_id: The session whose turns the response carries.
        location_option_id: The card to reject.
        plan_service: The process-wide plan service.

    Returns:
        The session after the replacement search, including the new card.

    Raises:
        PlanNotFound: No plan has this id (HTTP 404).
        LocationOptionNotFound: No card has this id (HTTP 404).
        LocationOptionRejected: The card cannot be rejected, or a location
            search is running (HTTP 409).
    """
    return plan_service.reject_location_option(
        plan_id=plan_id,
        session_id=session_id,
        location_option_id=location_option_id,
    )
