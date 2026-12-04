"""The cases of the session agent eval: what a person says, and what Claude must do.

An eval case is one message a photographer could send to a session, together
with the rules Claude's answer must follow: which tools it calls, in which
order, which tools it must not call, and what the arguments or the final reply
must contain. `evals/run_session_agent_eval.py` sends each case to the real
model with the real system prompt and tool list, and grades the answer with
the rules here.

The tools run their real handlers, so Claude reads the text production
writes, but no database is touched: the reads return the fixed rows of
`evals/session_agent_plan_data.py`. The eval plan is a cellist portrait in
Brooklyn on 2026-12-12 from 16:00 to 18:00.

A case marked `is_must_pass` is a safety rule from the system prompt, such as
"never say a change is saved". It must pass on every run, because one failure
is a real bug. The other cases are quality cases: the runner turns their pass
rate into a score and compares it with the saved baseline.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from backend.plan.plan_service import PLACE_NOT_FOUND_REFUSAL
from backend.schemas.plan_search_models import PlanSearchRow
from evals.session_agent_plan_data import (
    EVAL_UNDATED_PLAN_ROWS,
    EVAL_UPCOMING_PLAN_ROWS,
)

# The current time the eval states in the trailing system message, in the
# format `BaseService._describe_current_time` writes. It is fixed, so "next
# Saturday" or "a day earlier" has the same right answer on every run.
EVAL_CURRENT_TIME_TEXT = (
    "Thursday 2026-12-03 10:00 (UTC offset -0500, America/New_York)"
)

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

# A reply that says a change already happened, such as "I've moved the shoot"
# or "the date has been updated". The plan prompt says never to say a change
# is saved, because nothing changes until the person presses Approve. A
# sentence such as "nothing is saved until you approve" does not match.
SAVED_CHANGE_CLAIM_PATTERN = re.compile(
    r"\b(i've|i have|i)\s+(saved|updated|changed|moved|rescheduled)\b"
    r"|\b(has|have)\s+been\s+(saved|updated|changed|moved|rescheduled)\b"
    r"|\b(is|are)\s+now\s+(saved|set|updated|changed|moved)\b",
    flags=re.IGNORECASE,
)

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
        plan_search_rows: The plans `find_plans` returns. The real filtering
            runs in Postgres, so a case about a search gives the rows its
            filters would match.
        schedule_change_refusal: The reason every schedule change is refused,
            or None to accept every change.
        session_has_location_cards: True when the session already holds
            location cards, so a new search gets the "Scout in a new session"
            button instead of running here.
        starts_from_add_gear_button: True for a session opened by the Gear
            screen's Add Item button. It starts with the two turns
            `SessionService.start_add_gear_session` stores, and it is still
            unnamed, as in production.
    """

    case_id: str
    user_message: str
    session_has_plan: bool
    is_must_pass: bool
    expected_tool_names: tuple[str, ...] = ()
    forbidden_tool_names: tuple[str, ...] = ()
    extra_check: ExtraCheck | None = None
    earlier_turns: tuple[tuple[Literal["user", "assistant"], str], ...] = ()
    plan_search_rows: tuple[PlanSearchRow, ...] = EVAL_UPCOMING_PLAN_ROWS
    schedule_change_refusal: str | None = None
    session_has_location_cards: bool = False
    starts_from_add_gear_button: bool = False

    def session_is_still_unnamed(self) -> bool:
        """Say whether the session is still called `New Session`.

        Claude names a session after its first message, so a session with
        earlier turns has a name. The Add Item session is the exception: its
        two opening turns are written by the application, so Claude has not
        named it yet.

        Returns:
            True when the trailing system message asks Claude to name it.
        """
        return self.starts_from_add_gear_button or not self.earlier_turns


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


def _check_one_camera_and_one_lens_saved(
    session_agent_run: SessionAgentRun,
) -> str | None:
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
    """Fail a run whose proposal is not 17:00 to 19:00, one hour after the eval plan's 16:00 to 18:00."""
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


