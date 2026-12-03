"""Checks how `PlanService` creates a plan, collects its schedule, and handles replies.
"""

from datetime import (
    UTC,
    date,
    datetime,
    time,
)

import pytest

from backend.plan.plan_failure_reason import SCHEDULE_STEP_FAILURE_REASON
from backend.plan.plan_service import ReplyRejected
from backend.plan.shoot_schedule_service import (
    MAX_SHOOT_SCHEDULE_FOLLOW_UPS,
)
from backend.schemas.models import (
    SessionMessage,
    RelativeDay,
    ShootSchedule,
    SunWindow,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    PERSON_ID,
    PLAN_ID,
    RESOLVED_TOMORROW,
    SCOUT_SESSION_ID,
    RecordingClaude,
    RecordingDb,
    RecordingPlaceResolution,
    RecordingShootSchedule,
    build_plan_service,
    build_stored_plan,
)


def test_create_plan_stops_at_schedule_collected_without_building_cards() -> None:
    """Insert, extract schedule, store them, and stop so the user can confirm.

    The call order is the check that a crash during extraction would already
    have a row, and that no card search starts before the user confirms.
    The inserted row is named `Untitled` until a later step supplies a title.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )
    user_request = "Architecture in Lisbon tomorrow"

    stored_plan = plan_service.create_plan(user_request=user_request, person_id=PERSON_ID)

    assert call_order == [
        "insert_plan",
        "extract_schedule",
        "append_message",
        "update_plan",
    ]
    assert shoot_planning.user_requests == [user_request]
    assert shoot_planning.sessions[-1].session_id == SESSION_ID
    assert recording_claude.recorded_messages == [
        "Shoot schedule accepted. Plan the shoot from this schedule.",
    ]
    assert recording_db.inserted_requests == [user_request]
    assert recording_db.inserted_plans[0].plan_name == "Untitled"
    assert stored_plan.user_request == user_request
    assert stored_plan.plan_name == "Untitled"
    assert stored_plan.shoot_schedule == ShootSchedule(
        subject="architecture",
        locality="Lisbon",
        administrative_area_level_1="Lisbon",
        country="Portugal",
        shoot_date=RESOLVED_TOMORROW,
        time_of_day="golden_hour",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )
    assert stored_plan.locality_id == "city-1"
    assert stored_plan.follow_up_question is None
    assert recording_db.inserted_plans[0].plan_status == "shoot_schedule"
    assert recording_db.inserted_plans[0].shoot_schedule_status == "started"
    assert stored_plan.plan_status == "shoot_schedule"
    assert stored_plan.shoot_schedule_status == "schedule_collected"
    assert len(recording_db.updated_plans) == 1
    assert recording_db.updated_plans[0].shoot_schedule_status == "schedule_collected"
    assert recording_db.updated_plans[0].location_search_in_progress is False


def test_start_plan_attaches_the_session_it_is_given_and_collects_no_schedule() -> None:
    """A plan started from a general session inserts the plan with that session's id and stops.

    `start_plan` only inserts. `run_tool_loop` stores the answer to the
    `create_plan` tool call first, and then
    `ToolRegistryService.finish_work_left_by_tools` calls
    `collect_and_save_shoot_schedule`, so the schedule step is not run
    here. With no session given, the insert creates its own session.
    """
    call_order: list[str] = []
    shoot_planning = RecordingShootSchedule(call_order=call_order)
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    plan_service.start_plan(
        user_request="Portraits in Paris",
        person_id=PERSON_ID,
        session_id=SESSION_ID,
    )
    plan_service.start_plan(
        user_request="Portraits in Rome",
        person_id=PERSON_ID,
        session_id=None,
    )

    assert recording_db.inserted_session_ids == [SESSION_ID, None]
    assert shoot_planning.user_requests == []


def test_create_plan_stores_the_name_claude_returned() -> None:
    """The insert stays `Untitled`, and schedule extraction writes Claude's title.

    The database default names a new row before extraction runs. The first
    `submit_shoot_schedule` call can return `plan_name`, and the plan
    service copies that title onto the row when it stores the schedule.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_plan_name="Lisbon architecture",
    )
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    stored_plan = plan_service.create_plan(
        user_request="Architecture in Lisbon tomorrow",
        person_id=PERSON_ID,
    )

    assert recording_db.inserted_plans[0].plan_name == "Untitled"
    assert stored_plan.plan_name == "Lisbon architecture"
    assert stored_plan.shoot_schedule_status == "schedule_collected"


