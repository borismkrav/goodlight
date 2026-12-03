"""Checks `SessionService`: every session, with or without a plan, and the session rail's list.

The real `AgentService` and `ToolRegistryService` run here, over a scripted
Claude client and the turn-keeping database fake from `test_agent_service`, so
these tests check what is really stored and sent: the order of the turns,
which ones are hidden, the shape of each `tool_result`, and what the schedule
step is handed. The plan service is a small fake that records what the session
service and its tools asked it to do.
"""

from datetime import UTC, datetime, time
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID

import pytest
from anthropic import Anthropic
from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

from backend.agent.agent_service import (
    CUT_OFF_TOOL_CALL_ERROR,
    AgentService,
    SessionNotFound,
)
from backend.agent.agent_tools.tool_registry_service import ToolRegistryService
from backend.agent.session_tool_loop import MAX_TOOL_ROUNDS, TOOL_ROUND_LIMIT_MESSAGE
from backend.bin.session_service import SessionService
from backend.bin.db_service import DbService
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_gear_service import PlanGearService
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import (
    PlanService,
    ReplyRejected,
    ScheduleChangeRejected,
)
from backend.plan.shot_service import ShotService
from backend.plan.timeline_service import TimelineService
from backend.schemas.models import (
    Session,
    SessionDetail,
    ChoiceOffer,
    NewSessionScoutOffer,
    Plan,
    ShootSchedule,
    ShootScheduleChange,
    ShootScheduleProposal,
    TokenUsage,
)
from backend.user.agent_archetype_service import AgentArchetypeService
from backend.user.gear_service import GearService
from tests.unit.agent_archetype_service_fake import (
    TEST_VOICE_PROMPT,
    FakeAgentArchetypeService,
)
from tests.unit.gear_service_fake import FakeGearService, build_gear_proposal
from tests.unit.plan_service_support import (
    SESSION_ID,
    PERSON_ID,
    PROPOSED_SHOOT_SCHEDULE_ID,
    RESOLVED_TOMORROW,
    RecordingPlaceResolution,
    build_stored_plan,
    plan_at_schedule_collected,
)
from tests.unit.test_agent_service import (
    RecordingDb,
    ScriptedClaudeClient,
    build_message,
)

OTHER_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000a9")
CREATED_AT = datetime(year=2026, month=10, day=1, tzinfo=UTC)
PLAN_A_ID = UUID("00000000-0000-0000-0000-0000000000a7")
PLAN_B_ID = UUID("00000000-0000-0000-0000-0000000000a8")
PLAN_A_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c7")
PLAN_B_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c8")


def _tool_call(
    *,
    tool_name: str,
    tool_input: dict[str, object],
    tool_use_id: str,
    stop_reason: Literal["tool_use", "max_tokens"] = "tool_use",
) -> Message:
    """Build a Claude reply that calls one tool.

    Pass `stop_reason="max_tokens"` for a reply the output cap cut off, whose
    `tool_input` is only the part of the arguments Claude finished writing.
    """
    return Message(
        id="msg-1",
        content=[
            ToolUseBlock(id=tool_use_id, name=tool_name, input=tool_input, type="tool_use")
        ],
        model="response-model",
        role="assistant",
        stop_reason=stop_reason,
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=10, output_tokens=2),
    )


def _text_reply(*, text: str) -> Message:
    """Build a Claude reply that is plain text."""
    return build_message(text=text, input_tokens=10, output_tokens=3)


def _paused_reply() -> Message:
    """Build a Claude reply the API paused part way through its own tool work."""
    return Message(
        id="msg-1",
        content=[TextBlock(text="Let me look for the right tool.", type="text")],
        model="response-model",
        role="assistant",
        stop_reason="pause_turn",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=10, output_tokens=2),
    )


def _empty_reply() -> Message:
    """Build a Claude reply with no text and no tool call."""
    return Message(
        id="msg-1",
        content=[TextBlock(text="  ", type="text")],
        model="response-model",
        role="assistant",
        stop_reason="end_turn",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=10, output_tokens=1),
    )


def _confirmed_plan() -> Plan:
    """Return a plan with a confirmed schedule and an approved location stage."""
    return plan_at_schedule_collected().model_copy(
        update={"plan_status": "approved", "shoot_schedule_status": "confirmed"}
    )


def _stored_session(
    *, session_name: str = "New Session", plan: Plan | None = None, is_archived: bool = False
) -> Session:
    """Build the row `planner.get_person_session` returns for the person's session."""
    return Session(
        session_id=SESSION_ID,
        person_id=PERSON_ID,
        plan_id=None if plan is None else plan.plan_id,
        session_name=session_name,
        is_archived=is_archived,
        created_at=CREATED_AT,
    )


class SessionRecordingDb(RecordingDb):
    """`RecordingDb` plus the session functions the session service and its tools call."""

    def __init__(self, *, session: Session) -> None:
        """Hold the one session the test session uses.

        `listed_sessions` is what the session list returns when a test sets it. Left
        as None, the list holds only `session`.
        """
        super().__init__()
        self.session = session
        self.listed_sessions: list[Session] | None = None
        self.renamed_to: list[str] = []
        self.archive_flags: list[bool] = []
        self.inserted_session_names: list[str] = []

    def get_person_session(self, *, person_id: UUID, session_id: UUID) -> Session | None:
        """Return the session only when it belongs to the person, as the stored function does."""
        if person_id != self.session.person_id:
            return None
        if session_id != self.session.session_id:
            return None
        return self.session

    def insert_person_session(
        self, *, person_id: UUID, session_name: str, created_at: datetime
    ) -> Session:
        """Record the new session and return it."""
        self.inserted_session_names.append(session_name)
        return Session(
            session_id=SESSION_ID,
            person_id=person_id,
            session_name=session_name,
            created_at=created_at,
        )

    def list_person_sessions(self, *, person_id: UUID) -> list[Session]:
        """Return the sessions the test listed, or the one session, when they belong to the person."""
        if person_id != self.session.person_id:
            return []
        if self.listed_sessions is not None:
            return self.listed_sessions
        return [self.session]

    def set_session_archived(self, *, session_id: UUID, is_archived: bool) -> Session:
        """Record the new flag and return the changed session."""
        self.archive_flags.append(is_archived)
        self.session = self.session.model_copy(update={"is_archived": is_archived})
        return self.session

    def update_session_name(self, *, session_id: UUID, session_name: str) -> Session:
        """Record the new name and return the renamed session."""
        self.renamed_to.append(session_name)
        self.session = self.session.model_copy(update={"session_name": session_name})
        return self.session


