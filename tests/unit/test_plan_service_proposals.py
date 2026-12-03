"""Checks how `PlanService` proposes and approves a schedule change.

A message in a session never changes a plan's stage or schedule. Claude proposes a
change, which is stored as a `proposed` schedule version, the session shows a card,
and only the Approve button makes that version the confirmed one. These tests use the recording fakes, so they check which stored
functions `PlanService` calls and what it returns. They do not open Postgres.
`database/migrations/planner/functions/R__planner.approve_shoot_schedule_proposal.sql`
is checked against a real database separately.
"""

from datetime import time
from uuid import UUID

import pytest

from backend.agent.agent_service import AgentSession
from backend.plan.plan_service import (
    PlanService,
    ReplyRejected,
    ScheduleChangeRejected,
    build_schedule_applied_text,
)
from backend.schemas.models import (
    ChoiceOffer,
    ChoiceOption,
    NewSessionScoutOffer,
    Plan,
    ShootSchedule,
    ShootScheduleChange,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    PLAN_ID,
    PROPOSED_SHOOT_SCHEDULE_ID,
    RESOLVED_TOMORROW,
    RecordingClaude,
    RecordingDb,
    RecordingPlaceResolution,
    RecordingPlanLocation,
    RecordingShootSchedule,
    build_plan_service,
    plan_at_schedule_collected,
)


def _confirmed_plan(**plan_fields: object) -> Plan:
    """Return a plan whose first schedule is confirmed and whose location is being scouted.

    The schedule is architecture in Lisbon on `RESOLVED_TOMORROW` from 16:00 to
    18:00, and the city is the cached `city-1`.

    Args:
        **plan_fields: `Plan` fields that replace these defaults.
    """
    return plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "location_scouting",
            "shoot_schedule_status": "confirmed",
            **plan_fields,
        }
    )