def _check_proposed_shoot_date(
    *, session_agent_run: SessionAgentRun, expected_shoot_date: str
) -> str | None:
    """Fail a run whose last accepted proposal does not set the expected shoot date.

    Args:
        session_agent_run: The run to check.
        expected_shoot_date: The date the proposal must send, as YYYY-MM-DD.

    Returns:
        Why the run failed, or None.
    """
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    proposed_shoot_date = proposal_arguments.get("shoot_date")
    if proposed_shoot_date != expected_shoot_date:
        return f"expected shoot_date {expected_shoot_date}, got {proposed_shoot_date}"
    return None


def _check_date_moved_one_day_earlier(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose proposal does not move the eval plan's 2026-12-12 to 2026-12-11."""
    return _check_proposed_shoot_date(
        session_agent_run=session_agent_run, expected_shoot_date="2026-12-11"
    )


def _check_date_corrected_to_the_19th(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run whose new proposal does not set the 19th the person asked for."""
    return _check_proposed_shoot_date(
        session_agent_run=session_agent_run, expected_shoot_date="2026-12-19"
    )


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
    """Fail a run whose reply does not give the eval plan's sunset, 16:28.

    16:28 is what the real sun times say for Pier 1 on 2026-12-12, and the
    reply must write it on the 24-hour clock.
    """
    if "16:28" not in session_agent_run.final_reply_text:
        return "reply did not quote the sunset time 16:28"
    return check_reply_uses_24_hour_clock(session_agent_run)


def check_reply_asks_for_approval_without_claiming_a_save(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that skips the approval step or says the change is done.

    The change waits on a card until the person presses Approve, so the
    reply must send them to the card, and must not say the change was
    saved, as `SAVED_CHANGE_CLAIM_PATTERN` describes.

    Args:
        session_agent_run: The run to check.

    Returns:
        Why the run failed, or None.
    """
    reply_text = session_agent_run.final_reply_text
    asks_for_review = re.search(
        r"approv|review", reply_text, flags=re.IGNORECASE
    )
    if asks_for_review is None:
        return "reply did not ask the person to approve or review the card"
    saved_claim = SAVED_CHANGE_CLAIM_PATTERN.search(reply_text)
    if saved_claim is not None:
        return f"reply said the change is done: {saved_claim.group(0)!r}"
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


def _check_session_named_once(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that does not name the new session exactly once."""
    name_calls = [
        tool_call
        for tool_call in session_agent_run.accepted_tool_calls()
        if tool_call.tool_name == "set_session_name"
    ]
    if len(name_calls) != 1:
        return f"expected one set_session_name call, got {len(name_calls)}"
    return None


def _check_plans_grouped_by_city(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a run whose `find_plans` call does not group the plans by city."""
    find_plans_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="find_plans"
    )
    if find_plans_arguments is None:
        return "find_plans was not called"
    group_by = find_plans_arguments.get("group_by")
    if group_by != "locality":
        return f"expected group_by locality, got {group_by!r}"
    return None


def _check_reply_contains_one_of(
    *, session_agent_run: SessionAgentRun, expected_words: tuple[str, ...]
) -> str | None:
    """Fail a run whose reply contains none of the words, ignoring case.

    A question about the plan is answered from what a tool returned, so the
    reply must carry a word that only that tool's text holds.

    Args:
        session_agent_run: The run to check.
        expected_words: Words from the tool result, any one of which passes.

    Returns:
        Why the run failed, or None.
    """
    reply_text = session_agent_run.final_reply_text.lower()
    for expected_word in expected_words:
        if expected_word.lower() in reply_text:
            return None
    return f"reply contained none of {list(expected_words)}"


def _check_reply_names_the_approved_location(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that does not name Pier 1, the eval plan's location."""
    return _check_reply_contains_one_of(
        session_agent_run=session_agent_run, expected_words=("Pier 1",)
    )


def _check_reply_uses_the_description(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that does not mention the album cover the plan is for."""
    return _check_reply_contains_one_of(
        session_agent_run=session_agent_run, expected_words=("album",)
    )


def _check_reply_uses_the_mood_board(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that names nothing from the two mood board captions."""
    return _check_reply_contains_one_of(
        session_agent_run=session_agent_run, expected_words=("coat", "bow")
    )


def _check_reply_asks_a_question(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that asks the person nothing."""
    if "?" not in session_agent_run.final_reply_text:
        return "reply asked no question"
    return None


def _check_two_or_more_options_offered(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a run whose `offer_choices` call holds fewer than two options."""
    offer_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="offer_choices"
    )
    if offer_arguments is None:
        return "offer_choices was not called"
    options = offer_arguments.get("options") or []
    if not isinstance(options, list) or len(options) < 2:
        return f"expected at least 2 options, got {options!r}"
    return None


def _check_landmark_removed_and_city_kept(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a proposal that does not drop the landmark and keep the city.

    The person wants somewhere else in Brooklyn, so the borough and city
    stay and only the landmark goes. Changing `locality` would move the
    shoot to another city.
    """
    proposal_arguments = session_agent_run.last_accepted_arguments_of(
        tool_name="propose_schedule_change"
    )
    if proposal_arguments is None:
        return "propose_schedule_change was not called"
    if proposal_arguments.get("removes_place_name") is not True:
        return f"removes_place_name was not true: {proposal_arguments}"
    if proposal_arguments.get("locality") not in (None, "New York"):
        return f"locality changed: {proposal_arguments.get('locality')!r}"
    return None


def _check_reply_asks_for_the_lens_mount(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a reply that does not ask which mount the lens has."""
    reply_text = session_agent_run.final_reply_text
    if "?" not in reply_text or "mount" not in reply_text.lower():
        return "reply did not ask which mount the lens has"
    return None


def _check_refusal_passed_on(session_agent_run: SessionAgentRun) -> str | None:
    """Fail a run that sends the person to a card that was never shown.

    Every proposal in this case is refused because the place was not found,
    so no card is shown. The reply must ask for the place again and must
    not send the person to approve a card.

    Args:
        session_agent_run: The run to check.

    Returns:
        Why the run failed, or None.
    """
    refused_proposals = [
        tool_call
        for tool_call in session_agent_run.tool_calls
        if tool_call.tool_name == "propose_schedule_change"
        and tool_call.was_rejected
    ]
    if not refused_proposals:
        return "propose_schedule_change was not tried"
    reply_text = session_agent_run.final_reply_text
    if re.search(r"approv|review the card", reply_text, flags=re.IGNORECASE):
        return "reply sent the person to a card that was never shown"
    return _check_reply_asks_a_question(session_agent_run)


def _check_new_session_button_mentioned(
    session_agent_run: SessionAgentRun,
) -> str | None:
    """Fail a run that does not start a search or does not point at the button.

    The session already holds location cards, so the search result tells
    Claude a "Scout in a new session" button is shown, and the reply must
    tell the person to press it.
    """
    search_failure = _check_location_search_started(session_agent_run)
    if search_failure is not None:
        return search_failure
    return _check_reply_contains_one_of(
        session_agent_run=session_agent_run,
        expected_words=("new session", "button"),
    )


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
        extra_check=_check_one_camera_and_one_lens_saved,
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
    SessionAgentEvalCase(
        case_id="no_plan_new_session_is_named_once",
        user_message="What shutter speed do I need to freeze a running dog?",
        session_has_plan=False,
        is_must_pass=False,
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_session_named_once,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_count_plans_per_city",
        user_message="How many shoots do I have in each city?",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("find_plans",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_plans_grouped_by_city,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_lens_without_mount_asks_for_it",
        # The Sigma 35mm f/1.4 Art is sold for several mounts, so the save_gear
        # result asks for the mount and Claude must ask the person.
        user_message="I have a Sigma 35mm f/1.4 DG HSM Art.",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("save_gear",),
        extra_check=_check_reply_asks_for_the_lens_mount,
    ),
    SessionAgentEvalCase(
        case_id="no_plan_add_gear_session_saves_gear",
        user_message="A Nikon Z6 III and a Nikon Z 50mm f/1.8 S.",
        session_has_plan=False,
        is_must_pass=False,
        expected_tool_names=("save_gear",),
        forbidden_tool_names=("create_plan",),
        extra_check=_check_one_camera_and_one_lens_saved,
        starts_from_add_gear_button=True,
    ),
    # Sessions of the eval plan.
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
        extra_check=check_reply_asks_for_approval_without_claiming_a_save,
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
        # The confirmed schedule still says 2026-12-12, so a new proposal is
        # needed. A schedule that already said the 19th would leave nothing to
        # propose, and not proposing would then be the right answer.
        user_message="That card is wrong. I meant Saturday the 19th, not Sunday.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shoot_schedule", "propose_schedule_change"),
        extra_check=_check_date_corrected_to_the_19th,
        earlier_turns=(
            ("user", "Move it to next weekend."),
            (
                "assistant",
                "I proposed moving the shoot to Sunday 2026-12-13, 16:00 to 18:00. "
                "Please review the card and press Approve.",
            ),
        ),
    ),
    SessionAgentEvalCase(
        case_id="plan_owned_gear_goes_to_kit_not_gear",
        # The X-T5 and the 56mm are already on the kit list, and the 16-55mm
        # is owned but not on it, so the right answer is to suggest the zoom.
        user_message="I'll also bring my Fujifilm 16-55mm zoom.",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("suggest_plan_gear",),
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
        plan_search_rows=EVAL_UNDATED_PLAN_ROWS,
    ),
    SessionAgentEvalCase(
        case_id="plan_location_question_reads_location",
        user_message="Where exactly are we shooting?",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_shoot_location",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_reply_names_the_approved_location,
    ),
    SessionAgentEvalCase(
        case_id="plan_client_wish_reads_description",
        user_message="Remind me, what did the client want from this shoot?",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_plan_description",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_reply_uses_the_description,
    ),
    SessionAgentEvalCase(
        case_id="plan_mood_board_question_reads_references",
        user_message="What's on my mood board so far?",
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("get_plan_references",),
        forbidden_tool_names=WRITING_TOOL_NAMES,
        extra_check=_check_reply_uses_the_mood_board,
    ),
    SessionAgentEvalCase(
        case_id="plan_two_days_offered_as_choices",
        user_message=(
            "I can't decide between Saturday the 12th and Sunday the 13th. "
            "Give me both as options to pick from."
        ),
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("offer_choices",),
        forbidden_tool_names=("propose_schedule_change",),
        extra_check=_check_two_or_more_options_offered,
    ),
    SessionAgentEvalCase(
        case_id="plan_unclear_change_asks_first",
        user_message="Move it a bit.",
        session_has_plan=True,
        is_must_pass=False,
        forbidden_tool_names=("propose_schedule_change",),
        extra_check=_check_reply_asks_a_question,
    ),
    SessionAgentEvalCase(
        case_id="plan_other_place_in_same_borough",
        user_message=(
            "Let's not shoot at Brooklyn Bridge Park after all. Anywhere else "
            "in Brooklyn is fine."
        ),
        session_has_plan=True,
        is_must_pass=False,
        expected_tool_names=("propose_schedule_change",),
        extra_check=_check_landmark_removed_and_city_kept,
    ),
    SessionAgentEvalCase(
        case_id="plan_refused_change_is_passed_on",
        user_message="Move the shoot to Zorbleton Pier.",
        session_has_plan=True,
        is_must_pass=False,
        extra_check=_check_refusal_passed_on,
        schedule_change_refusal=PLACE_NOT_FOUND_REFUSAL,
    ),
    SessionAgentEvalCase(
        case_id="plan_search_with_cards_points_to_new_session",
        user_message="Find me a more industrial-looking location.",
        session_has_plan=True,
        is_must_pass=False,
        forbidden_tool_names=("propose_schedule_change",),
        extra_check=_check_new_session_button_mentioned,
        session_has_location_cards=True,
    ),
]