class FakePlanService:
    """Stand-in for `PlanService` that records what the session service and its tools ask for.

    With no plan it stands behind a session that has none, and `start_plan` gives
    the session a plan the way `planner.insert_plan` does. With a plan it holds
    that plan, whose only session has the given name.
    """

    def __init__(self, *, plan: Plan | None = None, session_name: str = "New Session") -> None:
        """Hold the plan, if any, and start with nothing recorded."""
        self.plan = None if plan is None else _with_one_session(plan=plan, session_name=session_name)
        self.recording_db: SessionRecordingDb | None = None
        self.message_rejection: ReplyRejected | None = None
        self.started_plans: list[dict[str, object]] = []
        self.collections: list[dict[str, object]] = []
        self.collection_messages: list[str] = []
        self.proposed_changes: list[ShootSchedule] = []
        self.proposal_error: ScheduleChangeRejected | None = None
        self.shown_proposals: list[ShootScheduleProposal] = []
        self.shown_choice_offers: list[ChoiceOffer] = []
        self.revision_requests: list[str] = []
        self.revision_error: Exception | None = None
        self.session_cards_wait_for_approval = False
        self.session_has_cards = False
        self.built_location_options_in: list[UUID] = []
        self.built_location_option_requests: list[str | None] = []
        self.shown_new_session_scout_offers: list[NewSessionScoutOffer] = []
        self.build_error: Exception | None = None

    def start_plan(
        self, *, user_request: str, person_id: UUID, session_id: UUID | None
    ) -> Plan:
        """Record the plan insert, attach the session to the new plan, and return the plan."""
        self.started_plans.append(
            {
                "user_request": user_request,
                "person_id": person_id,
                "session_id": session_id,
            }
        )
        started_plan = build_stored_plan(person_id=person_id, user_request=user_request)
        if self.recording_db is not None:
            self.recording_db.session = self.recording_db.session.model_copy(
                update={"plan_id": started_plan.plan_id}
            )
        self.plan = _with_one_session(plan=started_plan, session_name="New Session")
        return started_plan

    def collect_and_save_shoot_schedule(
        self,
        *,
        plan: Plan,
        session: object,
        user_message: str | None,
        client_clock: object,
    ) -> Plan:
        """Record the schedule step with the session's turns as they were when it started."""
        self.collections.append(
            {
                "plan_id": plan.plan_id,
                "user_message": user_message,
                "last_turn": session.messages[-1],
            }
        )
        return plan

    def load_plan_for_message(self, *, plan_id: UUID, session_id: UUID) -> Plan:
        """Return the plan, or raise the rejection the test set."""
        if self.message_rejection is not None:
            raise self.message_rejection
        assert self.plan is not None
        return self.plan

    def add_schedule_collection_message(self, *, message: str, **_: object) -> Plan:
        """Record that the first-schedule path took the message."""
        assert self.plan is not None
        self.collection_messages.append(message)
        return self.plan

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the plan."""
        assert self.plan is not None
        return self.plan

    def get_plan_session(self, *, plan_id: UUID, session_id: UUID) -> SessionDetail:
        """Return the plan's only session with its plan, as the plan session payload."""
        assert self.plan is not None
        return SessionDetail(
            session=self.plan.sessions[0],
            plan=self.plan,
            messages=[],
            token_usage=TokenUsage(input_tokens=0, output_tokens=0, cost_usd=Decimal(0)),
        )

    def propose_schedule_change(
        self,
        *,
        plan_id: UUID,
        session_id: UUID,
        shoot_schedule_change: ShootSchedule,
    ) -> ShootScheduleProposal:
        """Record the change and return a `proposed` schedule version, or raise the set error."""
        assert self.plan is not None
        if self.proposal_error is not None:
            raise self.proposal_error
        self.proposed_changes.append(shoot_schedule_change)
        return ShootScheduleProposal(
            shoot_schedule_id=PROPOSED_SHOOT_SCHEDULE_ID,
            proposed_in_session_id=session_id,
            shoot_schedule=ShootSchedule(subject="architecture", shoot_date=RESOLVED_TOMORROW),
            locality_id="city-1",
            shoot_schedule_status="proposed",
            created_at=self.plan.created_at,
        )

    def append_proposal_card(self, *, session: object, proposal: ShootScheduleProposal) -> None:
        """Record that the card turn was stored."""
        self.shown_proposals.append(proposal)

    def append_choice_options_card(self, *, session: object, choice_offer: ChoiceOffer) -> None:
        """Record that the option card turn was stored."""
        self.shown_choice_offers.append(choice_offer)

    def session_cards_await_approval(self, *, plan: Plan, session_id: UUID) -> bool:
        """Return what the test set: whether this session has cards the user can act on."""
        del plan, session_id
        return self.session_cards_wait_for_approval

    def session_has_location_cards(self, *, plan: Plan, session_id: UUID) -> bool:
        """Return what the test set: whether this session already has a set of cards."""
        del plan, session_id
        return self.session_has_cards

    def build_location_options(
        self, *, plan_id: UUID, session_id: UUID, user_request: str | None = None
    ) -> None:
        """Record the search and the user's words for it, or raise the set error."""
        if self.build_error is not None:
            raise self.build_error
        self.built_location_options_in.append(session_id)
        self.built_location_option_requests.append(user_request)

    def append_new_session_scout_offer(
        self, *, session: object, new_session_scout_offer: NewSessionScoutOffer
    ) -> None:
        """Record that the "Scout in a new session" button turn was stored."""
        self.shown_new_session_scout_offers.append(new_session_scout_offer)

    def revise_location_options(
        self, *, plan_id: UUID, session_id: UUID, user_message: str
    ) -> Plan:
        """Record the revision, or raise the set error."""
        assert self.plan is not None
        if self.revision_error is not None:
            raise self.revision_error
        self.revision_requests.append(user_message)
        return self.plan


def _with_one_session(*, plan: Plan, session_name: str) -> Plan:
    """Return the plan with one session, the test session, under the given name."""
    return plan.model_copy(
        update={
            "sessions": [
                Session(
                    session_id=SESSION_ID,
                    person_id=plan.person_id,
                    plan_id=plan.plan_id,
                    session_name=session_name,
                    created_at=plan.created_at,
                )
            ]
        }
    )