def _service_holding(
    *,
    plan: Plan,
    place_resolution: RecordingPlaceResolution | None = None,
) -> tuple[PlanService, RecordingDb, RecordingClaude, RecordingPlanLocation, list[str]]:
    """Build a plan service whose database holds one stored plan.

    Args:
        plan: The plan the fake database returns.
        place_resolution: The place fake. A new one is built when omitted.

    Returns:
        The service, the fake database, the session fake, the location fake, and the
        shared call order.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.inserted_plans.append(plan)
    recording_claude = RecordingClaude(call_order=call_order)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        place_resolution=place_resolution,
        recording_plan_location=recording_plan_location,
    )
    return (
        plan_service,
        recording_db,
        recording_claude,
        recording_plan_location,
        call_order,
    )


def test_a_proposal_holds_the_complete_schedule_and_changes_nothing_on_the_plan() -> None:
    """The stored schedule is the current one with the change applied, not a patch.

    The plan row is not written: a proposal waits for the Approve button.
    """
    plan_service, recording_db, _, _, call_order = _service_holding(plan=_confirmed_plan())

    proposal = plan_service.propose_schedule_change(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_change=ShootScheduleChange(
            window_start_local=time(hour=17), window_end_local=time(hour=19)
        ),
    )

    assert proposal.shoot_schedule_status == "proposed"
    assert proposal.proposed_in_session_id == SESSION_ID
    assert proposal.locality_id == "city-1"
    assert proposal.shoot_schedule.window_start_local == time(hour=17)
    assert proposal.shoot_schedule.window_end_local == time(hour=19)
    assert proposal.shoot_schedule.subject == "architecture"
    assert proposal.shoot_schedule.shoot_date == RESOLVED_TOMORROW
    assert recording_db.inserted_proposals == [proposal]
    assert "update_plan" not in call_order


def test_a_proposal_is_refused_before_the_first_schedule_is_confirmed() -> None:
    """A plan still collecting its schedule has no confirmed schedule to change."""
    plan_service, recording_db, _, _, _ = _service_holding(
        plan=plan_at_schedule_collected()
    )

    with pytest.raises(ScheduleChangeRejected, match="no confirmed shoot schedule"):
        plan_service.propose_schedule_change(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_change=ShootScheduleChange(subject="skyline"),
        )

    assert recording_db.inserted_proposals == []


def test_a_proposal_is_refused_for_a_failed_plan_and_during_a_search() -> None:
    """A failed plan is over, and the cards being built belong to the current schedule."""
    failed_plan = _confirmed_plan(plan_status="failed")
    searching_plan = _confirmed_plan(location_search_in_progress=True)
    for plan in (failed_plan, searching_plan):
        plan_service, recording_db, _, _, _ = _service_holding(plan=plan)

        with pytest.raises(ScheduleChangeRejected):
            plan_service.propose_schedule_change(
                plan_id=PLAN_ID,
                session_id=SESSION_ID,
                shoot_schedule_change=ShootScheduleChange(subject="skyline"),
            )

        assert recording_db.inserted_proposals == []


def test_a_proposal_is_refused_when_the_named_place_is_not_found() -> None:
    """The place is looked up when the proposal is made, so the failure shows in the session."""
    plan_service, recording_db, _, _, _ = _service_holding(
        plan=_confirmed_plan(),
        place_resolution=RecordingPlaceResolution(unresolved_cities={"Atlantis"}),
    )

    with pytest.raises(ScheduleChangeRejected, match="not found"):
        plan_service.propose_schedule_change(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_change=ShootScheduleChange(locality="Atlantis"),
        )

    assert recording_db.inserted_proposals == []


def test_a_proposal_is_refused_with_the_places_when_the_name_fits_several() -> None:
    """Claude is told which places "Belem" could be, so it asks the user before proposing again."""
    plan_service, recording_db, _, _, _ = _service_holding(
        plan=_confirmed_plan(),
        place_resolution=RecordingPlaceResolution(
            ambiguous_place_names={
                "Belem": ["Belém, Pará, Brazil", "Belém, Lisbon, Portugal"]
            }
        ),
    )

    with pytest.raises(
        ScheduleChangeRejected,
        match="fits several places: Belém, Pará, Brazil; Belém, Lisbon, Portugal",
    ):
        plan_service.propose_schedule_change(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_change=ShootScheduleChange(locality="Belem"),
        )

    assert recording_db.inserted_proposals == []


def test_a_change_that_matches_the_current_schedule_is_refused() -> None:
    """A proposal that changes nothing would only show the user the same card."""
    plan_service, recording_db, _, _, _ = _service_holding(plan=_confirmed_plan())

    with pytest.raises(ScheduleChangeRejected, match="nothing to change"):
        plan_service.propose_schedule_change(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_change=ShootScheduleChange(subject="architecture"),
        )

    assert recording_db.inserted_proposals == []


def test_a_new_city_does_not_keep_the_landmark_of_the_old_one() -> None:
    """Changing the city must not search the new city for the old city's landmark."""
    plan_with_landmark = _confirmed_plan(
        shoot_schedule=ShootSchedule(
            subject="architecture",
            place_name="Belém Tower",
            locality="Lisbon",
            administrative_area_level_1="Lisbon",
            country="Portugal",
            shoot_date=RESOLVED_TOMORROW,
            window_start_local=time(hour=16),
            window_end_local=time(hour=18),
        ),
        poi_id="poi-1",
    )
    place_resolution = RecordingPlaceResolution()
    plan_service, _, _, _, _ = _service_holding(
        plan=plan_with_landmark, place_resolution=place_resolution
    )

    proposal = plan_service.propose_schedule_change(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_change=ShootScheduleChange(locality="Porto"),
    )

    assert place_resolution.calls == [("Porto", None)]
    assert proposal.shoot_schedule.place_name is None
    assert proposal.poi_id is None


def test_a_proposal_that_removes_the_landmark_keeps_the_city() -> None:
    """A request for somewhere else in Lisbon proposes Lisbon with no landmark, so the plan can be scouted.

    `removes_place_name` must not be copied onto the stored schedule: the
    proposal holds a plain `ShootSchedule`.
    """
    plan_with_landmark = _confirmed_plan(
        shoot_schedule=ShootSchedule(
            subject="architecture",
            place_name="Belém Tower",
            locality="Lisbon",
            administrative_area_level_1="Lisbon",
            country="Portugal",
            shoot_date=RESOLVED_TOMORROW,
            window_start_local=time(hour=16),
            window_end_local=time(hour=18),
        ),
        poi_id="poi-1",
    )
    plan_service, _, _, _, _ = _service_holding(plan=plan_with_landmark)

    proposal = plan_service.propose_schedule_change(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_change=ShootScheduleChange(removes_place_name=True),
    )

    assert proposal.poi_id is None
    assert proposal.locality_id == plan_with_landmark.locality_id
    assert proposal.shoot_schedule.place_name is None
    assert proposal.shoot_schedule.locality == "Lisbon"
    assert type(proposal.shoot_schedule) is ShootSchedule


