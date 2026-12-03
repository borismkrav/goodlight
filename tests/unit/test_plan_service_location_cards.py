"""Checks how `PlanService` confirms schedule and revises the location cards.
"""

from datetime import UTC, datetime

import pytest

from backend.plan.plan_location_service import LocationOptionRejected
from backend.plan.plan_failure_reason import SCOUTING_STEP_FAILURE_REASON
from backend.plan.plan_service import ReplyRejected
from backend.schemas.models import LocationOptionCard, ShootLocation
from tests.unit.plan_service_support import (
    SESSION_ID,
    PERSON_ID,
    SCOUT_SESSION_ID,
    SHOOT_LOCATION_ID,
    RecordingClaude,
    RecordingDb,
    RecordingPlanLocation,
    RecordingShootSchedule,
    build_plan_service,
    plan_at_schedule_collected,
)


def _pending_card() -> LocationOptionCard:
    """Return one ready card that still waits for the user's choice."""
    return LocationOptionCard(
        location_option_id="card-1",
        position=1,
        location_option_name="Vizcaya",
        selection_status="pending",
        card_state="ready",
    )


def test_revising_location_options_replaces_the_cards_and_leaves_the_schedule() -> None:
    """A revision on a submitted draft replaces the cards and leaves the schedule.

    Extraction does not run again, so a sentence such as "somewhere
    quieter" cannot overwrite the stored city.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    recording_plan_location.cards = [_pending_card()]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
        recording_plan_location=recording_plan_location,
    )
    collected_plan = plan_service.create_plan(
        user_request="Architecture in Lisbon tomorrow",
        person_id=PERSON_ID,
    )
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)
    plan_service.build_location_options(
        plan_id=collected_plan.plan_id, session_id=SCOUT_SESSION_ID
    )
    stored_plan = plan_service.get_plan(plan_id=collected_plan.plan_id)
    stored_schedule = stored_plan.shoot_schedule

    revised_plan = plan_service.revise_location_options(
        plan_id=stored_plan.plan_id,
        session_id=SCOUT_SESSION_ID,
        user_message="somewhere quieter",
    )

    assert "revise_location_options" in call_order
    assert shoot_planning.user_requests == ["Architecture in Lisbon tomorrow"]
    assert revised_plan.shoot_schedule == stored_schedule
    assert revised_plan.plan_status == "draft_submitted"
    assert revised_plan.locality_id == stored_plan.locality_id


def test_confirm_shoot_schedule_does_not_build_location_options() -> None:
    """Confirming the schedule moves to `location_scouting` and runs no card search.

    The user pressed Confirm on the schedule summary, so no extraction runs.
    The screen starts the search with a second call.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)
    stored_plan = plan_service.get_plan(plan_id=collected_plan.plan_id)

    assert "extract_schedule" not in call_order
    assert "build_location_options" not in call_order
    assert stored_plan.plan_status == "location_scouting"
    assert stored_plan.shoot_schedule_status == "confirmed"
    assert stored_plan.location_search_in_progress is False
    assert stored_plan.shoot_schedule == collected_plan.shoot_schedule
    assert shoot_planning.user_requests == []


def test_build_location_options_ends_at_draft_submitted() -> None:
    """Building the cards for confirmed schedule runs the search and submits the draft."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)

    plan_service.build_location_options(
        plan_id=collected_plan.plan_id, session_id=SCOUT_SESSION_ID
    )
    stored_plan = plan_service.get_plan(plan_id=collected_plan.plan_id)

    assert "extract_schedule" not in call_order
    assert "build_location_options" in call_order
    assert stored_plan.plan_status == "draft_submitted"
    assert stored_plan.shoot_schedule == collected_plan.shoot_schedule
    assert shoot_planning.user_requests == []


def test_confirm_shoot_schedule_stores_the_confirmation_before_the_intro() -> None:
    """Confirming stores a `shoot_schedule_confirmed` turn that copies the schedule.

    The copy keeps the session showing what was confirmed even if the stored
    schedule change later. The location intro follows it.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    recording_claude = RecordingClaude(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)
    assert recording_claude.recorded_message_kinds == ["shoot_schedule_confirmed"]

    plan_service.build_location_options(
        plan_id=collected_plan.plan_id, session_id=SCOUT_SESSION_ID
    )
    assert recording_claude.recorded_message_kinds == [
        "shoot_schedule_confirmed",
        "location_options_intro",
    ]
    assert collected_plan.shoot_schedule is not None
    assert recording_claude.recorded_message_payloads[0] == collected_plan.shoot_schedule.model_dump(
        mode="json"
    )
    assert recording_claude.recorded_message_payloads[1] is None
    assert recording_claude.recorded_messages[0].startswith("Shoot schedule confirmed.")