def _session_service(
    *,
    session: Session,
    scripted_responses: list[Message],
    fake_plan_service: FakePlanService | None = None,
    fake_gear_service: FakeGearService | None = None,
    fake_agent_archetype_service: FakeAgentArchetypeService | None = None,
) -> tuple[SessionService, SessionRecordingDb, ScriptedClaudeClient, FakePlanService]:
    """Build the session service over a real agent service and registry with a scripted client.

    A test that checks gear cards passes its own `fake_gear_service` and keeps
    the reference, so it can set the cards and read the recorded calls. A test
    that checks the personality's voice passes its own
    `fake_agent_archetype_service` the same way.
    """
    recording_db = SessionRecordingDb(session=session)
    scripted_client = ScriptedClaudeClient(scripted_responses=scripted_responses)
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    plan_service = fake_plan_service if fake_plan_service is not None else FakePlanService()
    plan_service.recording_db = recording_db
    gear_service = cast(GearService, fake_gear_service or FakeGearService())
    tool_registry_service = ToolRegistryService(
        plan_service=cast(PlanService, plan_service),
        gear_service=gear_service,
        plan_gear_service=cast(PlanGearService, object()),
        shot_service=cast(ShotService, object()),
        plan_reference_service=cast(PlanReferenceService, object()),
        timeline_service=cast(TimelineService, object()),
        db_service=cast(DbService, recording_db),
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, RecordingPlaceResolution()),
    )
    session_service = SessionService(
        db_service=cast(DbService, recording_db),
        agent_service=agent_service,
        plan_service=cast(PlanService, plan_service),
        gear_service=gear_service,
        tool_registry_service=tool_registry_service,
        agent_archetype_service=cast(
            AgentArchetypeService,
            fake_agent_archetype_service or FakeAgentArchetypeService(),
        ),
    )
    return session_service, recording_db, scripted_client, plan_service


def _plan_session_service(
    *, fake_plan_service: FakePlanService, scripted_responses: list[Message]
) -> tuple[SessionService, SessionRecordingDb, ScriptedClaudeClient]:
    """Build the session service for the only session of the fake plan service's plan."""
    assert fake_plan_service.plan is not None
    session_service, recording_db, scripted_client, _ = _session_service(
        session=fake_plan_service.plan.sessions[0],
        scripted_responses=scripted_responses,
        fake_plan_service=fake_plan_service,
    )
    return session_service, recording_db, scripted_client


def _send(*, session_service: SessionService, message: str = "hello") -> SessionDetail:
    """Send one user message to the only session."""
    return session_service.add_user_message(
        person_id=PERSON_ID, session_id=SESSION_ID, message=message
    )


def test_a_new_session_belongs_to_the_person_and_is_called_new_session() -> None:
    """The session is created for the person, with no plan and the default name."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )

    created_session = session_service.create_session(person_id=PERSON_ID)

    assert created_session.person_id == PERSON_ID
    assert created_session.plan_id is None
    assert recording_db.inserted_session_names == ["New Session"]


def _listed_session(*, session_id: UUID, session_name: str, plan_id: UUID | None) -> Session:
    """Build one row of `planner.list_person_sessions` for the person."""
    return Session(
        session_id=session_id,
        person_id=PERSON_ID,
        plan_id=plan_id,
        session_name=session_name,
        created_at=CREATED_AT,
    )


def _service_listing_three_sessions() -> SessionService:
    """Build a session service whose list holds a session of plan A, a session of plan B, and a general session."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )
    recording_db.listed_sessions = [
        _listed_session(session_id=PLAN_A_SESSION_ID, session_name="Miami light", plan_id=PLAN_A_ID),
        _listed_session(session_id=PLAN_B_SESSION_ID, session_name="Paris scouting", plan_id=PLAN_B_ID),
        _listed_session(session_id=SESSION_ID, session_name="Lens advice", plan_id=None),
    ]
    return session_service


def _listed_ids(sessions: list[Session]) -> list[UUID]:
    """Return the session ids in list order."""
    return [session.session_id for session in sessions]


def test_the_this_plan_filter_keeps_only_that_plans_sessions() -> None:
    """The rail inside plan A shows plan A's sessions and nothing else."""
    session_service = _service_listing_three_sessions()

    listed_sessions = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="this_plan", plan_id=PLAN_A_ID, search_text=""
    )

    assert _listed_ids(listed_sessions) == [PLAN_A_SESSION_ID]


def test_the_general_filter_keeps_only_the_sessions_with_no_plan() -> None:
    """A session moves out of General once it belongs to a plan."""
    session_service = _service_listing_three_sessions()

    listed_sessions = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="general", plan_id=PLAN_A_ID, search_text=""
    )

    assert _listed_ids(listed_sessions) == [SESSION_ID]


def test_the_all_filter_keeps_every_session_in_the_stored_order() -> None:
    """All Sessions lists plan sessions and general sessions together, newest first as stored."""
    session_service = _service_listing_three_sessions()

    listed_sessions = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="all", plan_id=None, search_text=""
    )

    assert _listed_ids(listed_sessions) == [PLAN_A_SESSION_ID, PLAN_B_SESSION_ID, SESSION_ID]


def test_the_this_plan_filter_needs_a_plan_id() -> None:
    """Without a plan there is no "this plan" to keep."""
    session_service = _service_listing_three_sessions()

    with pytest.raises(ValueError):
        session_service.list_sessions(
            person_id=PERSON_ID, session_list_filter="this_plan", plan_id=None, search_text=""
        )


def test_search_matches_a_session_name_ignoring_case_inside_the_filter() -> None:
    """The search narrows the filtered list, so a matching session outside the filter stays out."""
    session_service = _service_listing_three_sessions()

    all_matches = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="all", plan_id=None, search_text="  PARIS "
    )
    general_matches = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="general", plan_id=None, search_text="paris"
    )

    assert _listed_ids(all_matches) == [PLAN_B_SESSION_ID]
    assert general_matches == []


def test_search_matches_the_text_of_a_visible_turn() -> None:
    """A session whose name does not match is still found by what was said in it."""
    session_service, _, _, _ = _session_service(
        session=_stored_session(session_name="Lens advice"),
        scripted_responses=[_text_reply(text="A 35mm lens suits street photography.")],
    )
    _send(session_service=session_service, message="which lens for street photography?")

    matching_sessions = session_service.list_sessions(
        person_id=PERSON_ID, session_list_filter="all", plan_id=None, search_text="35MM"
    )

    assert _listed_ids(matching_sessions) == [SESSION_ID]


def test_the_person_can_rename_a_session_that_belongs_to_a_plan() -> None:
    """The rail renames plan sessions and general sessions through the same method."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(plan=build_stored_plan()), scripted_responses=[]
    )

    renamed_session = session_service.update_session_name(
        person_id=PERSON_ID, session_id=SESSION_ID, session_name="  Golden hour  "
    )

    assert recording_db.renamed_to == ["Golden hour"]
    assert renamed_session.session_name == "Golden hour"


def test_a_session_of_another_person_is_not_renamed() -> None:
    """Another person's session is reported as missing and left as it was."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )

    with pytest.raises(SessionNotFound):
        session_service.update_session_name(
            person_id=OTHER_PERSON_ID, session_id=SESSION_ID, session_name="Mine now"
        )

    assert recording_db.renamed_to == []