def test_the_proposal_card_is_a_pointer_to_the_proposal_row() -> None:
    """The session turn carries only the proposal id, because the status changes later."""
    plan_service, recording_db, recording_claude, _, _ = _service_holding(
        plan=_confirmed_plan()
    )
    proposal = plan_service.propose_schedule_change(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_change=ShootScheduleChange(subject="skyline"),
    )

    plan_service.append_proposal_card(
        session=AgentSession(session_id=SESSION_ID),
        proposal=proposal,
    )

    assert recording_claude.recorded_message_kinds == ["shoot_schedule_proposal"]
    assert recording_claude.recorded_message_payloads == [
        {"proposed_shoot_schedule_id": str(PROPOSED_SHOOT_SCHEDULE_ID)}
    ]
    assert "subject: skyline" in recording_claude.recorded_messages[0]
    assert "waiting for the user to approve" in recording_claude.recorded_messages[0]
    assert recording_db.inserted_proposals == [proposal]


def test_the_choice_card_stores_every_option_in_its_payload() -> None:
    """The options are small, so the turn holds them and Claude reads them in words."""
    plan_service, _, recording_claude, _, _ = _service_holding(plan=_confirmed_plan())

    plan_service.append_choice_options_card(
        session=AgentSession(session_id=SESSION_ID),
        choice_offer=ChoiceOffer(
            options=[
                ChoiceOption(chip_label="Earlier", content="2:00 – 4:30 PM", reply_text="An hour earlier"),
                ChoiceOption(chip_label="Later", content="4:00 – 6:30 PM", reply_text="An hour later"),
            ]
        ),
    )

    assert recording_claude.recorded_message_kinds == ["choice_options"]
    payload = recording_claude.recorded_message_payloads[0]
    assert payload is not None
    assert [option["reply_text"] for option in payload["options"]] == ["An hour earlier", "An hour later"]
    assert "Earlier: 2:00 – 4:30 PM" in recording_claude.recorded_messages[0]


def test_the_new_session_scout_turn_keeps_the_users_words() -> None:
    """The button turn holds the user's words for the new session's search.

    Claude reads the turn in words when the session is replayed, so it knows the
    button was shown.
    """
    plan_service, _, recording_claude, _, _ = _service_holding(plan=_confirmed_plan())

    plan_service.append_new_session_scout_offer(
        session=AgentSession(session_id=SESSION_ID),
        new_session_scout_offer=NewSessionScoutOffer(user_request="a cool architectural location"),
    )

    assert recording_claude.recorded_message_kinds == ["new_session_scout_offer"]
    assert recording_claude.recorded_message_payloads == [
        {"user_request": "a cool architectural location"}
    ]
    assert "a cool architectural location" in recording_claude.recorded_messages[0]


def test_approving_saves_the_stored_schedule_and_tells_claude() -> None:
    """Approve calls the stored function, looks up the hero photos, and leaves a hidden note."""
    (
        plan_service,
        recording_db,
        recording_claude,
        recording_plan_location,
        _,
    ) = _service_holding(
        plan=_confirmed_plan(plan_status="approved")
    )
    recording_db.approvable_proposed_shoot_schedule_ids.add(PROPOSED_SHOOT_SCHEDULE_ID)

    approved_session = plan_service.approve_shoot_schedule_proposal(
        plan_id=PLAN_ID, session_id=SESSION_ID, proposed_shoot_schedule_id=PROPOSED_SHOOT_SCHEDULE_ID
    )

    assert recording_db.approved_proposed_shoot_schedule_ids == [PROPOSED_SHOOT_SCHEDULE_ID]
    assert recording_plan_location.cached_photo_plan_ids == [PLAN_ID]
    assert approved_session.session.session_id == SESSION_ID
    assert any("approved the proposed schedule change" in text for text in recording_claude.recorded_messages)