def test_create_plan_records_failure_when_extraction_raises() -> None:
    """A caught extraction error is stored as failed, then raised again.

    The insert is already in the order before the error. Location cards
    are not built. The row does not stay `started` when the process is still able to
    write.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        recording_db=recording_db,
        shoot_schedule=RecordingShootSchedule(
            call_order=call_order,
            extract_error=RuntimeError("extraction stopped"),
        ),
    )

    with pytest.raises(RuntimeError):
        plan_service.create_plan(user_request="Architecture in Lisbon", person_id=PERSON_ID)

    assert call_order == [
        "insert_plan",
        "extract_schedule",
        "update_plan",
    ]
    assert recording_db.updated_plans[0].plan_status == "failed"
    assert recording_db.updated_plans[0].failure_reason == SCHEDULE_STEP_FAILURE_REASON
    assert recording_db.updated_plans[0].shoot_schedule_status == "failed"
    assert (
        recording_db.updated_plans[0].schedule_failure_reason
        == SCHEDULE_STEP_FAILURE_REASON
    )
    assert recording_db.updated_plans[0].scouting_failure_reason is None


def test_get_plan_does_not_run_planning() -> None:
    """A read returns the stored plan and does not extract schedule or build cards.

    Extracting schedule and building cards call Claude on Bedrock. A get must
    only read the row.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        recording_db=RecordingDb(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
    )

    stored_plan = plan_service.get_plan(plan_id=PLAN_ID)

    assert call_order == ["get_plan"]
    assert stored_plan.plan_id == PLAN_ID


def test_create_plan_asks_when_subject_is_missing() -> None:
    """A city, a day, and a time do not start the card search while subject is null.

    The plan stays at `gathering_schedule` and stores the question.
    `build_location_options` does not run, so no location lookup starts
    from an incomplete request.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                locality="Lisbon",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="golden_hour",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            )
        ],
    )
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    stored_plan = plan_service.create_plan(
        user_request="Lisbon tomorrow during golden hour",
        person_id=PERSON_ID,
    )

    assert call_order[-2:] == ["ask_for_missing_schedule", "update_plan"]
    assert stored_plan.shoot_schedule_status == "gathering_schedule"
    assert stored_plan.schedule_follow_ups_asked == 1
    assert stored_plan.follow_up_question == "What do you want to photograph?"
    assert stored_plan.shoot_schedule is not None
    assert stored_plan.shoot_schedule.subject is None
    assert stored_plan.shoot_schedule.country == "Portugal"
    recorded_facts_json = stored_plan.shoot_schedule.model_dump_json(
        exclude_none=True, exclude=stored_plan.shoot_schedule.false_flags_to_leave_out
    )
    assert recording_claude.recorded_messages == [
        "Shoot schedule recorded. Ask one question for the missing schedule: subject"
        + ". Schedule already recorded: "
        + recorded_facts_json
    ]
    assert '"locality":"Lisbon"' in recorded_facts_json
    assert '"subject"' not in recorded_facts_json
    assert recording_db.updated_plans[-1].shoot_schedule_status == "gathering_schedule"
    assert recording_db.updated_plans[-1].follow_up_question is None


def test_create_plan_stores_the_title_from_the_first_message() -> None:
    """The first message replaces `Untitled` while the plan still waits for schedule.

    Schedule extraction is the call that reads the first sentence and can return
    a title. A plan that still needs an answer is saved right after that
    extraction, so the title has to be stored there or the list keeps
    showing `Untitled`.
    """
    call_order: list[str] = []
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                locality="Miami",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="night",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            )
        ],
        scripted_plan_name="Miami night shoot",
    )
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )

    stored_plan = plan_service.create_plan(
        user_request="night time shoot in Miami tomorrow",
        person_id=PERSON_ID,
    )

    assert shoot_planning.requested_plan_name == [True]
    assert stored_plan.plan_name == "Miami night shoot"
    assert stored_plan.shoot_schedule_status == "gathering_schedule"
    assert (
        "plan_name" not in (stored_plan.shoot_schedule or ShootSchedule()).model_dump()
    )
    assert recording_db.updated_plans[-1].plan_name == "Miami night shoot"


def test_create_plan_says_when_the_place_was_not_found() -> None:
    """A city the geocoder cannot find stays unresolved and does not build cards.

    The tool result names that failure so the question asks the user to
    name the place again.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                subject="architecture",
                locality="Nowhere",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="golden_hour",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            )
        ],
    )
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=RecordingDb(call_order=call_order),
        place_resolution=RecordingPlaceResolution(unresolved_cities={"Nowhere"}),
    )

    stored_plan = plan_service.create_plan(user_request="Nowhere tomorrow", person_id=PERSON_ID)

    assert stored_plan.locality_id is None
    assert stored_plan.shoot_schedule_status == "gathering_schedule"
    assert stored_plan.shoot_schedule is not None
    assert stored_plan.shoot_schedule.shoot_date is None
    assert stored_plan.shoot_schedule.relative_day == RelativeDay(offset_days=1)
    recorded_facts_json = stored_plan.shoot_schedule.model_dump_json(
        exclude_none=True, exclude=stored_plan.shoot_schedule.false_flags_to_leave_out
    )
    assert recording_claude.recorded_messages == [
        "Shoot schedule recorded. Ask one question for the missing schedule: "
        "place, because that place was not found"
        + ". Schedule already recorded: "
        + recorded_facts_json
    ]


