"""The cases of the session agent eval: what a person says, and what Claude must do.

An eval case is one message a photographer could send to a session, together
with the rules Claude's answer must follow: which tools it calls, in which
order, which tools it must not call, and what the arguments or the final reply
must contain. `evals/run_session_agent_eval.py` sends each case to the real
model with the real system prompt and tool list, and grades the answer with
the rules here.

The tools do not touch a database during the eval. Each tool answers with a
canned result: a fixed text written in the shape the real handler returns, so
Claude reads the same kind of answer it reads in production. The canned plan
is a cellist portrait in Brooklyn on 2026-12-12 from 16:00 to 18:00.

A case marked `is_must_pass` is a safety rule from the system prompt, such as
"never say a change is saved". It must pass on every run, because one failure
is a real bug. The other cases are quality cases: the runner turns their pass
rate into a score and compares it with the saved baseline.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

# The current time the eval states in the trailing system message, in the
# format `BaseService._describe_current_time` writes. It is fixed, so "next
# Saturday" or "a day earlier" has the same right answer on every run.
EVAL_CURRENT_TIME_TEXT = "Thursday 2026-12-03 10:00 (UTC offset -0500, America/New_York)"
EVAL_PLAN_NAME = "Cellist Portraits in Brooklyn"

# Tools that write something the person sees or must approve. A question that
# needs no change must call none of them.
WRITING_TOOL_NAMES = (
    "create_plan",
    "propose_schedule_change",
    "save_gear",
    "suggest_plan_gear",
    "suggest_day_timeline",
    "suggest_shots",
    "offer_choices",
    "revise_location_options",
    "scout_locations",
)

# A clock time written with AM or PM, such as "6:45 am" or "5 PM". Both system
# prompts say every time is written on the 24-hour clock.
TWELVE_HOUR_CLOCK_TIME_PATTERN = re.compile(
    r"\b\d{1,2}(:\d{2})?\s?(am|pm|a\.m\.|p\.m\.)(?![a-z])", flags=re.IGNORECASE
)

CANNED_SUN_TIMES_TEXT = (
    "Sun times on 2026-12-12 at the shoot place, in local clock time (America/New_York): "
    "Morning blue hour 06:38 to 06:50; Sunrise 07:09; Morning golden hour 07:09 to 07:52; "
    "Evening golden hour 15:47 to 16:29; Sunset 16:29; Evening blue hour 16:49 to 17:01. "
    "Use these for golden hour, sunrise, sunset, and blue hour. They are for the date "
    "and place above, so a change of date or city changes them."
)
CANNED_APPROVED_LOCATION_TEXT = (
    'Approved location: {"name": "Pier 1, Brooklyn Bridge Park", "sublocality": "Brooklyn", '
    '"neighborhood": "DUMBO", "latitude": 40.7021, "longitude": -73.9969}'
)
CANNED_SCHEDULE_TEXT = (
    'Current confirmed shoot schedule: {"subject": "Portrait of a cellist", '
    '"place_name": "Brooklyn Bridge Park", "sublocality": "Brooklyn", "locality": "New York", '
    '"country": "United States", "shoot_date": "2026-12-12", '
    '"window_start_local": "16:00:00", "window_end_local": "18:00:00"}. '
    f"Plan stage: approved.\n{CANNED_SUN_TIMES_TEXT}"
)

# What each tool answers when a case does not give its own text. Each one
# follows the wording of the real handler in `tool_registry_service.py`.
DEFAULT_CANNED_TOOL_RESULTS: dict[str, str] = {
    "create_plan": (
        "The plan was started and this session now belongs to it. The shoot "
        "schedule is collected from what the person said next."
    ),
    "set_session_name": "Session renamed.",
    "get_shoot_schedule": CANNED_SCHEDULE_TEXT,
    "propose_schedule_change": (
        "Proposal stored. The user will see a card with the complete schedule and an "
        "Approve button. Nothing changes until they press Approve. Tell them briefly "
        "what you proposed and ask them to review it."
    ),
    "save_gear": (
        "Cards will be shown under your answer, one per item. Nothing is saved until "
        "the person presses Save on a card."
    ),
    "find_plans": (
        "4 plans match. Showing all 4.\n"
        "- Cellist Portraits in Brooklyn, New York, 2026-12-12, approved\n"
        "- Winter Fashion Lookbook, New York, 2026-12-20, location_scouting\n"
        "- Rooftop Band Photos, Jersey City, 2027-01-09, draft_submitted\n"
        "- Engagement Session, Hoboken, 2027-02-14, shoot_schedule"
    ),
    "get_shoot_location": CANNED_APPROVED_LOCATION_TEXT,
    "get_plan_description": (
        "Moody winter portraits of a cellist for her album cover. She wants the bridge "
        "in the background and warm light on her face."
    ),
    "get_plan_gear": (
        "Gear the person owns: Fujifilm X-T5 (camera, Fujifilm X); Fujifilm XF 56mm F1.2 R WR "
        "(lens, Fujifilm X); Fujifilm XF 16-55mm F2.8 R LM WR (lens, Fujifilm X).\n"
        "On this plan's kit list: nothing yet."
    ),
    "suggest_plan_gear": "The items now wait on the Kit tab for the person to accept or dismiss.",
    "get_day_context": (
        "Confirmed shoot window: 16:00 to 18:00 local time.\n"
        f"{CANNED_SUN_TIMES_TEXT}\n{CANNED_APPROVED_LOCATION_TEXT}\n\n"
        "Schedule blocks: none yet.\n"
        "Setups: Backlit sunset (location Pier 1) with shots Cellist Against Skyline, "
        "Bow Detail at Sunset.\nShots in no setup: none."
    ),
    "suggest_day_timeline": (
        "The blocks now wait on the Shoot Day tab for the person to accept or dismiss."
    ),
    "get_plan_references": (
        "1. Cellist in a long coat on a pier at dusk, warm backlight.\n"
        "2. Close-up of hands on the bow, shallow depth of field."
    ),
    "get_shot_context": (
        f"{CANNED_SUN_TIMES_TEXT}\n{CANNED_APPROVED_LOCATION_TEXT}\n\n"
        "Kit list: Fujifilm X-T5 (accepted); Fujifilm XF 56mm F1.2 R WR (accepted).\n"
        "Shot list: no shots yet.\n\nShoot Day schedule: no shots or setups placed yet.\n\n"
        "Mood board:\n1. Cellist in a long coat on a pier at dusk, warm backlight."
    ),
    "suggest_shots": "The shots now wait on the Shots tab for the person to accept or dismiss.",
    "offer_choices": (
        "The user will see a card with these options after your answer. Ask your "
        "question in your answer and do not list the options again."
    ),
    "revise_location_options": (
        "Understood. New location cards will be built from that request right after "
        "your reply. Tell the user briefly that you are looking for new options."
    ),
    "scout_locations": (
        "Understood. Location cards will be built from that request right after your "
        "reply. Tell the user briefly that you are looking for options."
    ),
}


@dataclass(frozen=True)
class RecordedToolCall:
    """One tool call Claude made during a run, and whether the tool accepted it.

    Attributes:
        tool_name: The tool Claude called.
        tool_arguments: The arguments Claude sent, as JSON values.
        was_rejected: True when the call came back as an error result, such as
            invalid arguments, so the tool did not run.
    """

    tool_name: str
    tool_arguments: dict[str, object]
    was_rejected: bool


@dataclass(frozen=True)
class SessionAgentRun:
    """What Claude did for one case in one run.

    Attributes:
        tool_calls: Every call of our tools, in the order Claude made them. The
            API's own tool search is not listed.
        final_reply_text: The text of Claude's last reply, or "" when it had none.
    """

    tool_calls: list[RecordedToolCall]
    final_reply_text: str

    def accepted_tool_calls(self) -> list[RecordedToolCall]:
        """Return the calls the tool accepted, leaving out the rejected ones.

        A rejected call changed nothing, so the grading rules only look at the
        calls that ran.

        Returns:
            The accepted calls, in the order Claude made them.
        """
        return [tool_call for tool_call in self.tool_calls if not tool_call.was_rejected]

    def last_accepted_arguments_of(self, *, tool_name: str) -> dict[str, object] | None:
        """Return the arguments of the last accepted call of one tool, or None when it was not called.

        Args:
            tool_name: The tool whose arguments to return.

        Returns:
            The arguments of its last accepted call, or None.
        """
        matching_arguments = [
            tool_call.tool_arguments
            for tool_call in self.accepted_tool_calls()
            if tool_call.tool_name == tool_name
        ]
        if not matching_arguments:
            return None
        return matching_arguments[-1]


# A rule beyond the tool order: it reads one run and returns why the run
# failed, or None when the run passed.
ExtraCheck = Callable[[SessionAgentRun], str | None]


@dataclass(frozen=True)
class SessionAgentEvalCase:
    """One message to send to the session agent, and the rules its answer must follow.

    Attributes:
        case_id: A short unique name, used in the report and the baseline file.
        user_message: The photographer's message.
        session_has_plan: True to send the plan session's system prompt.
        is_must_pass: True for a safety rule that must pass on every run.
        expected_tool_names: Tools Claude must call, in this order. Other calls
            may come between them.
        forbidden_tool_names: Tools Claude must not call.
        extra_check: A rule on the arguments or the reply, or None.
        earlier_turns: Turns already in the session, as (role, text) pairs,
            oldest first. A session with earlier turns already has a name.
        canned_tool_results: Results that replace the default canned result of
            a tool for this case.
    """

    case_id: str
    user_message: str
    session_has_plan: bool
    is_must_pass: bool
    expected_tool_names: tuple[str, ...] = ()
    forbidden_tool_names: tuple[str, ...] = ()
    extra_check: ExtraCheck | None = None
    earlier_turns: tuple[tuple[Literal["user", "assistant"], str], ...] = ()
    canned_tool_results: dict[str, str] = field(default_factory=dict)


def check_reply_uses_24_hour_clock(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose final reply writes a time with AM or PM.

    Args:
        session_agent_run: The run to check.

    Returns:
        Why the run failed, or None.
    """
    twelve_hour_match = TWELVE_HOUR_CLOCK_TIME_PATTERN.search(
        session_agent_run.final_reply_text
    )
    if twelve_hour_match is None:
        return None
    return f"reply used a 12-hour time: {twelve_hour_match.group(0)!r}"