def test_confirm_shoot_schedule_rejects_a_plan_that_is_not_at_schedule_collected() -> None:
    """A plan still asking a question has no complete schedule to confirm."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    waiting_plan = plan_at_schedule_collected().model_copy(
        update={"shoot_schedule_status": "gathering_schedule"}
    )
    recording_db.inserted_plans.append(waiting_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(ReplyRejected):
        plan_service.confirm_shoot_schedule(
            plan_id=waiting_plan.plan_id, session_id=SESSION_ID
        )

    assert "build_location_options" not in call_order


def test_confirming_a_landmark_schedule_approves_the_landmark_as_the_location() -> None:
    """A schedule that names a landmark is approved with that landmark, and no cards are built.

    The user already chose the place, so the plan goes straight to
    `approved`. The location points at the landmark's `caches.poi` row and
    has no label, because no card was written for it.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    landmark_plan = plan_at_schedule_collected().model_copy(
        update={"poi_id": "poi-vizcaya"}
    )
    recording_db.inserted_plans.append(landmark_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    confirmed_session = plan_service.confirm_shoot_schedule(
        plan_id=landmark_plan.plan_id, session_id=SESSION_ID
    )

    (stored_location,) = recording_db.inserted_shoot_locations
    assert stored_location.poi_id == "poi-vizcaya"
    assert stored_location.label is None
    assert "approve_shoot_location" in call_order
    assert "build_location_options" not in call_order
    assert confirmed_session.plan.plan_status == "approved"
    assert confirmed_session.plan.shoot_schedule_status == "confirmed"


def test_build_location_options_scouts_a_plan_that_names_a_landmark() -> None:
    """A landmark plan can be scouted, and the landmark stays its stage and location until a card is approved."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    landmark_plan = plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "approved",
            "shoot_schedule_status": "confirmed",
            "poi_id": "poi-vizcaya",
        }
    )
    recording_db.inserted_plans.append(landmark_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    plan_service.build_location_options(
        plan_id=landmark_plan.plan_id, session_id=SCOUT_SESSION_ID
    )
    stored_plan = plan_service.get_plan(plan_id=landmark_plan.plan_id)

    assert "build_location_options" in call_order
    assert stored_plan.plan_status == "approved"
    assert stored_plan.poi_id == "poi-vizcaya"


def test_message_on_schedule_collected_corrects_the_schedule_without_building_cards() -> None:
    """A reply at `schedule_collected` extracts the schedule again and builds no cards.

    The user answered the confirmation card in the session instead of pressing
    Confirm, so the message is a correction to the stored schedule.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    stored_plan = plan_service.add_schedule_collection_message(
        plan_id=collected_plan.plan_id,
        session_id=SESSION_ID,
        message="make it sunset instead",
    )

    assert "extract_schedule" in call_order
    assert "build_location_options" not in call_order
    assert stored_plan.shoot_schedule_status == "schedule_collected"
    assert shoot_planning.user_requests == ["make it sunset instead"]


def test_approving_a_card_stores_the_place_as_the_shoot_location() -> None:
    """Approval stores a shoot location that points at the card's own place.

    The card set can be replaced by a later search, so the approved place must
    live in a row of its own. This is a city plan, so the schedule names no
    landmark: the location must store the card's `poi_id`, not the plan's,
    and read the name, coordinates, and photo from that `caches.poi` row. The
    location is stored before the plan update that points the current pairing
    at it.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    submitted_plan = plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "draft_submitted",
            "shoot_schedule_status": "confirmed",
            "poi_id": None,
        }
    )
    recording_db.inserted_plans.append(submitted_plan)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=recording_plan_location,
    )

    approved_session = plan_service.approve_location_option(
        plan_id=submitted_plan.plan_id,
        session_id=SCOUT_SESSION_ID,
        location_option_id="card-1",
    )

    (stored_location,) = recording_db.inserted_shoot_locations
    assert stored_location.location_name == "Vizcaya"
    assert stored_location.latitude == 25.74
    assert stored_location.photo_url == "https://example.test/vizcaya.jpg"
    assert stored_location.poi_id == "poi-vizcaya"
    assert stored_location.label == "Gardens"
    assert call_order.index("require_card_open_for_approval") < call_order.index(
        "approve_location_option"
    )
    approved_plan = approved_session.plan
    assert approved_plan.plan_status == "approved"
    assert approved_plan.shoot_location == stored_location
    assert approved_plan.location_approved_at is not None


def test_failed_card_search_records_the_reason_on_the_pairing() -> None:
    """A card search that raises fails the plan and names the pairing, not the schedule.

    The schedule was already confirmed, so it stays `confirmed`. The reason
    lands on `scouting_failure_reason`, which belongs to the pairing the search
    was run for.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(
            call_order=call_order, build_error=RuntimeError("search stopped")
        ),
    )
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)

    with pytest.raises(RuntimeError):
        plan_service.build_location_options(
            plan_id=collected_plan.plan_id, session_id=SCOUT_SESSION_ID
        )

    failed_plan = recording_db.updated_plans[-1]
    assert failed_plan.plan_status == "failed"
    assert failed_plan.shoot_schedule_status == "confirmed"
    assert failed_plan.scouting_failure_reason == SCOUTING_STEP_FAILURE_REASON
    assert failed_plan.schedule_failure_reason is None
    assert failed_plan.location_search_in_progress is False