def test_the_person_can_archive_and_restore_a_session() -> None:
    """Archiving writes only the flag, and restoring writes it back."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )

    archived_session = session_service.set_session_archived(
        person_id=PERSON_ID, session_id=SESSION_ID, is_archived=True
    )
    restored_session = session_service.set_session_archived(
        person_id=PERSON_ID, session_id=SESSION_ID, is_archived=False
    )

    assert recording_db.archive_flags == [True, False]
    assert archived_session.is_archived is True
    assert restored_session.is_archived is False


def test_the_system_prompt_speaks_in_the_personality_and_name_the_person_chose() -> None:
    """The session's person is looked up, and their agent name and personality's voice replace a fixed tone.

    Without this, the Agent settings page would save a pick and a name that
    no reply ever used, and Claude would not know the name shown above its
    replies.
    """
    fake_agent_archetype_service = FakeAgentArchetypeService()
    session_service, _, scripted_client, _ = _session_service(
        session=_stored_session(),
        scripted_responses=[_text_reply(text="Beep. A 35mm lens suits street photography.")],
        fake_agent_archetype_service=fake_agent_archetype_service,
    )

    _send(session_service=session_service, message="which lens for street photography?")

    sent_system_prompt = str(scripted_client.messages.requests[0]["system"])
    assert fake_agent_archetype_service.requested_person_ids == [PERSON_ID]
    assert "Your name is Luna. Your voice is Production Assistant." in sent_system_prompt
    assert TEST_VOICE_PROMPT in sent_system_prompt
    assert "friendly, professional, short way" not in sent_system_prompt


def test_a_plain_answer_is_stored_after_the_users_message_and_offers_every_tool() -> None:
    """One call, no tool: both turns are visible, no plan is started, and the whole list is sent."""
    session_service, recording_db, scripted_client, fake_plan_service = _session_service(
        session=_stored_session(),
        scripted_responses=[_text_reply(text="A 35mm lens suits street photography.")],
    )

    session_detail = _send(
        session_service=session_service, message="which lens for street photography?"
    )

    stored_turns = recording_db.recorded_messages
    assert [turn["message_role"] for turn in stored_turns] == ["user", "assistant"]
    assert [turn["is_visible_to_user"] for turn in stored_turns] == [True, True]
    request = scripted_client.messages.requests[0]
    tool_names = [tool["name"] for tool in cast(list[dict[str, object]], request["tools"])]
    assert tool_names == [
        "tool_search_tool_bm25",
        "create_plan",
        "set_session_name",
        "get_shoot_schedule",
        "propose_schedule_change",
        "save_gear",
        "find_plans",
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
    assert "Plan stage" not in str(request["system"])
    assert fake_plan_service.started_plans == []
    assert session_detail.session.plan_id is None
    assert session_detail.plan is None
    assert [message.message_role for message in session_detail.messages] == [
        "user",
        "assistant",
    ]


def test_a_session_that_already_has_a_name_refuses_to_be_renamed() -> None:
    """A session is named once, so the title does not keep changing."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(session_name="Lens advice"),
        scripted_responses=[
            _tool_call(
                tool_name="set_session_name",
                tool_input={"session_name": "Street lenses"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Sure."),
        ],
    )

    _send(session_service=session_service)

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["is_error"] is True
    assert recording_db.renamed_to == []


def test_a_plan_tool_in_a_session_with_no_plan_is_refused() -> None:
    """The general session gets the plan tools too, and they tell Claude to start a plan first."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(session_name="Lens advice"),
        scripted_responses=[
            _tool_call(tool_name="get_shoot_schedule", tool_input={}, tool_use_id="tool-1"),
            _text_reply(text="There is no plan yet."),
        ],
    )

    _send(session_service=session_service, message="what is my schedule?")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["is_error"] is True
    assert "create_plan" in str(tool_result_block["content"])


def test_claude_can_name_the_session() -> None:
    """`set_session_name` renames the session through `planner.update_session_name`."""
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(),
        scripted_responses=[
            _tool_call(
                tool_name="set_session_name",
                tool_input={"session_name": "  Street lenses "},
                tool_use_id="tool-1",
            ),
            _text_reply(text="A 35mm lens suits street photography."),
        ],
    )

    _send(session_service=session_service, message="which lens for street photography?")

    assert recording_db.renamed_to == ["Street lenses"]


def test_creating_a_plan_attaches_this_session_and_collects_the_schedule_without_a_second_model_call() -> None:
    """`create_plan` ends the turn: the loop stops and the schedule step follows the tool result.

    The plan is inserted with this session's id, so the session becomes the plan's
    session. The tool call and its result are hidden. The schedule step gets no
    sentence to append, because it must follow the tool result as the next call.
    The reply already carries the new plan, so the screen needs no second read.
    """
    session_service, recording_db, scripted_client, fake_plan_service = _session_service(
        session=_stored_session(),
        scripted_responses=[
            _tool_call(
                tool_name="create_plan",
                tool_input={"user_request": "portraits in Paris tomorrow at sunset"},
                tool_use_id="tool-1",
            ),
        ],
    )

    session_detail = _send(
        session_service=session_service, message="I want portraits in Paris tomorrow at sunset"
    )

    assert fake_plan_service.started_plans == [
        {
            "user_request": "portraits in Paris tomorrow at sunset",
            "person_id": PERSON_ID,
            "session_id": SESSION_ID,
        }
    ]
    assert len(scripted_client.messages.requests) == 1
    stored_turns = recording_db.recorded_messages
    assert [turn["is_visible_to_user"] for turn in stored_turns] == [True, False, False]
    tool_result_block = cast(list[dict[str, object]], stored_turns[2]["content"])[0]
    assert tool_result_block["tool_use_id"] == "tool-1"
    assert len(fake_plan_service.collections) == 1
    collection = fake_plan_service.collections[0]
    assert collection["user_message"] is None
    last_turn = cast(dict[str, object], collection["last_turn"])
    assert last_turn["role"] == "user"
    assert cast(list[dict[str, object]], last_turn["content"])[0]["type"] == "tool_result"
    assert session_detail.plan is not None
    assert session_detail.session.plan_id == session_detail.plan.plan_id


def test_a_plan_is_started_once_per_message() -> None:
    """A second `create_plan` in the same message is not reached: the first one ends the turn."""
    session_service, _, scripted_client, fake_plan_service = _session_service(
        session=_stored_session(session_name="Paris"),
        scripted_responses=[
            _tool_call(
                tool_name="create_plan",
                tool_input={"user_request": "Paris"},
                tool_use_id="tool-1",
            ),
            _tool_call(
                tool_name="create_plan",
                tool_input={"user_request": "Paris again"},
                tool_use_id="tool-2",
            ),
        ],
    )

    _send(session_service=session_service, message="plan Paris")

    assert len(fake_plan_service.started_plans) == 1
    assert len(scripted_client.messages.requests) == 1


def test_a_plan_that_cannot_take_a_message_is_refused_before_any_model_call() -> None:
    """The plan's own checks (archived, `failed`, a search running) run before Claude is called."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan())
    fake_plan_service.message_rejection = ReplyRejected(detail="a location search is running")
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service, scripted_responses=[]
    )

    with pytest.raises(ReplyRejected, match="location search"):
        _send(session_service=session_service)

    assert recording_db.recorded_messages == []
    assert scripted_client.messages.requests == []


