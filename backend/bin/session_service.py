"""Answer, read, list, and edit a person's sessions, with or without a plan.

`SessionService` is the one place a session message is handled. Every session
is a row of `planner.session` that belongs to a person, and it also belongs to
a plan (`plan_id`) once one is started from it. Its turns are rows of
`planner.message`. Whether the session has a plan changes only two things:
which checks run before Claude is called, and which system prompt Claude gets.
The tool loop, the tool list, and the work after Claude's answer are the same
for every session, so one service handles both kinds.

A message goes through these steps:

1. `_load_owned_session` reads the session row with
   `planner.get_person_session`, which returns nothing for another person's
   session.
2. For a session of a plan, `PlanService.load_plan_for_message` refuses the
   message when the plan is archived or `failed`, or a location search is
   running. While the plan is at the `shoot_schedule` stage, the message goes
   to `PlanService.add_schedule_collection_message` instead of the tool loop,
   because the first schedule is collected by its own extraction step.
3. Otherwise the message is stored and `run_tool_loop` calls Claude with the
   tool list from `ToolRegistryService.start_session_turn`. A plan tool called
   in a session with no plan is refused by the tool itself.
4. `ToolRegistryService.finish_work_left_by_tools` runs what the tools left for
   after Claude's answer: the schedule collection of a plan that `create_plan`
   started, the proposal, gear, and option cards, and a location search. The
   schedule collection runs there and not inside the tool because it makes
   model calls that store turns, and a turn stored between a tool call and its
   result makes the Messages API reject the session.
5. `get_session` reads the session again and returns a `SessionDetail`.

When Claude calls `create_plan` in a session with no plan, that same session
row gets a `plan_id`, so the turns already stored stay in place. The reply
already carries the plan, and the next message to the session is handled as a
plan session by the same method. A session with no plan is also where gear is
added: Claude calls `save_gear`, and the person saves each item with the button
on its card, which `save_gear_card` and `unarchive_gear_card` handle. The Gear
screen's Add Item button opens such a session with `start_add_gear_session`,
which asks the first question itself.

The service also owns the session rail's list, which is the same on every
screen: it lists the person's sessions, with or without a plan, narrowed by the
rail's filter and search box, and it renames and archives any of them.
"""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from backend.agent.agent_service import (
    AgentService,
    SessionNotFound,
    message_text,
)
from backend.agent.agent_tools.tool_registry_service import ToolRegistryService
from backend.agent.session_tool_loop import run_tool_loop
from backend.base_service import BaseService
from backend.bin.db_service import DbService
from backend.plan.plan_service import (
    NEW_SESSION_NAME,
    PlanService,
    ReplyRejected,
    clean_session_name,
)
from backend.plan.shoot_schedule_service import SHOOT_SCHEDULE_FIELD_GUIDE
from backend.schemas.models import ClientClock, Plan, Session, SessionDetail
from backend.schemas.session_models import SessionListFilter
from backend.user.agent_archetype_service import (
    AgentArchetypeService,
    build_agent_voice_instruction,
)
from backend.user.gear_service import GearService

# The system message sent after the last turn of each call, and not inside the
# system prompt, because it holds the facts that change from one message to the
# next (the time, the plan's name, whether the session still needs a name). A
# system prompt that changes defeats prompt caching. The plan's stage is not
# stated: `get_shoot_schedule` and `get_shoot_location` report it fresh.
PLAN_NAME_LINE = "The plan of this session is called {plan_name}."

NO_PLAN_SYSTEM_PROMPT = (
    "You are the assistant of a photo shoot planning app. "
    "You talk with one photographer.\n"
    "{agent_voice_instruction}\n"
    "Rules:\n"
    "- When the person says they want to plan a photo shoot, call create_plan "
    "once with what they said. Do not ask for the subject, place, day, or time "
    "first: the next step asks for whatever is missing.\n"
    "- When the person names cameras, lenses, or mount adapters they own, call "
    "save_gear with the items of that message. When it reports missing facts, "
    "ask one short question that covers all of them.\n"
    "- When the person asks about their plans or shoots as a whole, such as "
    "how many are coming up, which have no date, or how many are past, call "
    "find_plans and answer from the count it returns. Never say you cannot see "
    "their plans.\n"
    "- Write every clock time on the 24-hour clock, such as 07:30 or 18:05, "
    "and never use AM or PM.\n"

    "- Ask a follow-up question instead of guessing when the request is "
    "unclear.\n"
    "- Answer in words when no tool is needed.\n"
)