def _approved_plan():
    """Return a plan whose schedule is confirmed and whose location is approved."""
    stored_at = datetime(year=2026, month=10, day=7, tzinfo=UTC)
    return plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "approved",
            "shoot_schedule_status": "confirmed",
            "schedule_confirmed_at": stored_at,
            "shoot_location": ShootLocation(
                shoot_location_id=SHOOT_LOCATION_ID,
                plan_id=plan_at_schedule_collected().plan_id,
                poi_id="poi-brooklyn-rooftop",
                location_name="Brooklyn rooftop",
                latitude=40.70,
                longitude=-73.99,
                created_at=stored_at,
            ),
            "location_approved_at": stored_at,
        }
    )


def test_scouting_on_an_approved_plan_keeps_the_location_and_the_stage() -> None:
    """A search for a different location changes nothing until a card is approved.

    The plan stays `approved` with its location while the search runs and after
    it finishes, so the sun chart and the hero photo never disappear.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    plan_service.build_location_options(
        plan_id=approved_plan.plan_id, session_id=SCOUT_SESSION_ID
    )

    assert "build_location_options" in call_order
    assert recording_db.updated_plans
    for saved_plan in recording_db.updated_plans:
        assert saved_plan.plan_status == "approved"
        assert saved_plan.shoot_location == approved_plan.shoot_location
        assert saved_plan.location_approved_at == approved_plan.location_approved_at
    assert recording_db.updated_plans[0].location_search_in_progress is True
    assert recording_db.updated_plans[-1].location_search_in_progress is False



def test_the_users_words_reach_the_location_search() -> None:
    """A search the user asked for in words uses them, so the first cards match.

    The session's "Scout in a new session" button sends what the user typed in the
    old session, such as "a cool architectural location".
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=recording_plan_location,
    )

    plan_service.build_location_options(
        plan_id=approved_plan.plan_id,
        session_id=SCOUT_SESSION_ID,
        user_request="a cool architectural location",
    )

    assert recording_plan_location.build_steerings == ["a cool architectural location"]

def test_a_failed_search_does_not_fail_an_approved_plan() -> None:
    """The plan keeps its location when the search for a different one raises."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(
            call_order=call_order, build_error=RuntimeError("search stopped")
        ),
    )

    with pytest.raises(RuntimeError):
        plan_service.build_location_options(
            plan_id=approved_plan.plan_id, session_id=SCOUT_SESSION_ID
        )

    last_saved_plan = recording_db.updated_plans[-1]
    assert last_saved_plan.plan_status == "approved"
    assert last_saved_plan.shoot_location == approved_plan.shoot_location
    assert last_saved_plan.location_search_in_progress is False
    assert last_saved_plan.scouting_failure_reason == SCOUTING_STEP_FAILURE_REASON


def test_a_session_that_approved_a_card_cannot_start_another_search() -> None:
    """The session's cards are finished once one is approved, so it takes no new search."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    recording_plan_location.cards = [
        _pending_card().model_copy(update={"selection_status": "approved"})
    ]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=recording_plan_location,
    )

    with pytest.raises(ReplyRejected):
        plan_service.build_location_options(
            plan_id=approved_plan.plan_id, session_id=SCOUT_SESSION_ID
        )

    assert "build_location_options" not in call_order


def test_approving_a_card_replaces_an_approved_location() -> None:
    """Whoever approves last wins: an approved plan takes the new location."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(call_order=call_order),
    )

    session = plan_service.approve_location_option(
        plan_id=approved_plan.plan_id,
        session_id=SCOUT_SESSION_ID,
        location_option_id="card-1",
    )

    assert "approve_location_option" in call_order
    assert session.plan.plan_status == "approved"
    assert session.plan.shoot_location is not None
    assert session.plan.shoot_location.location_name == "Vizcaya"


def test_approving_is_refused_while_a_search_runs() -> None:
    """A search in progress finishes first, so its cards and the plan stay in step."""

    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    searching_plan = _approved_plan().model_copy(
        update={"location_search_in_progress": True}
    )
    recording_db.inserted_plans.append(searching_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(call_order=call_order),
    )

    with pytest.raises(LocationOptionRejected):
        plan_service.approve_location_option(
            plan_id=searching_plan.plan_id,
            session_id=SCOUT_SESSION_ID,
            location_option_id="card-1",
        )

    assert "approve_location_option" not in call_order


def test_an_approval_that_finds_the_card_changed_stores_nothing() -> None:
    """When the one approval call finds the card already taken, nothing is stored.

    `planner.approve_location_option` approves the card and stores its place
    in one call. When another tab approved first, it returns no row, so the
    user is told to reload and the plan keeps the location it had.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.card_changed_before_approval = True
    approved_plan = _approved_plan()
    recording_db.inserted_plans.append(approved_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(call_order=call_order),
    )

    with pytest.raises(LocationOptionRejected):
        plan_service.approve_location_option(
            plan_id=approved_plan.plan_id,
            session_id=SCOUT_SESSION_ID,
            location_option_id="card-1",
        )

    assert "approve_location_option" in call_order
    assert recording_db.inserted_shoot_locations == []