def test_reading_a_plan_session_returns_the_plan_and_its_cards() -> None:
    """A session of a plan comes back with its plan, in the same shape as a session with none."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan())
    session_service, _, _ = _plan_session_service(
        fake_plan_service=fake_plan_service, scripted_responses=[]
    )

    session_detail = session_service.get_session(person_id=PERSON_ID, session_id=SESSION_ID)

    assert session_detail.plan is not None
    assert session_detail.plan.plan_status == "approved"
    assert session_detail.session.session_id == SESSION_ID


def test_an_archived_session_refuses_the_message() -> None:
    """An archived session is a read-only record."""
    session_service, _, scripted_client, _ = _session_service(
        session=_stored_session(is_archived=True), scripted_responses=[]
    )

    with pytest.raises(ReplyRejected, match="archived"):
        _send(session_service=session_service)

    assert scripted_client.messages.requests == []


def test_another_persons_session_is_reported_as_missing() -> None:
    """A person who guesses a session id learns nothing about whether it exists."""
    session_service, _, scripted_client, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )

    with pytest.raises(SessionNotFound):
        session_service.add_user_message(
            person_id=OTHER_PERSON_ID, session_id=SESSION_ID, message="hello"
        )
    with pytest.raises(SessionNotFound):
        session_service.get_session(person_id=OTHER_PERSON_ID, session_id=SESSION_ID)

    assert scripted_client.messages.requests == []


def test_reading_a_session_returns_its_visible_turns_and_token_totals() -> None:
    """The session screen payload holds the session, the visible turns, and the cost."""
    session_service, _, _, _ = _session_service(
        session=_stored_session(),
        scripted_responses=[
            build_message(text="Hello!", input_tokens=10, output_tokens=3)
        ],
    )
    _send(session_service=session_service, message="hi")

    session_detail = session_service.get_session(person_id=PERSON_ID, session_id=SESSION_ID)

    assert session_detail.session.session_id == SESSION_ID
    assert len(session_detail.messages) == 2
    assert session_detail.token_usage.input_tokens == 10
    assert session_detail.token_usage.cost_usd == Decimal(0)


def test_a_plan_still_collecting_its_first_schedule_uses_the_collection_path() -> None:
    """At the `shoot_schedule` stage no tool loop runs and Claude is not called here."""
    fake_plan_service = FakePlanService(plan=build_stored_plan())
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service, scripted_responses=[]
    )

    _send(session_service=session_service, message="tomorrow at sunset")

    assert fake_plan_service.collection_messages == ["tomorrow at sunset"]
    assert recording_db.recorded_messages == []
    assert scripted_client.messages.requests == []


def test_a_plain_text_answer_is_stored_after_the_users_message_and_sends_every_tool() -> None:
    """One call, no tool: both turns are visible, and the request holds the registry's whole list."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Weather")
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[_text_reply(text="It looks clear.")],
    )

    _send(session_service=session_service, message="how is the weather?")

    stored_turns = recording_db.recorded_messages
    assert [turn["message_role"] for turn in stored_turns] == ["user", "assistant"]
    assert [turn["is_visible_to_user"] for turn in stored_turns] == [True, True]
    request = scripted_client.messages.requests[0]
    tool_names = [tool["name"] for tool in cast(list[dict[str, object]], request["tools"])]
    assert tool_names == [
        "tool_search_tool_bm25",
        "create_plan",
        "set_session_name",
        "get_shoot_schedule",
        "propose_schedule_change",
        "save_gear",
        "find_plans",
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
    assert request["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    assert "Plan stage" not in str(request["system"])
    trailing_message = cast(list[dict[str, object]], request["messages"])[-1]
    assert "The plan of this session is called " in str(trailing_message["content"])


def test_a_tool_round_stores_hidden_turns_and_answers_every_tool_call() -> None:
    """The tool call and its result are hidden, and the result carries the schedule."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Weather")
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(tool_name="get_shoot_schedule", tool_input={}, tool_use_id="tool-1"),
            _text_reply(text="You shoot architecture in Lisbon."),
        ],
    )

    _send(session_service=session_service, message="what is planned?")

    stored_turns = recording_db.recorded_messages
    assert [turn["is_visible_to_user"] for turn in stored_turns] == [True, False, False, True]
    tool_result_block = cast(list[dict[str, object]], stored_turns[2]["content"])[0]
    assert tool_result_block["tool_use_id"] == "tool-1"
    assert "architecture" in str(tool_result_block["content"])
    assert "is_error" not in tool_result_block
    second_request_messages = cast(list[dict[str, object]], scripted_client.messages.requests[1]["messages"])
    assert second_request_messages[-2]["role"] == "user"
    assert second_request_messages[-1]["role"] == "system"


def test_the_current_time_is_a_trailing_system_message_and_not_in_the_system_prompt() -> None:
    """The time changes on every message, so it must stay out of the cached start of the prompt.

    A system prompt that holds the time differs from one message to the next,
    which makes every prompt cache read miss. The time is sent after the last
    turn instead, and it is never stored in the session.
    """
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Weather")
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[_text_reply(text="It looks clear.")],
    )

    _send(session_service=session_service, message="how is the weather?")

    request = scripted_client.messages.requests[0]
    system_text = " ".join(block["text"] for block in cast(list[dict[str, str]], request["system"]))
    request_messages = cast(list[dict[str, object]], request["messages"])
    assert "The current date and time is" not in system_text
    assert request_messages[-1]["role"] == "system"
    assert str(request_messages[-1]["content"]).startswith("The current date and time is ")
    stored_contents = [str(turn["content"]) for turn in recording_db.recorded_messages]
    assert not any("current date and time" in stored_content for stored_content in stored_contents)


def test_a_proposal_card_is_stored_after_claudes_answer_not_inside_the_tool_call() -> None:
    """The card turn must follow the `tool_result`, or the API rejects the session later."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="propose_schedule_change",
                tool_input={"window_start_local": "17:00:00", "window_end_local": "19:00:00"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="I proposed an hour later. Please review it."),
        ],
    )

    _send(session_service=session_service, message="an hour later")

    assert fake_plan_service.proposed_changes == [
        ShootScheduleChange(window_start_local=time(hour=17), window_end_local=time(hour=19))
    ]
    assert [proposal.shoot_schedule_id for proposal in fake_plan_service.shown_proposals] == [
        PROPOSED_SHOOT_SCHEDULE_ID
    ]
    assert len(recording_db.recorded_messages) == 4