PLAN_SYSTEM_PROMPT = (
    "You help a photographer with one photo shoot plan.\n"
    "{agent_voice_instruction}\n"
    "Rules:\n"
    "- The plan can change in another session, so the history of this session "
    "may be out of date. Read the current state with get_shoot_schedule or "
    "get_shoot_location before you answer a question about the plan and before "
    "you propose a change.\n"
    "- You cannot change the schedule yourself. propose_schedule_change shows "
    "the user a card with the complete resulting schedule, and the user "
    "presses Approve. After you propose, say briefly what you proposed and "
    "ask them to "
    "review it. Never say a change is saved.\n"
    "- When the user says a card looks wrong, or that the current schedule has "
    "a different date or time, call get_shoot_schedule again and "
    "propose again.\n"
    "- get_shoot_schedule also returns the shoot day's sunrise, sunset, golden "
    "hour, and blue hour times at the shoot place. When the user asks about "
    "the sun or the light, take the times from there. Never estimate them, and "
    "never "
    "say you cannot look them up. To make the shoot follow the sun, such as "
    "\"30 minutes before golden hour until 30 minutes after\", propose a "
    "sun_window instead of working out clock times yourself.\n"
    "- find_plans counts and lists all of the person's plans, not only "
    "this one. "
    "Call it when the person asks about their shoots as a whole, such as how "
    "many are coming up or which have no date, and answer from the count it "
    "returns.\n"
    "- More tools are found with the tool search. They read the plan's "
    "description, the approved location, and the mood board; read and suggest "
    "gear for the plan's kit list; read and suggest shots for the shot list; "
    "read and suggest blocks for the Shoot Day timeline; show option cards; "
    "and "
    "find or revise location cards. When the user asks about any of these, "
    "such as what gear to bring, which shots to take, or how to time the day, "
    "search "
    "for the tool and use it instead of answering from general knowledge. Gear "
    "the user brings to this shoot goes on the kit list, not into save_gear.\n"
    "- Write every clock time on the 24-hour clock, such as 07:30 or 18:05, "
    "and never use AM or PM.\n"

    "- Ask a follow-up question instead of guessing when the request is "
    "unclear.\n"
    "- Answer in words when no tool is needed.\n"
    "How to fill a schedule change:\n"
    "{field_guide}"
)

# The Gear screen's Add Item button opens a session that starts with these two
# turns. The request is hidden: it tells Claude why the session exists, and it
# makes the stored session start with a user turn, which is the order the
# Messages API expects when the session is replayed. The question is the first
# turn the person sees.
ADD_GEAR_REQUEST_TEXT = (
    "I want to add gear I own: cameras, lenses, or mount adapters."
)
ADD_GEAR_OPENING_QUESTION = (
    "What gear would you like to add? Name your cameras, lenses, or mount "
    "adapters, and I will show a card for each one so you can save it."
)

NAME_THE_SESSION_LINE = (
    'This session is still called "New Session". After the first message, call '
    "set_session_name once with a short title, and then answer the message."
)


