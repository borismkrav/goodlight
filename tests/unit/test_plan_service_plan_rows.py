"""Checks the session payload and the plans-screen edits: rename, delete, and archive.
"""

from datetime import (
    UTC,
    datetime,
)
from decimal import Decimal

import pytest

from backend.agent.agent_service import SessionNotFound
from backend.plan.plan_service import (
    PlanNotFound,
    ReplyRejected,
)
from backend.schemas.models import (
    SessionMessage,
    TokenUsage,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    MISSING_PLAN_ID,
    NEWER_PLAN_ID,
    OLDER_PLAN_ID,
    OTHER_SESSION_ID,
    PERSON_ID,
    PLAN_ID,
    RecordingClaude,
    RecordingDb,
    RecordingShootSchedule,
    build_plan_service,
    build_stored_plan,
)


def test_session_returns_token_totals_and_cost() -> None:
    """The session response carries the totals the database function returned.

    A user turn stores no counts. Two assistant turns each store a count
    and a model id. `planner.get_session_token_usage` adds the counts and
    the cost each row stored when it was saved. The message list keeps every turn
    so the session screen can render them. The dollar amount here is the
    Sonnet 5.5 price for those two calls: (12 and 8) input tokens at $2
    per million, and (4 and 5) output tokens at $10 per million.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    stored_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_status="shoot_schedule",
        shoot_schedule_status="gathering_schedule",
    )
    recording_db.inserted_plans.append(stored_plan)
    first_turn_at = datetime(
        year=2026, month=10, day=6, hour=14, minute=42, tzinfo=UTC
    )
    recording_claude = RecordingClaude(call_order=call_order)
    recording_claude.messages = [
        SessionMessage(
            message_id=1,
            message_role="user",
            content="Architecture in Miami tomorrow at sunset",
            input_tokens=None,
            output_tokens=None,
            agent_model_id=None,
            is_visible_to_user=True,
            created_at=first_turn_at,
        ),
        SessionMessage(
            message_id=2,
            message_role="assistant",
            content="What do you want to photograph?",
            input_tokens=12,
            output_tokens=4,
            agent_model_id="global.anthropic.claude-sonnet-5",
            is_visible_to_user=True,
            created_at=first_turn_at,
        ),
        SessionMessage(
            message_id=3,
            message_role="assistant",
            content=[{"type": "text", "text": "The light holds through sunset."}],
            input_tokens=8,
            output_tokens=5,
            agent_model_id="global.anthropic.claude-sonnet-5",
            is_visible_to_user=True,
            created_at=first_turn_at,
        ),
    ]
    recording_claude.token_usage = TokenUsage(
        input_tokens=20,
        output_tokens=9,
        cost_usd=Decimal("0.00013"),
    )
    plan_service = build_plan_service(
        recording_claude=recording_claude,
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    session = plan_service.get_plan_session(plan_id=stored_plan.plan_id, session_id=SESSION_ID)

    assert session.plan.plan_id == stored_plan.plan_id
    assert [message.message_id for message in session.messages] == [1, 2, 3]
    assert session.token_usage.input_tokens == 20
    assert session.token_usage.output_tokens == 9
    assert session.token_usage.cost_usd == Decimal("0.00013")


def test_list_plans_returns_every_stored_plan() -> None:
    """Return the rows `planner.list_plans` returns, in the order it returns them.

    The plans screen reads this list. A plan that was inserted and
    is visible in the table stays missing from `/plans` when this method
    returns nothing.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    newer_plan = build_stored_plan(
        plan_id=NEWER_PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Miami sunset",
        plan_status="shoot_schedule",
        shoot_schedule_status="gathering_schedule",
    )
    older_plan = build_stored_plan(
        plan_id=OLDER_PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=1, tzinfo=UTC),
        user_request="Portraits in Lisbon",
        plan_status="draft_submitted",
        shoot_schedule_status="confirmed",
    )
    recording_db.plans_to_list = [newer_plan, older_plan]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    listed_plans = plan_service.list_plans(person_id=PERSON_ID)

    assert [plan.plan_id for plan in listed_plans] == [
        NEWER_PLAN_ID,
        OLDER_PLAN_ID,
    ]
    assert call_order == ["list_plans"]


def test_update_plan_name_stores_the_trimmed_title() -> None:
    """A title edit writes the trimmed name and leaves the plan fields alone.

    The plans screen saves through `update_plan_name`. Spaces around
    the typed title are not part of the name. The call must not go through
    `update_plan`, which would also rewrite status, schedule, and the plan.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    stored_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Untitled",
        plan_status="shoot_schedule",
        shoot_schedule_status="gathering_schedule",
    )
    recording_db.plans_to_list = [stored_plan]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    renamed_plan = plan_service.update_plan_name(
        plan_id=PLAN_ID,
        plan_name="  Miami roofs  ",
    )

    assert renamed_plan.plan_name == "Miami roofs"
    assert renamed_plan.plan_status == "shoot_schedule"
    assert renamed_plan.shoot_schedule_status == "gathering_schedule"
    assert renamed_plan.user_request == stored_plan.user_request
    assert recording_db.updated_plans == []
    assert call_order == ["update_plan_name"]


def test_update_plan_name_rejects_a_blank_title() -> None:
    """A title of only spaces is not written.

    The input can be submitted with spaces around an empty name. Storing
    that would replace a readable title with a blank one.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(ValueError, match="plan_name is required"):
        plan_service.update_plan_name(plan_id=PLAN_ID, plan_name="   ")

    assert call_order == []