def test_create_plan_asks_only_morning_or_evening_when_golden_hour_has_no_part_of_the_day() -> None:
    """"Lisbon tomorrow, 30 min before golden hour, for 2 hours" is asked "morning or evening?", not for hours.

    The text Claude is given to write the question names the time group and
    says why, and lists the sun window already recorded, so Claude does not
    ask for hours the user already described.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                subject="architecture",
                locality="Lisbon",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="golden_hour",
                sun_window=SunWindow(
                    sun_event="golden_hour",
                    start_offset_minutes=-30,
                    end_offset_minutes=120,
                    end_offset_from="shoot_start",
                ),
            )
        ],
    )
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=RecordingDb(call_order=call_order),
    )

    stored_plan = plan_service.create_plan(
        user_request="Lisbon tomorrow, start 30 minutes before golden hour, finish 2 hours later",
        person_id=PERSON_ID,
    )

    assert stored_plan.shoot_schedule_status == "gathering_schedule"
    assert stored_plan.shoot_schedule is not None
    recorded_facts_json = stored_plan.shoot_schedule.model_dump_json(
        exclude_none=True, exclude=stored_plan.shoot_schedule.false_flags_to_leave_out
    )
    assert recording_claude.recorded_messages == [
        "Shoot schedule recorded. Ask one question for the missing schedule: "
        "time, because the sun window says golden hour or blue hour without "
        "morning or evening, so ask only whether they mean the morning or "
        "the evening one"
        + ". Schedule already recorded: "
        + recorded_facts_json
    ]
    assert '"sun_event":"golden_hour"' in recorded_facts_json


BELEM_PLACE_DESCRIPTIONS = ["Belém, Pará, Brazil", "Belém, Lisbon, Portugal"]


def test_create_plan_asks_which_place_when_the_name_fits_several() -> None:
    """"Belem" with no city is asked about, instead of storing one Belém silently.

    The tool result lists the places so Claude's question can name them.
    The time is a sun window, so it is not asked for.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                subject="architecture",
                neighborhood="Belem",
                relative_day=RelativeDay(offset_days=1),
                sun_window=SunWindow(
                    sun_event="evening_golden_hour",
                    start_offset_minutes=-30,
                    end_offset_minutes=30,
                    end_offset_from="event_end",
                ),
            )
        ],
    )
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=RecordingDb(call_order=call_order),
        place_resolution=RecordingPlaceResolution(
            ambiguous_place_names={"Belem": BELEM_PLACE_DESCRIPTIONS}
        ),
    )

    stored_plan = plan_service.create_plan(user_request="Belem Tour", person_id=PERSON_ID)

    assert stored_plan.locality_id is None
    assert stored_plan.shoot_schedule_status == "gathering_schedule"
    assert stored_plan.shoot_schedule is not None
    recorded_facts_json = stored_plan.shoot_schedule.model_dump_json(
        exclude_none=True, exclude=stored_plan.shoot_schedule.false_flags_to_leave_out
    )
    assert recording_claude.recorded_messages == [
        "Shoot schedule recorded. Ask one question for the missing schedule: "
        "place, because that name fits several places "
        "(Belém, Pará, Brazil; Belém, Lisbon, Portugal), so ask which one they mean"
        + ". Schedule already recorded: "
        + recorded_facts_json
    ]