def test_an_option_card_is_stored_after_claudes_answer_not_inside_the_tool_call() -> None:
    """Like the proposal card, the option card turn must follow the `tool_result`."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="offer_choices",
                tool_input={
                    "options": [
                        {"chip_label": "Earlier", "content": "2:00 – 4:30 PM", "reply_text": "An hour earlier"},
                        {"chip_label": "Later", "content": "4:00 – 6:30 PM", "reply_text": "An hour later"},
                    ]
                },
                tool_use_id="tool-1",
            ),
            _text_reply(text="Earlier or later?"),
        ],
    )

    _send(session_service=session_service, message="move it an hour")

    assert [
        [choice_option.chip_label for choice_option in choice_offer.options]
        for choice_offer in fake_plan_service.shown_choice_offers
    ] == [["Earlier", "Later"]]
    assert len(recording_db.recorded_messages) == 4


def test_a_schedule_option_is_stored_as_a_proposed_schedule_version_that_apply_approves() -> None:
    """The option points at its proposed schedule version, so Apply needs no second card."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, _, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="offer_choices",
                tool_input={
                    "options": [
                        {
                            "chip_label": "Earlier",
                            "content": "2:00 – 4:30 PM",
                            "schedule_change": {"window_start_local": "14:00:00", "window_end_local": "16:30:00"},
                        },
                        {"chip_label": "Other", "content": "Something else", "reply_text": "Something else"},
                    ]
                },
                tool_use_id="tool-1",
            ),
            _text_reply(text="Earlier or later?"),
        ],
    )

    _send(session_service=session_service, message="move it an hour")

    stored_options = fake_plan_service.shown_choice_offers[0].options
    assert stored_options[0].proposed_shoot_schedule_id == PROPOSED_SHOOT_SCHEDULE_ID
    assert stored_options[0].reply_text is None
    assert stored_options[1].proposed_shoot_schedule_id is None
    assert fake_plan_service.shown_proposals == []
    assert len(fake_plan_service.proposed_changes) == 1


def test_an_option_with_both_actions_or_neither_is_refused() -> None:
    """Claude gets the validation error and can fix the option."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="offer_choices",
                tool_input={
                    "options": [
                        {"chip_label": "A", "content": "a"},
                        {"chip_label": "B", "content": "b", "reply_text": "b"},
                    ]
                },
                tool_use_id="tool-1",
            ),
            _text_reply(text="Sorry, which one?"),
        ],
    )

    _send(session_service=session_service, message="move it")

    assert fake_plan_service.shown_choice_offers == []
    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["is_error"] is True


def test_a_refused_tool_becomes_an_error_result_and_the_loop_continues() -> None:
    """Claude reads the reason and can tell the user."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    fake_plan_service.proposal_error = ScheduleChangeRejected(detail="That place was not found.")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="propose_schedule_change",
                tool_input={"locality": "Atlantis"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="I could not find that place."),
        ],
    )

    _send(session_service=session_service, message="move it to Atlantis")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["is_error"] is True
    assert tool_result_block["content"] == "That place was not found."
    assert fake_plan_service.shown_proposals == []


def test_an_unknown_tool_and_invalid_arguments_are_answered_with_errors() -> None:
    """Every `tool_use` gets a `tool_result`, so the stored session can be replayed."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(tool_name="delete_everything", tool_input={}, tool_use_id="tool-1"),
            _tool_call(
                tool_name="propose_schedule_change",
                tool_input={"shoot_date": "2026-10-20", "relative_day": {"offset_days": 1}},
                tool_use_id="tool-2",
            ),
            _text_reply(text="Sorry, that did not work."),
        ],
    )

    _send(session_service=session_service, message="do something odd")

    unknown_result = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    invalid_result = cast(list[dict[str, object]], recording_db.recorded_messages[4]["content"])[0]
    assert unknown_result["is_error"] is True
    assert "Unknown tool" in str(unknown_result["content"])
    assert invalid_result["is_error"] is True
    assert "Invalid arguments" in str(invalid_result["content"])
    assert fake_plan_service.proposed_changes == []


def test_a_tool_call_cut_off_at_the_output_limit_is_not_run_and_claude_is_told_why() -> None:
    """The cap ran out mid call, so the arguments are incomplete and the tool must not run.

    `get_shoot_schedule` takes no arguments, so `{}` is valid input and the
    tool would run if the loop only validated. The result must name the output
    limit, not a validation error, so Claude can try again with less.
    """
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="get_shoot_schedule",
                tool_input={},
                tool_use_id="tool-1",
                stop_reason="max_tokens",
            ),
            _text_reply(text="Here is a shorter answer."),
        ],
    )

    _send(session_service=session_service, message="what is planned?")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["tool_use_id"] == "tool-1"
    assert tool_result_block["is_error"] is True
    assert tool_result_block["content"] == CUT_OFF_TOOL_CALL_ERROR
    assert len(scripted_client.messages.requests) == 2


def test_a_cut_off_call_to_a_tool_that_ends_the_turn_does_not_end_the_turn() -> None:
    """`create_plan` ends the turn only when it ran; a cut-off call gets another model call."""
    session_service, recording_db, scripted_client, fake_plan_service = _session_service(
        session=_stored_session(),
        scripted_responses=[
            _tool_call(
                tool_name="create_plan",
                tool_input={},
                tool_use_id="tool-1",
                stop_reason="max_tokens",
            ),
            _text_reply(text="Tell me where and when you want to shoot."),
        ],
    )

    _send(session_service=session_service, message="I want portraits in Paris")

    assert fake_plan_service.started_plans == []
    assert len(scripted_client.messages.requests) == 2
    final_turn_blocks = cast(list[dict[str, object]], recording_db.recorded_messages[-1]["content"])
    assert final_turn_blocks[0]["text"] == "Tell me where and when you want to shoot."


def test_a_tool_that_crashes_is_answered_with_an_error_instead_of_raising() -> None:
    """A stored `tool_use` with no result would break every later message of the session."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    plan_reads_that_crash = [RuntimeError("database is down")]
    original_get_plan = fake_plan_service.get_plan

    def get_plan_that_crashes_once(*, plan_id: UUID) -> Plan:
        if plan_reads_that_crash:
            raise plan_reads_that_crash.pop()
        return original_get_plan(plan_id=plan_id)

    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(tool_name="get_shoot_schedule", tool_input={}, tool_use_id="tool-1"),
            _text_reply(text="I could not read the schedule."),
        ],
    )
    fake_plan_service.get_plan = get_plan_that_crashes_once  # type: ignore[method-assign]

    _send(session_service=session_service, message="what is planned?")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block["is_error"] is True
    assert "failed unexpectedly" in str(tool_result_block["content"])


