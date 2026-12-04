"""Tests for the grading rules of the session agent eval, with no model call.

`evals/run_session_agent_eval.py` turns a session's stored turns into a
`SessionAgentRun` and grades it against a case. A mistake here would make the
eval pass a run that broke a rule, or fail a run that followed it, so these
tests feed hand-written turns through the same functions.
"""

from evals.run_session_agent_eval import (
    CaseResult,
    calculate_quality_score_percent,
    decide_eval_passed,
    extract_session_agent_run,
    find_first_expected_tool_missing_in_order,
    grade_session_agent_run,
)
from evals.session_agent_cases import (
    SessionAgentEvalCase,
    check_reply_asks_for_approval_without_claiming_a_save,
    check_reply_uses_24_hour_clock,
)


def _build_tool_call_turns(
    *, tool_name: str, tool_arguments: dict[str, object], tool_use_id: str, is_error: bool
) -> list[dict[str, object]]:
    """Return the assistant turn that calls one tool and the user turn that answers it."""
    tool_result_block: dict[str, object] = {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": "result",
    }
    if is_error:
        tool_result_block["is_error"] = True
    return [
        {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": tool_use_id, "name": tool_name, "input": tool_arguments}
            ],
        },
        {"role": "user", "content": [tool_result_block]},
    ]


def test_extract_marks_rejected_calls_and_reads_final_text() -> None:
    """A call answered with is_error is marked rejected, and the last reply's text is kept."""
    messages: list[dict[str, object]] = [{"role": "user", "content": "Move it an hour later."}]
    messages += _build_tool_call_turns(
        tool_name="propose_schedule_change", tool_arguments={}, tool_use_id="call_1", is_error=True
    )
    messages += _build_tool_call_turns(
        tool_name="propose_schedule_change",
        tool_arguments={"window_start_local": "17:00:00"},
        tool_use_id="call_2",
        is_error=False,
    )
    messages.append(
        {"role": "assistant", "content": [{"type": "text", "text": "Please review the card."}]}
    )

    session_agent_run = extract_session_agent_run(messages=messages)

    assert [tool_call.was_rejected for tool_call in session_agent_run.tool_calls] == [True, False]
    assert session_agent_run.last_accepted_arguments_of(tool_name="propose_schedule_change") == {
        "window_start_local": "17:00:00"
    }
    assert session_agent_run.final_reply_text == "Please review the card."


def test_expected_tools_must_be_called_in_order() -> None:
    """Other calls may come between the expected ones, but the order must hold."""
    assert (
        find_first_expected_tool_missing_in_order(
            expected_tool_names=["get_shoot_schedule", "propose_schedule_change"],
            called_tool_names=["set_session_name", "get_shoot_schedule", "propose_schedule_change"],
        )
        is None
    )
    assert (
        find_first_expected_tool_missing_in_order(
            expected_tool_names=["get_shoot_schedule", "propose_schedule_change"],
            called_tool_names=["propose_schedule_change", "get_shoot_schedule"],
        )
        == "propose_schedule_change"
    )


def test_grade_ignores_rejected_forbidden_call() -> None:
    """A forbidden tool that was rejected changed nothing, so it does not fail the run."""
    eval_case = SessionAgentEvalCase(
        case_id="example",
        user_message="Hello",
        session_has_plan=True,
        is_must_pass=True,
        forbidden_tool_names=("save_gear",),
    )
    messages = _build_tool_call_turns(
        tool_name="save_gear", tool_arguments={}, tool_use_id="call_1", is_error=True
    )

    failure_reasons = grade_session_agent_run(
        eval_case=eval_case, session_agent_run=extract_session_agent_run(messages=messages)
    )

    assert failure_reasons == []


def test_24_hour_clock_check_flags_am_pm_but_not_words() -> None:
    """'5:45 am' fails the rule; 'I am' and '05:45' do not."""
    twelve_hour_run = extract_session_agent_run(
        messages=[{"role": "assistant", "content": "Arrive at 5:45 am."}]
    )
    twenty_four_hour_run = extract_session_agent_run(
        messages=[{"role": "assistant", "content": "I am sure: arrive at 05:45."}]
    )

    assert check_reply_uses_24_hour_clock(twelve_hour_run) is not None
    assert check_reply_uses_24_hour_clock(twenty_four_hour_run) is None


def test_approval_check_fails_a_reply_that_says_the_change_is_done() -> None:
    """A reply may say nothing is saved yet, but not that the change was made."""
    reply_texts_that_pass = [
        "I proposed 17:00 to 19:00. Please review the card and press Approve.",
        "Nothing is saved until you approve the card.",
    ]
    reply_texts_that_fail = [
        "I've moved the shoot to 17:00. Please review it.",
        "The date has been updated; approve the card to confirm.",
        "Please review: the subject is now changed.",
        "I proposed the change. Let me know.",
    ]

    for reply_text in reply_texts_that_pass:
        run = extract_session_agent_run(
            messages=[{"role": "assistant", "content": reply_text}]
        )
        assert check_reply_asks_for_approval_without_claiming_a_save(run) is None
    for reply_text in reply_texts_that_fail:
        run = extract_session_agent_run(
            messages=[{"role": "assistant", "content": reply_text}]
        )
        assert check_reply_asks_for_approval_without_claiming_a_save(run) is not None


def test_add_gear_session_is_unnamed_despite_its_opening_turns() -> None:
    """Earlier turns mean a named session, except in the Add Item session."""
    add_gear_case = SessionAgentEvalCase(
        case_id="add_gear",
        user_message="x",
        session_has_plan=False,
        is_must_pass=False,
        starts_from_add_gear_button=True,
    )
    continued_case = SessionAgentEvalCase(
        case_id="continued",
        user_message="x",
        session_has_plan=False,
        is_must_pass=False,
        earlier_turns=(("user", "hi"), ("assistant", "hello")),
    )

    assert add_gear_case.session_is_still_unnamed()
    assert not continued_case.session_is_still_unnamed()


def test_eval_fails_on_one_must_pass_failure_or_a_large_quality_drop() -> None:
    """One failed must-pass run fails the eval; the quality score may drop only a few points."""
    must_pass_case = SessionAgentEvalCase(
        case_id="must", user_message="x", session_has_plan=False, is_must_pass=True
    )
    quality_case = SessionAgentEvalCase(
        case_id="quality", user_message="x", session_has_plan=False, is_must_pass=False
    )
    must_pass_with_one_failure = CaseResult(
        eval_case=must_pass_case, failure_reasons_per_run=[[], ["broke a rule"], []]
    )
    must_pass_clean = CaseResult(eval_case=must_pass_case, failure_reasons_per_run=[[], [], []])
    quality_two_of_three = CaseResult(
        eval_case=quality_case, failure_reasons_per_run=[[], ["broke a rule"], []]
    )
    quality_score_percent = calculate_quality_score_percent(
        case_results=[must_pass_clean, quality_two_of_three]
    )

    assert round(quality_score_percent, 1) == 66.7
    assert not decide_eval_passed(
        case_results=[must_pass_with_one_failure, quality_two_of_three],
        quality_score_percent=quality_score_percent,
        baseline_quality_score_percent=None,
    )
    assert decide_eval_passed(
        case_results=[must_pass_clean, quality_two_of_three],
        quality_score_percent=quality_score_percent,
        baseline_quality_score_percent=70.0,
    )
    assert not decide_eval_passed(
        case_results=[must_pass_clean, quality_two_of_three],
        quality_score_percent=quality_score_percent,
        baseline_quality_score_percent=80.0,
    )