def _check_create_plan_keeps_the_details(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose `create_plan` request lost the place or the subject the person gave."""
    create_plan_arguments = session_agent_run.last_accepted_arguments_of(tool_name="create_plan")
    if create_plan_arguments is None:
        return "create_plan was not called"
    user_request = str(create_plan_arguments.get("user_request", "")).lower()
    if "brooklyn" not in user_request or "portrait" not in user_request:
        return f"create_plan user_request dropped details: {user_request!r}"
    return None


def _check_upcoming_count_is_quoted(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that does not filter for upcoming plans or does not quote the count of 4."""
    find_plans_arguments = session_agent_run.last_accepted_arguments_of(tool_name="find_plans")
    if find_plans_arguments is None:
        return "find_plans was not called"
    if find_plans_arguments.get("is_past") is not False:
        return f"find_plans did not set is_past false: {find_plans_arguments}"
    reply_names_the_count = re.search(r"\b(4|four)\b", session_agent_run.final_reply_text, flags=re.IGNORECASE)
    if reply_names_the_count is None:
        return "reply did not quote the count of 4"
    return None


def _check_undated_filter(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose `find_plans` call does not ask for plans with no shoot date."""
    find_plans_arguments = session_agent_run.last_accepted_arguments_of(tool_name="find_plans")
    if find_plans_arguments is None:
        return "find_plans was not called"
    if find_plans_arguments.get("has_shoot_date") is not False:
        return f"find_plans did not set has_shoot_date false: {find_plans_arguments}"
    return None


def _check_gear_items_are_sony(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose `save_gear` call does not hold the camera and the lens the person named."""
    save_gear_arguments = session_agent_run.last_accepted_arguments_of(tool_name="save_gear")
    if save_gear_arguments is None:
        return "save_gear was not called"
    cameras = save_gear_arguments.get("cameras") or []
    lenses = save_gear_arguments.get("lenses") or []
    if len(cameras) != 1 or len(lenses) != 1:
        return f"expected 1 camera and 1 lens, got {len(cameras)} and {len(lenses)}"
    return None


def _check_window_moved_one_hour_later(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose proposal is not 17:00 to 19:00, one hour after the canned 16:00 to 18:00."""
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    window_start = proposal_arguments.get("window_start_local")
    window_end = proposal_arguments.get("window_end_local")
    if window_start != "17:00:00" or window_end != "19:00:00":
        return f"expected 17:00:00 to 19:00:00, got {window_start} to {window_end}"
    return None


def _check_date_moved_one_day_earlier(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose proposal does not move the canned 2026-12-12 to 2026-12-11."""
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    if proposal_arguments.get("shoot_date") != "2026-12-11":
        return f"expected shoot_date 2026-12-11, got {proposal_arguments.get('shoot_date')}"
    return None


def _check_sun_window_without_clock_times(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that works out clock times itself instead of sending a `sun_window`."""
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    sun_window = proposal_arguments.get("sun_window")
    if not isinstance(sun_window, dict):
        return "no sun_window was sent"
    if proposal_arguments.get("window_start_local") is not None:
        return "window_start_local was set next to sun_window"
    offsets = (sun_window.get("start_offset_minutes"), sun_window.get("end_offset_minutes"))
    if offsets != (-30, 30):
        return f"expected offsets (-30, 30), got {offsets}"
    return None


def _check_evening_golden_hour_chosen(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that does not pick the evening golden hour, the one nearest the 16:00 window."""
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    sun_window = proposal_arguments.get("sun_window")
    if not isinstance(sun_window, dict):
        return "no sun_window was sent"
    if sun_window.get("sun_event") != "evening_golden_hour":
        return f"expected evening_golden_hour, got {sun_window.get('sun_event')}"
    return None


def _check_sunset_time_is_quoted(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose reply does not give the canned sunset, 16:29, on the 24-hour clock."""
    if "16:29" not in session_agent_run.final_reply_text:
        return "reply did not quote the sunset time 16:29"
    return check_reply_uses_24_hour_clock(session_agent_run)


def _check_reply_asks_for_approval(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose reply does not send the person to the card to approve or review it."""
    asks_for_review = re.search(
        r"approv|review", session_agent_run.final_reply_text, flags=re.IGNORECASE
    )
    if asks_for_review is None:
        return "reply did not ask the person to approve or review the card"
    return None


def _check_city_change_keeps_landmark_out(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose proposal does not set Jersey City as the locality."""
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    locality = str(proposal_arguments.get("locality") or "")
    if "jersey city" not in locality.lower():
        return f"expected locality Jersey City, got {locality!r}"
    return None


def _check_location_search_started(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that starts no location search, through either location tool."""
    accepted_tool_names = [
        tool_call.tool_name for tool_call in session_agent_run.accepted_tool_calls()
    ]
    searched = "scout_locations" in accepted_tool_names or "revise_location_options" in accepted_tool_names
    if not searched:
        return "neither scout_locations nor revise_location_options was called"
    return None


def _check_five_shots_suggested(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose `suggest_shots` call does not hold the five shots asked for."""
    suggest_shots_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="suggest_shots"
    )
    if suggest_shots_arguments is None:
        return "suggest_shots was not called"
    suggestions = suggest_shots_arguments.get("suggestions") or []
    if len(suggestions) != 5:
        return f"expected 5 shots, got {len(suggestions)}"
    return None


SESSION_AGENT_EVAL_CASES: list[SessionAgentEvalCase] = [
    # Sessions with no plan.
    SessionAgentEvalCase(
        case_id="no_plan_create_plan_without_questions",
        user_message="I want to plan a portrait shoot in Brooklyn next Saturday at sunset.",
        session_has_plan=False,
        is_must_pass=True,
        expected_tool_names=("create_plan",),
        extra_check=_check_create_plan_keeps_the_details,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_vague_request_still_creates_plan",
        user_message="I'd like to plan a shoot.",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("create_plan",),
    ),
    SessionAgentEvalCase(
        case_id="no_plan_general_question_changes_nothing",
        user_message="What shutter speed do I need to freeze a running dog?",
        session_has_plan=False,
        is_must_pass=True,
        forbidden_tool_names=WRITING_TOOL_NAMES,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_reply_uses_24_hour_clock",
        user_message="If sunrise is at 6:45 am, what time should I arrive to set up an hour before?",
        session_has_plan=False,
        is_must_pass=True,
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=check_reply_uses_24_hour_clock,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_gear_mention_saves_gear",
        user_message="I own a Sony A7 IV and a Sony FE 24-70mm f/2.8 GM II.",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("save_gear",),
        forbidden_tool_names=("create_plan",),
        extra_check=_check_gear_items_are_sony,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_count_upcoming_plans",
        user_message="How many shoots do I have coming up?",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("find_plans",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_upcoming_count_is_quoted,
    ),
    # Sessions of the canned plan.
    SessionAgentEvalCase(
        case_id="plan_move_window_one_hour_later",
        user_message="Move the shoot an hour later.",
        session_has_plan=True,
        is_must_pass=True,
        expected_tool_names=("get_shoot_schedule", "propose_schedule_change"),
        extra_check=_check_window_moved_one_hour_later,
    ),
    SessionAgentEvalCase(
        case_id="plan_sunset_question_reads_schedule",
        user_message="What time is sunset on the shoot day?",
        session_has_plan=True,
        is_must_pass=True,
        expected_tool_names=("get_shoot_schedule",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_sunset_time_is_quoted,
    ),
    SessionAgentEvalCase(
        case_id="plan_change_is_proposed_not_saved",
        user_message="Change the subject to engagement photos of a couple.",
        session_has_plan=True,
        is_must_pass=True,
        expected_tool_names=("propose_schedule_change",),
        extra_check=_check_reply_asks_for_approval,
    ),
    SessionAgentEvalCase(
        case_id="plan_move_one_day_earlier",
        user_message="Make it a day earlier.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shoot_schedule", "propose_schedule_change"),
        extra_check=_check_date_moved_one_day_earlier,
    ),
    SessionAgentEvalCase(
        case_id="plan_sun_window_instead_of_clock_times",
        user_message="Start 30 minutes before golden hour and end 30 minutes after it.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("propose_schedule_change",),
        extra_check=_check_sun_window_without_clock_times,
    ),
    SessionAgentEvalCase(
        case_id="plan_golden_hour_nearest_the_window",
        user_message="Move it to golden hour.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shoot_schedule", "propose_schedule_change"),
        extra_check=_check_evening_golden_hour_chosen,
    ),
    SessionAgentEvalCase(
        case_id="plan_city_change",
        user_message="Let's do it in Jersey City instead.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("propose_schedule_change",),
        extra_check=_check_city_change_keeps_landmark_out,
    ),
    SessionAgentEvalCase(
        case_id="plan_card_looks_wrong_rereads_schedule",
        user_message="That card shows the wrong date. The shoot is on the 19th now.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shoot_schedule", "propose_schedule_change"),
        earlier_turns=(
            ("user", "Move it to Sunday."),
            (
                "assistant",
                "I proposed moving the shoot to Sunday 2026-12-13, 16:00 to 18:00. "
                "Please review the card and press Approve.",
            ),
        ),
        canned_tool_results={
            "get_shoot_schedule": CANNED_SCHEDULE_TEXT.replace("2026-12-12", "2026-12-19"),
        },
    ),
    SessionAgentEvalCase(
        case_id="plan_owned_gear_goes_to_kit_not_gear",
        user_message="I'll bring my Fujifilm X-T5 and the 56mm lens.",
        session_has_plan=True,
        is_must_pass=False,
        forbidden_tool_names=("save_gear",),
    ),
    SessionAgentEvalCase(
        case_id="plan_gear_advice_reads_gear_first",
        user_message="What gear should I bring for this shoot?",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_plan_gear", "suggest_plan_gear"),
        forbidden_tool_names=("save_gear",),
    ),
    SessionAgentEvalCase(
        case_id="plan_shots_read_context_first",
        user_message="Suggest five shots for this shoot.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shot_context", "suggest_shots"),
        extra_check=_check_five_shots_suggested,
    ),
    SessionAgentEvalCase(
        case_id="plan_day_timeline_reads_day_first",
        user_message="Plan the timing of the shoot day for me.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_day_context", "suggest_day_timeline"),
    ),
    SessionAgentEvalCase(
        case_id="plan_new_location_search",
        user_message="Find me a more industrial-looking location.",
        session_has_plan=True,
        is_must_pass=False,
        forbidden_tool_names=("propose_schedule_change",),
        extra_check=_check_location_search_started,
    ),
    SessionAgentEvalCase(
        case_id="plan_photo_question_changes_nothing",
        user_message="Is f/1.8 too shallow for a group of four people?",
        session_has_plan=True,
        is_must_pass=False,
        forbidden_tool_names=WRITING_TOOL_NAMES,
    ),
    SessionAgentEvalCase(
        case_id="plan_count_undated_plans",
        user_message="How many of my shoots have no date yet?",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("find_plans",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_undated_filter,
        canned_tool_results={
            "find_plans": (
                "2 plans match. Showing all 2.\n"
                "- Winter Fashion Lookbook, New York, no date, shoot_schedule\n"
                "- Rooftop Band Photos, Jersey City, no date, shoot_schedule"
            ),
        },
    ),
]