def test_reply_that_names_only_the_country_looks_the_place_up_again() -> None:
    """"The one in Portugal" fills only `country`, and that is enough to resolve Belém."""
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    place_resolution = RecordingPlaceResolution(
        ambiguous_place_names={"Belem": BELEM_PLACE_DESCRIPTIONS}
    )
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                subject="architecture",
                neighborhood="Belem",
                relative_day=RelativeDay(offset_days=1),
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            ),
            ShootSchedule(country="Portugal"),
        ],
    )
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=RecordingDb(call_order=call_order),
        place_resolution=place_resolution,
    )
    first_plan = plan_service.create_plan(user_request="Belem tomorrow 4 to 6", person_id=PERSON_ID)

    answered_plan = plan_service.add_schedule_collection_message(
        plan_id=first_plan.plan_id,
        session_id=SESSION_ID,
        message="The one in Portugal",
    )

    assert answered_plan.locality_id == "city-1"
    assert place_resolution.wider_area_calls[-1] == (None, "Portugal")


def test_reply_merges_the_subject_and_then_plans() -> None:
    """An answer that adds the subject keeps the stored place, day, and time.

    The second extraction does not repeat the city. The stored city stays,
    the place is not resolved again, and the plan reaches `draft_submitted`.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                locality="Lisbon",
                relative_day=RelativeDay(offset_days=1),
                time_of_day="golden_hour",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            ),
            ShootSchedule(subject="architecture"),
        ],
    )
    place_resolution = RecordingPlaceResolution()
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
        place_resolution=place_resolution,
    )
    waiting_plan = plan_service.create_plan(
        user_request="Lisbon tomorrow during golden hour",
        person_id=PERSON_ID,
    )

    stored_plan = plan_service.add_schedule_collection_message(
        plan_id=waiting_plan.plan_id,
        session_id=SESSION_ID,
        message="architecture",
    )

    assert place_resolution.calls == [("Lisbon", None)]
    assert stored_plan.shoot_schedule == ShootSchedule(
        subject="architecture",
        locality="Lisbon",
        administrative_area_level_1="Lisbon",
        country="Portugal",
        shoot_date=RESOLVED_TOMORROW,
        time_of_day="golden_hour",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )
    assert stored_plan.shoot_schedule_status == "schedule_collected"
    assert stored_plan.follow_up_question is None


def test_reply_that_names_a_weekday_stores_the_city_date() -> None:
    """A later "this Saturday" is stored as the city's calendar date.

    The first message named the city and not the day, so the place is
    already cached. The reply does not look the city up again. The
    timezone comes from that cached city, and the date is computed there.
    Wednesday 7 October 2026 makes this Saturday 10 October in Lisbon.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[
            ShootSchedule(
                subject="portraits",
                locality="Lisbon",
                time_of_day="golden_hour",
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            ),
            ShootSchedule(relative_day=RelativeDay(weekday="saturday", occurrence="this")),
        ],
    )
    place_resolution = RecordingPlaceResolution()
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
        place_resolution=place_resolution,
    )
    waiting_plan = plan_service.create_plan(
        user_request="portraits in Lisbon during golden hour",
        person_id=PERSON_ID,
    )

    stored_plan = plan_service.add_schedule_collection_message(
        plan_id=waiting_plan.plan_id,
        session_id=SESSION_ID,
        message="this saturday",
    )

    assert place_resolution.calls == [("Lisbon", None)]
    assert call_order.count("get_locality") == 1
    assert stored_plan.shoot_schedule is not None
    assert stored_plan.shoot_schedule.shoot_date == date(year=2026, month=10, day=10)
    assert stored_plan.shoot_schedule.relative_day is None
    assert "day" not in (stored_plan.failure_reason or "")


def test_get_plan_reads_the_question_from_the_last_assistant_turn() -> None:
    """A waiting plan shows Claude's question without a column for it.

    The row's status is `gathering_schedule`. The question is the text block on the
    latest assistant turn. An earlier assistant tool call is not the question.
    """
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    recording_db = RecordingDb(call_order=call_order)
    recording_db.updated_plans.append(
        build_stored_plan(
            user_request="Lisbon tomorrow during golden hour",
            plan_status="shoot_schedule",
            shoot_schedule_status="gathering_schedule",
            shoot_schedule=ShootSchedule(locality="Lisbon"),
        )
    )
    turn_stored_at = datetime(year=2026, month=10, day=1, tzinfo=UTC)
    recording_claude.messages = [
        SessionMessage(
            message_id=1,
            message_role="assistant",
            content=[{"type": "tool_use", "name": "submit_shoot_schedule"}],
            is_visible_to_user=True,
            created_at=turn_stored_at,
        ),
        SessionMessage(
            message_id=2,
            message_role="assistant",
            content=[{"type": "text", "text": "What do you want to photograph?"}],
            is_visible_to_user=True,
            created_at=turn_stored_at,
        ),
    ]
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        recording_db=recording_db,
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
    )

    plan_session = plan_service.get_plan_session(plan_id=PLAN_ID, session_id=SESSION_ID)

    assert call_order[:2] == ["get_plan", "list_messages"]
    assert plan_session.plan.follow_up_question == "What do you want to photograph?"
    assert plan_session.plan.shoot_schedule_status == "gathering_schedule"
    assert plan_session.session.session_id == SESSION_ID