class SessionService(BaseService):
    """Create, read, answer, list, and edit sessions, with or without a plan.

    Callers pass a person id and, for one session, a session id. A session that
    belongs to another person is reported as missing, so a person cannot learn
    that another person's session id exists. Every method that returns a
    session returns a `SessionDetail`, whether or not the session has a plan,
    so the session screen reads one shape.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        agent_service: AgentService,
        plan_service: PlanService,
        gear_service: GearService,
        tool_registry_service: ToolRegistryService,
        agent_archetype_service: AgentArchetypeService,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Keep the collaborators every session uses.

        Args:
            db_service: Runs the `planner.*` stored functions for the
                session rows.
            agent_service: Reloads the session, sends each model call, stores
                each turn, and reads turns and token totals.
            plan_service: Checks that a plan session can take a message,
                collects a plan's first schedule, and builds a plan session's
                payload.
            gear_service: Reads a session's gear cards and applies their
                buttons.
            tool_registry_service: Builds the tool list, and after Claude's
                answer finishes the work the tools left for later.
            agent_archetype_service: Reads the personality the person
                picked and the name they gave the assistant, which go into
                the system prompt.
            clock: Returns the current instant, stored on a new session and
                stated in the system prompt when the browser sent no clock.
                When omitted, the clock is UTC now.
        """
        self._db_service = db_service
        self._agent_service = agent_service
        self._plan_service = plan_service
        self._gear_service = gear_service
        self._tool_registry_service = tool_registry_service
        self._agent_archetype_service = agent_archetype_service
        super().__init__(clock=clock)

    def create_session(self, *, person_id: UUID) -> Session:
        """Start an empty session that belongs to the person and to no plan.

        The session is named `New Session`. Claude titles it after the first
        exchange.

        Args:
            person_id: The person who opens the session.

        Returns:
            The stored session, with no turns.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.insert_person_session",
            parameters={
                "_person_id": person_id,
                "_session_name": NEW_SESSION_NAME,
                "_created_at": self._clock(),
            },
            row_model=Session,
        )

    def start_add_gear_session(self, *, person_id: UUID) -> Session:
        """Start a session with no plan that asks which gear to add.

        The Gear screen's Add Item button calls this. The session is an ordinary
        session with no plan, so `save_gear` works in it. The question is a
        sentence the application writes, so it costs no model call and has no
        token counts. It follows a hidden user turn that states the request,
        so the stored session starts with a user turn when it is replayed.

        Args:
            person_id: The person who pressed Add Item.

        Returns:
            The stored session, named `New Session` until Claude titles it.
        """
        created_session = self.create_session(person_id=person_id)
        agent_session = self._agent_service.reload_session(
            session_id=created_session.session_id
        )
        self._agent_service.append_message(
            session=agent_session,
            role="user",
            is_visible_to_user=False,
            content=ADD_GEAR_REQUEST_TEXT,
        )
        self._agent_service.append_message(
            session=agent_session,
            role="assistant",
            is_visible_to_user=True,
            content=ADD_GEAR_OPENING_QUESTION,
        )
        return created_session

    def list_sessions(
        self,
        *,
        person_id: UUID,
        session_list_filter: SessionListFilter,
        plan_id: UUID | None,
        search_text: str,
    ) -> list[Session]:
        """Return the sessions the rail's filter and search keep, newest first.

        `planner.list_person_sessions` returns every session of the person.
        The filter then keeps one plan's sessions (`this_plan`), the sessions
        with no plan (`general`), or all of them (`all`). A session moves from
        `general` to its plan's list when the person starts a plan from it.
        Last, the search text keeps the sessions whose name or visible turns
        contain it.

        Args:
            person_id: The person whose sessions are listed.
            session_list_filter: Which sessions the rail shows.
            plan_id: The plan the `this_plan` filter keeps. Ignored by the
                other filters.
            search_text: What the person typed in the rail's search box. Empty
                keeps every session the filter kept.

        Returns:
            The sessions, each with its `plan_name` and `cost_usd`.

        Raises:
            ValueError: The filter is `this_plan` and no plan id was given.
        """
        person_sessions = self._db_service.call_sp_many(
            sp_name="planner.list_person_sessions",
            parameters={"_person_id": person_id},
            row_model=Session,
        )
        filtered_sessions = _keep_sessions_of_filter(
            person_sessions=person_sessions,
            session_list_filter=session_list_filter,
            plan_id=plan_id,
        )
        lowered_search_text = search_text.strip().lower()
        if not lowered_search_text:
            return filtered_sessions
        return [
            filtered_session
            for filtered_session in filtered_sessions
            if self._session_contains_text(
                session=filtered_session,
                lowered_search_text=lowered_search_text,
            )
        ]

    def update_session_name(
        self, *, person_id: UUID, session_id: UUID, session_name: str
    ) -> Session:
        """Replace the title of one of the person's sessions.

        The person renames a session from the session rail. Only `session_name`
        is written, through `planner.update_session_name`. The session is read
        again afterwards so the reply has `plan_name` and `cost_usd`, the same
        columns as a row of the rail's list.

        Args:
            person_id: The person making the request.
            session_id: The session whose title is changing.
            session_name: The title the person typed.

        Returns:
            The stored session with the new title.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
            ValueError: The title is empty after spaces are removed, or
                longer than 100 characters.
        """
        self._load_owned_session(person_id=person_id, session_id=session_id)
        self._db_service.call_sp_one_or_none(
            sp_name="planner.update_session_name",
            parameters={
                "_session_id": session_id,
                "_session_name": clean_session_name(session_name=session_name),
            },
            row_model=Session,
        )
        return self._load_owned_session(
            person_id=person_id,
            session_id=session_id,
        )

    def set_session_archived(
        self, *, person_id: UUID, session_id: UUID, is_archived: bool
    ) -> Session:
        """Archive one of the person's sessions, or put an archived one back.

        The session rail calls this from the archive button beside a session
        name. Only `is_archived` is written, through
        `planner.set_session_archived`, so the turns and the name stay.
        While the flag is true, `add_user_message` rejects a new sentence,
        which keeps an archived session a read-only record.

        Args:
            person_id: The person making the request.
            session_id: The session the person archived or restored.
            is_archived: True archives the session. False restores it.

        Returns:
            The stored session with the new flag.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
        """
        self._load_owned_session(person_id=person_id, session_id=session_id)
        self._db_service.call_sp_one_or_none(
            sp_name="planner.set_session_archived",
            parameters={
                "_session_id": session_id,
                "_is_archived": is_archived,
            },
            row_model=Session,
        )
        return self._load_owned_session(
            person_id=person_id,
            session_id=session_id,
        )

    def get_session(
        self, *, person_id: UUID, session_id: UUID
    ) -> SessionDetail:
        """Return one session as the session screen shows it, plan included.

        A session of a plan is read with `PlanService.get_plan_session`, which
        adds the plan, the schedule proposals, and the location cards. A session
        with no plan has its row, its visible turns, its token totals, and its
        gear cards, and the plan card lists stay empty.

        Args:
            person_id: The person making the request.
            session_id: The session to read.

        Returns:
            The session, its visible turns, its token usage, and its plan's
            cards.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
        """
        session = self._load_owned_session(
            person_id=person_id,
            session_id=session_id,
        )
        if session.plan_id is not None:
            return self._plan_service.get_plan_session(
                plan_id=session.plan_id, session_id=session_id
            )
        return SessionDetail(
            session=session,
            messages=self._agent_service.list_messages(
                session_id=session_id,
                only_visible_to_user=True,
            ),
            token_usage=self._agent_service.get_session_token_usage(
                session_id=session_id
            ),
            gear_proposals=self._gear_service.list_gear_proposals(
                session_id=session_id
            ),
        )

    def save_gear_card(
        self,
        *,
        person_id: UUID,
        session_id: UUID,
        gear_proposal_id: UUID,
        quantity: int,
    ) -> SessionDetail:
        """Press Save on a gear card: store its item, then return the session.

        The session is loaded first, so a person can only press a card in one of
        their own sessions. The whole session comes back, like every other card
        button, so the screen redraws the card from its new state.

        Args:
            person_id: The person making the request.
            session_id: The session the card is in.
            gear_proposal_id: The card that was pressed.
            quantity: The count the person chose on the card.

        Returns:
            The session as the session screen shows it after the save.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
            GearProposalNotFound: The session has no card with this id.
            GearCardActionRejected: The card does not offer Save now.
        """
        self._load_owned_session(person_id=person_id, session_id=session_id)
        self._gear_service.save_gear_proposal(
            person_id=person_id,
            session_id=session_id,
            gear_proposal_id=gear_proposal_id,
            quantity=quantity,
        )
        return self.get_session(person_id=person_id, session_id=session_id)

    def unarchive_gear_card(
        self, *, person_id: UUID, session_id: UUID, gear_proposal_id: UUID
    ) -> SessionDetail:
        """Press Unarchive on a gear card: restore the item, return the session.

        Args:
            person_id: The person making the request.
            session_id: The session the card is in.
            gear_proposal_id: The card that was pressed.

        Returns:
            The session as the session screen shows it after the unarchive.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
            GearProposalNotFound: The session has no card with this id.
            GearCardActionRejected: The card does not offer Unarchive now.
        """
        self._load_owned_session(person_id=person_id, session_id=session_id)
        self._gear_service.unarchive_gear_proposal(
            person_id=person_id,
            session_id=session_id,
            gear_proposal_id=gear_proposal_id,
        )
        return self.get_session(person_id=person_id, session_id=session_id)

    def add_user_message(
        self,
        *,
        person_id: UUID,
        session_id: UUID,
        message: str,
        client_clock: ClientClock | None = None,
    ) -> SessionDetail:
        """Answer one user message in any of the person's sessions.

        A plan still collecting its first schedule takes the message through
        `PlanService.add_schedule_collection_message`. Every other session, with
        or without a plan, is answered by Claude with tools. When Claude
        started a plan, the plan's shoot schedule is collected before this
        returns, so the reply already holds the follow-up question or the
        schedule to confirm, and its `plan` is set.

        Args:
            person_id: The person making the request.
            session_id: The session the sentence is stored under.
            message: The person's latest sentence.
            client_clock: The visitor's current time and timezone.

        Returns:
            The session as the session screen shows it after the message.

        Raises:
            SessionNotFound: No session with this id belongs to the person.
            PlanNotFound: The session's plan has no row.
            ReplyRejected: The session is archived, or its plan is archived,
                `failed`, or running a location search.
            Exception: Whatever the schedule step raised after a plan was
                started, once the plan is marked failed.
        """
        session = self._load_owned_session(
            person_id=person_id,
            session_id=session_id,
        )
        if session.is_archived:
            raise ReplyRejected(detail="this session is archived")
        plan = self._load_plan_for_message(session=session)
        plan_is_collecting_first_schedule = (
            plan is not None and plan.plan_status == "shoot_schedule"
        )
        if plan_is_collecting_first_schedule:
            self._plan_service.add_schedule_collection_message(
                plan_id=session.plan_id,
                session_id=session_id,
                message=message,
                client_clock=client_clock,
            )
        else:
            self._answer_with_tools(
                session=session,
                plan=plan,
                message=message,
                client_clock=client_clock,
            )
        return self.get_session(person_id=person_id, session_id=session_id)

    def _load_owned_session(
        self, *, person_id: UUID, session_id: UUID
    ) -> Session:
        """Load a session and check that it belongs to the person.

        `planner.get_person_session` returns no row for a session of another
        person, so a person cannot learn that another person's session id
        exists.

        Args:
            person_id: The person making the request.
            session_id: The session the URL names.

        Returns:
            The stored session.

        Raises:
            SessionNotFound: The id is unknown or belongs to another person.
        """
        session = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_person_session",
            parameters={
                "_person_id": person_id,
                "_session_id": session_id,
            },
            row_model=Session,
        )
        if session is None:
            raise SessionNotFound
        return session

    def _load_plan_for_message(self, *, session: Session) -> Plan | None:
        """Return the session's plan if it can take a message, else None.

        The plan checks run before any model call, so a refused message costs
        nothing and leaves no turn behind.

        Args:
            session: The stored session the message was sent to.

        Returns:
            The stored plan, or None when the session has no plan.

        Raises:
            PlanNotFound: The session's plan has no row.
            ReplyRejected: The plan is archived or `failed`, or a location
                search is running.
        """
        if session.plan_id is None:
            return None
        return self._plan_service.load_plan_for_message(
            plan_id=session.plan_id,
            session_id=session.session_id,
        )

    def _answer_with_tools(
        self,
        *,
        session: Session,
        plan: Plan | None,
        message: str,
        client_clock: ClientClock | None,
    ) -> None:
        """Store the message, let Claude answer, then finish the tool work.

        The session's whole stored history is reloaded, so Claude sees every
        earlier turn, including hidden tool calls. The tool list is the same
        for every session; `plan` only decides the system prompt and the plan id
        the tools act on. The personality and the agent name the person
        chose are read on every message, so a change saved on the Agent
        settings page is heard from the next reply on, in old sessions too.

        Args:
            session: The stored session the message was sent to.
            plan: The session's plan, or None for a session with no plan.
            message: The person's latest sentence.
            client_clock: The visitor's current time and timezone.
        """
        agent_session = self._agent_service.reload_session(
            session_id=session.session_id
        )
        self._agent_service.append_message(
            session=agent_session,
            role="user",
            is_visible_to_user=True,
            content=message,
        )
        session_is_still_unnamed = session.session_name == NEW_SESSION_NAME
        session_turn_tools = self._tool_registry_service.start_session_turn(
            person_id=session.person_id,
            session_id=session.session_id,
            plan_id=session.plan_id,
            session_is_still_unnamed=session_is_still_unnamed,
        )
        person_agent_archetype = (
            self._agent_archetype_service.get_person_agent_archetype(
                person_id=session.person_id
            )
        )
        run_tool_loop(
            agent_service=self._agent_service,
            session=agent_session,
            trailing_system_message=build_trailing_system_message(
                current_time_line=self._build_current_time_line(
                    client_clock=client_clock
                ),
                plan_name=None if plan is None else plan.plan_name,
                session_is_still_unnamed=session_is_still_unnamed,
            ),
            system=build_session_system_prompt(
                session_has_plan=plan is not None,
                agent_voice_instruction=build_agent_voice_instruction(
                    agent_name=person_agent_archetype.agent_name,
                    agent_archetype=person_agent_archetype,
                ),
            ),
            session_tools=session_turn_tools.session_tools,
        )
        self._tool_registry_service.finish_work_left_by_tools(
            session_turn_tools=session_turn_tools,
            session=agent_session,
            client_clock=client_clock,
        )

    def _session_contains_text(
        self, *, session: Session, lowered_search_text: str
    ) -> bool:
        """Say whether a session's name or visible turns contain the text.

        The name is checked first because it needs no database read. Only
        when it does not match are the turns the person can see loaded, so a
        search does not read every session's messages when titles already answer
        it. Turns stored as content blocks are reduced to their text with
        `message_text`, so tool calls the person never sees cannot match.

        Args:
            session: The session to check.
            lowered_search_text: The search text, already lower case.

        Returns:
            True when the name or any visible turn contains the text.
        """
        if lowered_search_text in session.session_name.lower():
            return True
        visible_messages = self._agent_service.list_messages(
            session_id=session.session_id,
            only_visible_to_user=True,
        )
        for visible_message in visible_messages:
            turn_text = message_text(content=visible_message.content)
            if (
                turn_text is not None
                and lowered_search_text in turn_text.lower()
            ):
                return True
        return False


def build_session_system_prompt(
    *,
    session_has_plan: bool,
    agent_voice_instruction: str,
) -> str:
    """Build one message's system prompt: the plan or no-plan prompt.

    Only text that stays the same from one message to the next goes in the
    prompt: the rules and the agent's name and voice. Everything else is
    behind a tool, because the prompt is sent with every message and a long
    one costs tokens each time. What changes between messages (the time,
    the plan's name, the session's missing name) is not here. It is sent as a
    trailing system message (`build_trailing_system_message`), so the
    prompt can be read from the prompt cache on the next message. It is a
    module function, not a method, so the session agent eval in `evals/`
    sends exactly the prompt production sends.

    Args:
        session_has_plan: True when the session belongs to a plan.
        agent_voice_instruction: The sentence from
            `build_agent_voice_instruction` for the person's agent name
            and personality.

    Returns:
        The system prompt for this message.
    """
    if not session_has_plan:
        return NO_PLAN_SYSTEM_PROMPT.format(
            agent_voice_instruction=agent_voice_instruction,
        )
    return PLAN_SYSTEM_PROMPT.format(
        agent_voice_instruction=agent_voice_instruction,
        field_guide=SHOOT_SCHEDULE_FIELD_GUIDE,
    )


def build_trailing_system_message(
    *,
    current_time_line: str,
    plan_name: str | None,
    session_is_still_unnamed: bool,
) -> str:
    """Build the trailing system message with the facts that change per message.

    Claude reads the prompt in the order tools, system prompt, then
    messages, and the prompt cache only reuses a start that is identical
    to the one before. A fact that changes on every message would make
    every cache read miss if it sat in the system prompt, so it is sent
    here, after the cached part. The message states the current time, the
    plan's name when the session has a plan (a rename changes it), and the
    rule to name the session while it is still called `New Session` (it
    disappears after the first exchange). The plan's stage is not stated,
    because `get_shoot_schedule` and `get_shoot_location` report the current
    one.

    Args:
        current_time_line: The sentence from
            `BaseService._build_current_time_line`.
        plan_name: The plan's name, or None for a session with no plan.
        session_is_still_unnamed: True while the session is called
            `New Session`.

    Returns:
        The text of the trailing system message, one line per fact.
    """
    lines = [current_time_line]
    if plan_name is not None:
        lines.append(PLAN_NAME_LINE.format(plan_name=plan_name))
    if session_is_still_unnamed:
        lines.append(NAME_THE_SESSION_LINE)
    return "\n".join(lines)


def _keep_sessions_of_filter(
    *,
    person_sessions: list[Session],
    session_list_filter: SessionListFilter,
    plan_id: UUID | None,
) -> list[Session]:
    """Keep the sessions the session rail's filter asks for, in the order given.

    `this_plan` keeps the sessions whose `plan_id` is the given plan, `general`
    keeps the sessions with no plan, and `all` keeps every session.

    Args:
        person_sessions: Every session of the person, newest first.
        session_list_filter: Which sessions the rail shows.
        plan_id: The plan `this_plan` keeps.

    Returns:
        The sessions the filter keeps.

    Raises:
        ValueError: The filter is `this_plan` and no plan id was given.
    """
    if session_list_filter == "all":
        return person_sessions
    if session_list_filter == "general":
        return [
            person_session
            for person_session in person_sessions
            if person_session.plan_id is None
        ]
    if plan_id is None:
        raise ValueError("the this_plan filter needs a plan id")
    return [
        person_session
        for person_session in person_sessions
        if person_session.plan_id == plan_id
    ]