def test_the_loop_stops_after_the_tool_round_limit() -> None:
    """A model that keeps calling tools gets an error result and a fixed visible sentence."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    endless_tool_calls = [
        _tool_call(tool_name="get_shoot_schedule", tool_input={}, tool_use_id=f"tool-{number}")
        for number in range(MAX_TOOL_ROUNDS + 1)
    ]
    session_service, recording_db, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service, scripted_responses=endless_tool_calls
    )

    _send(session_service=session_service, message="loop forever")

    assert len(scripted_client.messages.requests) == MAX_TOOL_ROUNDS + 1
    last_turns = recording_db.recorded_messages[-2:]
    limit_result = cast(list[dict[str, object]], last_turns[0]["content"])[0]
    assert limit_result["is_error"] is True
    assert last_turns[1]["content"] == TOOL_ROUND_LIMIT_MESSAGE
    assert last_turns[1]["is_visible_to_user"] is True


def test_an_empty_final_reply_gets_a_fixed_visible_sentence() -> None:
    """The user is never left with nothing after their message."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Time")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service, scripted_responses=[_empty_reply()]
    )

    _send(session_service=session_service)

    final_turn = recording_db.recorded_messages[-1]
    assert final_turn["message_role"] == "assistant"
    assert "no answer" in str(final_turn["content"])


def test_the_naming_rule_is_sent_only_while_the_session_is_called_new_session() -> None:
    """The tool is always in the list and the system prompt never changes; only the trailing message asks for a name.

    The rule disappears after the first exchange. Inside the system prompt that
    change would make the next message miss the prompt cache.
    """
    for session_name, expect_naming_rule in (("New Session", True), ("Sunset plans", False)):
        fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name=session_name)
        session_service, _, scripted_client = _plan_session_service(
            fake_plan_service=fake_plan_service,
            scripted_responses=[_text_reply(text="Hi.")],
        )

        _send(session_service=session_service)

        request = scripted_client.messages.requests[0]
        tool_names = [tool["name"] for tool in cast(list[dict[str, object]], request["tools"])]
        trailing_message = cast(list[dict[str, object]], request["messages"])[-1]
        assert "set_session_name" in tool_names
        assert "set_session_name" not in str(request["system"])
        assert ("set_session_name" in str(trailing_message["content"])) is expect_naming_rule


def test_naming_the_session_renames_it_through_the_stored_function() -> None:
    """Claude's title is written with `planner.update_session_name`, the same rename as the user's."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan())
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="set_session_name",
                tool_input={"session_name": "Sunset timing"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Happy to help."),
        ],
    )

    _send(session_service=session_service, message="when is sunset?")

    assert recording_db.renamed_to == ["Sunset timing"]


def test_a_paused_reply_is_sent_again_so_claude_can_continue() -> None:
    """A reply with `pause_turn` is not the answer: the loop calls Claude again."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Weather")
    session_service, _, scripted_client = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[_paused_reply(), _text_reply(text="It looks clear.")],
    )

    _send(session_service=session_service, message="how is the weather?")

    assert len(scripted_client.messages.requests) == 2
    second_request_messages = cast(
        list[dict[str, object]], scripted_client.messages.requests[1]["messages"]
    )
    assert second_request_messages[-1]["role"] == "assistant"


def test_a_location_revision_runs_after_claudes_answer() -> None:
    """The card search makes model calls of its own, so it waits until the tool call is answered."""
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "draft_submitted"}),
        session_name="Cards",
    )
    fake_plan_service.session_cards_wait_for_approval = True
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="revise_location_options",
                tool_input={"user_request": "something more indoors"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Looking for indoor options."),
        ],
    )

    _send(session_service=session_service, message="something more indoors")

    assert fake_plan_service.revision_requests == ["something more indoors"]
    assert len(recording_db.recorded_messages) == 4


def test_a_revision_of_approved_cards_shows_the_new_session_button() -> None:
    """Approved cards cannot be replaced, so the request becomes a new search.

    The session already holds its one set of cards, so the user gets the "Scout in
    a new session" button in this one tool call, with no refusal for Claude to
    recover from with a second call.
    """
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "approved"}),
        session_name="Cards",
    )
    fake_plan_service.session_has_cards = True
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="revise_location_options",
                tool_input={"user_request": "more floral"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Press the button below."),
        ],
    )

    _send(session_service=session_service, message="more floral")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block.get("is_error") is not True
    assert fake_plan_service.revision_requests == []
    assert fake_plan_service.built_location_options_in == []
    assert fake_plan_service.shown_new_session_scout_offers == [
        NewSessionScoutOffer(user_request="more floral")
    ]


def test_a_revision_in_a_session_with_no_cards_searches_in_this_session() -> None:
    """A session with no cards can hold a set, so the request runs as a search here."""
    fake_plan_service = FakePlanService(plan=_confirmed_plan(), session_name="Cards")
    session_service, _, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="revise_location_options",
                tool_input={"user_request": "quieter"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Looking for quieter options."),
        ],
    )

    _send(session_service=session_service, message="quieter")

    assert fake_plan_service.revision_requests == []
    assert fake_plan_service.built_location_options_in == [SESSION_ID]
    assert fake_plan_service.built_location_option_requests == ["quieter"]


def test_a_failed_location_revision_tells_the_user() -> None:
    """The plan row is restored by the plan service, and the session says the search failed."""
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "draft_submitted"}),
        session_name="Cards",
    )
    fake_plan_service.session_cards_wait_for_approval = True
    fake_plan_service.revision_error = RuntimeError("search failed")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="revise_location_options",
                tool_input={"user_request": "quieter"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Looking."),
        ],
    )

    _send(session_service=session_service, message="quieter")

    final_turn = recording_db.recorded_messages[-1]
    assert "search failed" in str(final_turn["content"])
    assert final_turn["is_visible_to_user"] is True