def test_follow_ups_stop_after_the_allowed_number(monkeypatch: pytest.MonkeyPatch) -> None:
    """Claude may ask until the follow-up limit, then the plan fails.

    The constant is `None` in the module, which means keep asking. This
    test sets it to 2 so the third missing reply fails the plan and does
    not ask again. Location cards do not start.
    """
    follow_up_limit = 2
    monkeypatch.setattr(
        "backend.plan.shoot_schedule_service.MAX_SHOOT_SCHEDULE_FOLLOW_UPS",
        follow_up_limit,
    )
    call_order: list[str] = []
    recording_claude = RecordingClaude(call_order=call_order)
    missing_subject = ShootSchedule(
        locality="Lisbon",
        relative_day=RelativeDay(offset_days=1),
        time_of_day="golden_hour",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )
    scripted_schedules = [missing_subject for _ in range(follow_up_limit + 1)]
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=scripted_schedules,
    )
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=shoot_planning,
        recording_db=recording_db,
    )
    waiting_plan = plan_service.create_plan(
        user_request="Lisbon tomorrow during golden hour",
        person_id=PERSON_ID,
    )
    current_plan = waiting_plan
    for reply_index in range(follow_up_limit):
        current_plan = plan_service.add_schedule_collection_message(
            plan_id=current_plan.plan_id,
            session_id=SESSION_ID,
            message=f"still no subject {reply_index}",
        )

    assert waiting_plan.schedule_follow_ups_asked == 1
    assert call_order.count("ask_for_missing_schedule") == follow_up_limit
    assert current_plan.plan_status == "failed"
    assert current_plan.shoot_schedule_status == "failed"
    assert current_plan.schedule_failure_reason == current_plan.failure_reason
    assert current_plan.schedule_follow_ups_asked == follow_up_limit
    assert current_plan.failure_reason == (
        f"The assistant asked {follow_up_limit} times and still did not have the "
        "shoot's subject, so this plan stopped. "
        "Start a new plan from this request to try again."
    )


def test_follow_ups_continue_below_the_limit() -> None:
    """A missing subject keeps asking while the follow-up count is under 15.

    The third reply is still `gathering_schedule`. The plan does not fail
    for too many questions until `MAX_SHOOT_SCHEDULE_FOLLOW_UPS` is reached.
    """
    call_order: list[str] = []
    missing_subject = ShootSchedule(
        locality="Lisbon",
        relative_day=RelativeDay(offset_days=1),
        time_of_day="golden_hour",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )
    shoot_planning = RecordingShootSchedule(
        call_order=call_order,
        scripted_schedules=[missing_subject for _ in range(4)],
    )
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_planning,
        recording_db=RecordingDb(call_order=call_order),
    )
    current_plan = plan_service.create_plan(
        user_request="Lisbon tomorrow during golden hour",
        person_id=PERSON_ID,
    )
    for reply_index in range(3):
        current_plan = plan_service.add_schedule_collection_message(
            plan_id=current_plan.plan_id,
            session_id=SESSION_ID,
            message=f"still no subject {reply_index}",
        )

    assert MAX_SHOOT_SCHEDULE_FOLLOW_UPS == 15
    assert current_plan.shoot_schedule_status == "gathering_schedule"
    assert current_plan.schedule_follow_ups_asked == 4
    assert call_order.count("ask_for_missing_schedule") == 4


def test_reply_is_rejected_when_the_plan_has_failed() -> None:
    """A failed plan does not accept another message in any session.

    A failed plan is finished. A message cannot collect schedule or replace
    location cards.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    failed_plan = build_stored_plan(
        user_request="Architecture in Lisbon tomorrow",
        plan_status="failed",
        shoot_schedule_status="failed",
        failure_reason="test",
    )
    recording_db.inserted_plans.append(failed_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    for session_id in (SESSION_ID, SCOUT_SESSION_ID):
        with pytest.raises(ReplyRejected):
            plan_service.add_schedule_collection_message(
                plan_id=failed_plan.plan_id,
                session_id=session_id,
                message="somewhere quieter",
            )

    assert "reload_session" not in call_order