def test_approving_stores_a_visible_confirmation_of_the_saved_schedule() -> None:
    """The user sees a sentence naming the new schedule, so the session is not silent."""
    plan_service, recording_db, recording_claude, _, _ = _service_holding(
        plan=_confirmed_plan(plan_status="approved")
    )
    recording_db.approvable_proposed_shoot_schedule_ids.add(PROPOSED_SHOOT_SCHEDULE_ID)

    plan_service.approve_shoot_schedule_proposal(
        plan_id=PLAN_ID, session_id=SESSION_ID, proposed_shoot_schedule_id=PROPOSED_SHOOT_SCHEDULE_ID
    )

    confirmation = recording_claude.recorded_messages[-1]
    assert confirmation.startswith("Done. Your shoot schedule is updated")
    assert recording_claude.recorded_message_kinds[-1] == "text"
    assert "approved the proposed schedule change" in recording_claude.recorded_messages[-2]


def test_the_confirmation_names_the_times_and_says_when_the_location_was_dropped() -> None:
    """Clock times read as `14:00`, and a dropped location is stated."""
    confirmation = build_schedule_applied_text(
        shoot_schedule=ShootSchedule(
            subject="architecture",
            locality="Salt Lake City",
            window_start_local=time(hour=14),
            window_end_local=time(hour=16, minute=30),
        ),
        location_was_dropped=True,
    )

    assert "architecture in Salt Lake City from 14:00 to 16:30." in confirmation
    assert "choose a location again" in confirmation


def test_approving_a_proposal_that_cannot_be_approved_is_rejected() -> None:
    """An approved, dismissed, unknown, or foreign proposal gets zero rows from the function."""
    (
        plan_service,
        recording_db,
        recording_claude,
        recording_plan_location,
        _,
    ) = _service_holding(
        plan=_confirmed_plan(plan_status="approved")
    )

    with pytest.raises(ReplyRejected, match="cannot be approved"):
        plan_service.approve_shoot_schedule_proposal(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            proposed_shoot_schedule_id=UUID("00000000-0000-0000-0000-0000000000f9"),
        )

    assert recording_db.approved_proposed_shoot_schedule_ids == []
    assert recording_plan_location.cached_photo_plan_ids == []
    assert recording_claude.recorded_messages == []


def test_approving_is_rejected_for_a_failed_plan_and_during_a_search() -> None:
    """Approve must not revive a failed plan or swap the schedule under a running search."""
    for plan in (
        _confirmed_plan(plan_status="failed"),
        _confirmed_plan(location_search_in_progress=True),
    ):
        plan_service, recording_db, _, _, call_order = _service_holding(plan=plan)
        recording_db.approvable_proposed_shoot_schedule_ids.add(PROPOSED_SHOOT_SCHEDULE_ID)

        with pytest.raises(ReplyRejected):
            plan_service.approve_shoot_schedule_proposal(
                plan_id=PLAN_ID, session_id=SESSION_ID, proposed_shoot_schedule_id=PROPOSED_SHOOT_SCHEDULE_ID
            )

        assert "approve_shoot_schedule_proposal" not in call_order


def test_the_session_payload_carries_the_proposals_of_that_session() -> None:
    """The card reads its schedule and status from the proposal rows in the payload."""
    plan_service, recording_db, _, _, _ = _service_holding(plan=_confirmed_plan())
    proposal = plan_service.propose_schedule_change(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_change=ShootScheduleChange(subject="skyline"),
    )

    this_session = plan_service.get_plan_session(plan_id=PLAN_ID, session_id=SESSION_ID)
    other_session = plan_service.get_plan_session(
        plan_id=PLAN_ID,
        session_id=UUID("00000000-0000-0000-0000-0000000000c3"),
    )

    assert this_session.shoot_schedule_proposals == [proposal]
    assert other_session.shoot_schedule_proposals == []
    assert recording_db.inserted_proposals == [proposal]