def test_delete_plan_removes_the_stored_plan() -> None:
    """A confirmed delete calls `delete_plan` and returns nothing.

    The plans screen removes the row after this returns, and the route answers
    with no body, so the stored function returns only the deleted id. The
    service does not rewrite the plan through `update_plan`.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    stored_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Miami roofs",
        plan_status="draft_submitted",
        shoot_schedule_status="confirmed",
    )
    recording_db.plans_to_list = [stored_plan]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    plan_service.delete_plan(plan_id=PLAN_ID)

    assert recording_db.deleted_plan_ids == [PLAN_ID]
    assert recording_db.updated_plans == []
    assert call_order == ["delete_plan"]


def test_delete_plan_rejects_a_missing_id() -> None:
    """A delete for an unknown id raises `PlanNotFound`.

    The route turns that into HTTP 404. The fake must not record a delete
    that did not match a stored row.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(PlanNotFound):
        plan_service.delete_plan(plan_id=MISSING_PLAN_ID)

    assert recording_db.deleted_plan_ids == []
    assert call_order == ["delete_plan"]


def test_set_plan_archived_stores_the_flag() -> None:
    """Archiving a plan writes `is_archived` and leaves the other fields.

    The plans list calls `set_plan_archived`. The call must not go through
    `update_plan`, which would also rewrite status, schedule, and the plan.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    stored_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Miami roofs",
        plan_status="draft_submitted",
        shoot_schedule_status="confirmed",
    )
    recording_db.plans_to_list = [stored_plan]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    archived_plan = plan_service.set_plan_archived(
        plan_id=PLAN_ID,
        is_archived=True,
    )

    assert archived_plan.is_archived is True
    assert archived_plan.plan_status == "draft_submitted"
    assert recording_db.updated_plans == []
    assert call_order == ["set_plan_archived"]


def test_reply_is_rejected_when_the_plan_is_archived() -> None:
    """An archived plan rejects a new message before any model call.

    The session screen shows the error from `ReplyRejected`. The session is not
    reloaded, because the row is closed to new sentences.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    archived_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Miami roofs",
        plan_status="shoot_schedule",
        shoot_schedule_status="gathering_schedule",
        is_archived=True,
    )
    recording_db.inserted_plans.append(archived_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(ReplyRejected, match="The session is archived."):
        plan_service.add_schedule_collection_message(
            plan_id=PLAN_ID, session_id=SESSION_ID, message="sunset"
        )

    assert call_order == ["get_plan"]


def test_reply_is_rejected_when_the_shoot_is_over() -> None:
    """A past plan rejects a new message before any model call, like an archived one.

    A past plan is not archived, so before this check its session still sent the
    message to Claude and could propose a new schedule for a shoot that had
    already happened.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    past_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
        user_request="Architecture in Miami tomorrow at sunset",
        plan_name="Miami roofs",
        plan_status="approved",
        shoot_schedule_status="confirmed",
        is_past=True,
    )
    recording_db.inserted_plans.append(past_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(ReplyRejected, match="This shoot is over"):
        plan_service.add_schedule_collection_message(
            plan_id=PLAN_ID, session_id=SESSION_ID, message="move it to next week"
        )

    assert call_order == ["get_plan"]


def test_list_plans_does_not_read_the_sessions_of_the_plans() -> None:
    """The plans list never shows sessions, so it must not run a session query for every plan.

    With hundreds of plans that query, and the sessions in the response, were a
    large share of the cost. The plan's own page reads its sessions.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.plans_to_list = [
        build_stored_plan(
            plan_id=plan_id,
            person_id=PERSON_ID,
            created_at=datetime(year=2026, month=10, day=6, tzinfo=UTC),
            user_request="Architecture in Miami",
            plan_status="shoot_schedule",
            shoot_schedule_status="gathering_schedule",
        )
        for plan_id in (NEWER_PLAN_ID, OLDER_PLAN_ID)
    ]
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    listed_plans = plan_service.list_plans(person_id=PERSON_ID)

    assert [plan.plan_id for plan in listed_plans] == [NEWER_PLAN_ID, OLDER_PLAN_ID]
    assert [plan.sessions for plan in listed_plans] == [[], []]
    assert "list_plan_sessions" not in call_order


def test_a_session_of_the_plan_passes_the_ownership_check() -> None:
    """A `session_id` that is on the plan is accepted."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    plan_service.assert_session_in_plan(plan_id=PLAN_ID, session_id=SESSION_ID)


def test_a_session_of_another_plan_is_reported_as_missing() -> None:
    """A `session_id` that is not on the plan raises `SessionNotFound`.

    Without this check, a caller could put their own plan id and another
    plan's session id in one URL and read that other plan's session.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )

    with pytest.raises(SessionNotFound):
        plan_service.assert_session_in_plan(plan_id=PLAN_ID, session_id=OTHER_SESSION_ID)