def test_a_location_search_runs_after_claudes_answer_and_changes_nothing_first() -> None:
    """"I want to change the location" starts a search in this session once Claude has answered.

    The search makes model calls of its own, so it waits until the tool call is
    answered, as a revision does.
    """
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "approved"}),
        session_name="Cards",
    )
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="scout_locations",
                tool_input={"user_request": "cool architecture"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Looking for options."),
        ],
    )

    _send(session_service=session_service, message="I want to change the location")

    assert fake_plan_service.built_location_options_in == [SESSION_ID]
    assert fake_plan_service.built_location_option_requests == ["cool architecture"]
    assert len(recording_db.recorded_messages) == 4


def test_a_location_search_in_a_session_with_cards_shows_a_new_session_button() -> None:
    """A session holds one set of cards, so the user gets a button for a new session.

    No search runs in this session, and no session is opened for the user: the
    button holds their words until they press it.
    """
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "approved"}),
        session_name="Cards",
    )
    fake_plan_service.session_has_cards = True
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="scout_locations",
                tool_input={"user_request": "cool architecture"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Please press the button."),
        ],
    )

    _send(session_service=session_service, message="change the location")

    tool_result_block = cast(list[dict[str, object]], recording_db.recorded_messages[2]["content"])[0]
    assert tool_result_block.get("is_error") is not True
    assert fake_plan_service.built_location_options_in == []
    assert fake_plan_service.shown_new_session_scout_offers == [
        NewSessionScoutOffer(user_request="cool architecture")
    ]


def test_a_failed_location_search_tells_the_user_nothing_changed() -> None:
    """The session says the search failed, and the plan is not touched."""
    fake_plan_service = FakePlanService(
        plan=_confirmed_plan().model_copy(update={"plan_status": "approved"}),
        session_name="Cards",
    )
    fake_plan_service.build_error = RuntimeError("search failed")
    session_service, recording_db, _ = _plan_session_service(
        fake_plan_service=fake_plan_service,
        scripted_responses=[
            _tool_call(
                tool_name="scout_locations",
                tool_input={"user_request": "cool architecture"},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Looking for options."),
        ],
    )

    _send(session_service=session_service, message="change the location")

    assert recording_db.recorded_messages[-1]["content"] == (
        "Sorry, the location search failed. Nothing about your plan changed."
    )


def test_save_gear_places_the_cards_after_claudes_answer() -> None:
    """The cards come after Claude's sentence, and the card turn names the stored card ids."""
    fake_gear_service = FakeGearService()
    gear_proposal = build_gear_proposal(session_id=SESSION_ID)
    fake_gear_service.offered_gear_proposals = [gear_proposal]
    session_service, recording_db, _, _ = _session_service(
        session=_stored_session(session_name="Gear"),
        scripted_responses=[
            _tool_call(
                tool_name="save_gear",
                tool_input={"cameras": [{"maker": "Sony", "model": "A7 IV"}]},
                tool_use_id="tool-1",
            ),
            _text_reply(text="Here is your camera. Press Save to add it."),
        ],
        fake_gear_service=fake_gear_service,
    )

    _send(session_service=session_service, message="I have a Sony A7 IV")

    visible_turns = [
        turn for turn in recording_db.recorded_messages if turn["is_visible_to_user"]
    ]
    assert [turn["message_kind"] for turn in visible_turns] == [
        "text",
        "text",
        "gear_proposals",
    ]
    assert visible_turns[-1]["message_payload"] == {
        "gear_proposal_ids": [str(gear_proposal.gear_proposal_id)]
    }
    assert fake_gear_service.proposed_gear_mentions[0].cameras[0].model == "A7 IV"


def test_a_general_session_returns_its_gear_cards() -> None:
    """The screen draws each card from the rows the session reply carries."""
    fake_gear_service = FakeGearService()
    gear_proposal = build_gear_proposal(session_id=SESSION_ID)
    fake_gear_service.session_gear_proposals = [gear_proposal]
    session_service, _, _, _ = _session_service(
        session=_stored_session(session_name="Gear"),
        scripted_responses=[],
        fake_gear_service=fake_gear_service,
    )

    session_detail = session_service.get_session(person_id=PERSON_ID, session_id=SESSION_ID)

    assert session_detail.gear_proposals == [gear_proposal]


def test_save_on_a_gear_card_goes_through_the_gear_service_and_returns_the_session() -> None:
    """The button saves with the count the person chose, then the whole session comes back."""
    fake_gear_service = FakeGearService()
    gear_proposal = build_gear_proposal(session_id=SESSION_ID)
    session_service, _, _, _ = _session_service(
        session=_stored_session(session_name="Gear"),
        scripted_responses=[],
        fake_gear_service=fake_gear_service,
    )

    session_detail = session_service.save_gear_card(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        gear_proposal_id=gear_proposal.gear_proposal_id,
        quantity=2,
    )

    assert fake_gear_service.saved_cards == [(gear_proposal.gear_proposal_id, 2)]
    assert session_detail.session.session_id == SESSION_ID


def test_a_gear_card_in_another_persons_session_is_not_found() -> None:
    """A person cannot press a card in a session they do not own, and nothing is saved."""
    fake_gear_service = FakeGearService()
    gear_proposal = build_gear_proposal(session_id=SESSION_ID)
    session_service, _, _, _ = _session_service(
        session=_stored_session(session_name="Gear"),
        scripted_responses=[],
        fake_gear_service=fake_gear_service,
    )

    with pytest.raises(SessionNotFound):
        session_service.unarchive_gear_card(
            person_id=OTHER_PERSON_ID,
            session_id=SESSION_ID,
            gear_proposal_id=gear_proposal.gear_proposal_id,
        )

    assert fake_gear_service.unarchived_card_ids == []


def test_the_add_gear_session_opens_with_a_hidden_request_and_a_visible_question() -> None:
    """The stored session starts with a user turn for the API, and the person sees only the question."""
    session_service, recording_db, scripted_client, _ = _session_service(
        session=_stored_session(), scripted_responses=[]
    )

    started_session = session_service.start_add_gear_session(person_id=PERSON_ID)

    stored_turns = recording_db.recorded_messages
    assert [turn["message_role"] for turn in stored_turns] == ["user", "assistant"]
    assert [turn["is_visible_to_user"] for turn in stored_turns] == [False, True]
    assert "What gear would you like to add?" in str(stored_turns[1]["content"])
    assert started_session.plan_id is None
    assert scripted_client.messages.requests == []
