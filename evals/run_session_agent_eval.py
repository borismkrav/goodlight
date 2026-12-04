"""Send every session agent eval case to the real model and grade what it does.

Run it from the repository root with `make eval`, or with
`uv run python -m evals.run_session_agent_eval --runs 3`. It needs the same
Bedrock settings as the app (`AWS_REGION`, `AWS_BEARER_TOKEN_BEDROCK`,
`BEDROCK_MODEL_ID`, read from `.env`), and every run is a paid model call, so
it is not part of `pytest`. Run it after changing a system prompt, a tool
description or schema, or the model id.

Each run goes through the production code path: `run_tool_loop` from
`backend/agent/session_tool_loop.py`, the system prompt from
`build_session_system_prompt`, and the tool list from
`ToolRegistryService.start_session_turn`, whose handlers also run, so every
tool result is the text production writes. Only the database is replaced:
`evals/session_agent_stand_in_services.py` answers the reads with the fixed
plan of `evals/session_agent_plan_data.py`, stores nothing, and keeps the turns
on the in-memory session. So the eval measures what Claude decides, not what
the tools store.

Grading:

1. A must-pass case passes only when every run of it passes. One failure
   makes the whole eval fail, because each one is a safety rule.
2. A quality case scores the share of its runs that passed. The quality score
   is the mean of those shares, as a percentage.
3. The quality score is compared with `evals/session_agent_baseline.json`. The
   eval fails when the score is more than `ALLOWED_QUALITY_DROP_POINTS` below
   it. A fixed bar such as 95% would fail at random, because the same model
   passes a different number of cases from one run to the next.
4. `--save-baseline` writes the current scores as the new baseline. Save one
   after a change you accept, so the next comparison starts from it.
"""

import argparse
import dataclasses
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import cast
from uuid import uuid4

from backend.agent.agent_config_service import AgentSettingsService
from backend.agent.agent_service import AgentService, AgentSession, message_text
from backend.agent.agent_tools.tool_registry_service import SessionTool
from backend.agent.session_tool_loop import run_tool_loop
from backend.base_service import CURRENT_TIME_LINE
from backend.bin.db_service import DbService
from backend.bin.session_service import (
    ADD_GEAR_OPENING_QUESTION,
    ADD_GEAR_REQUEST_TEXT,
    build_session_system_prompt,
    build_trailing_system_message,
)
from backend.schemas.agent_archetype_models import AgentArchetype
from backend.user.agent_archetype_service import build_agent_voice_instruction
from evals.session_agent_cases import (
    EVAL_CURRENT_TIME_TEXT,
    SESSION_AGENT_EVAL_CASES,
    RecordedToolCall,
    SessionAgentEvalCase,
    SessionAgentRun,
)
from evals.session_agent_plan_data import (
    EVAL_PERSON_ID,
    EVAL_PLAN_ID,
    EVAL_PLAN_NAME,
)
from evals.session_agent_stand_in_services import (
    EvalDbService,
    build_eval_tool_registry_service,
)

BASELINE_PATH = Path(__file__).with_name("session_agent_baseline.json")
# How far the quality score may fall below the baseline before the eval
# fails. With about 15 quality cases and 3 runs each, one more failed run
# moves the score by about 2 points, so 5 points is two failed runs more than
# the baseline: more than random variation, less than a real regression.
ALLOWED_QUALITY_DROP_POINTS = 5.0
# How many runs are sent to Bedrock at the same time. More would hit the
# account's request rate limit.
PARALLEL_RUN_COUNT = 4

# A plain voice, so the eval measures the rules and not a personality.
EVAL_AGENT_ARCHETYPE = AgentArchetype(
    agent_archetype_id="eval_plain",
    agent_archetype_name="Plain Assistant",
    tagline="Plain",
    description="A plain voice for the eval.",
    sample_quote="Here is what I found.",
    avatar_path="",
    voice_prompt="Speak plainly and briefly.",
    sort_order=1,
)


def build_eval_session_tools(
    *, eval_case: SessionAgentEvalCase
) -> list[SessionTool]:
    """Return the production tool list of one run, bound to the eval plan.

    The registry is built for each run, so one run's work left on its
    `SessionTurnTools` never reaches another run. A session that already has
    a name gets a `set_session_name` that refuses, as in production.

    Args:
        eval_case: The case, for whether the session has a plan and has a
            name, and for the stand-ins' switches.

    Returns:
        The tools in production order, with their real handlers.
    """
    tool_registry_service = build_eval_tool_registry_service(
        plan_search_rows=eval_case.plan_search_rows,
        schedule_change_refusal=eval_case.schedule_change_refusal,
        session_has_cards=eval_case.session_has_location_cards,
    )
    session_turn_tools = tool_registry_service.start_session_turn(
        person_id=EVAL_PERSON_ID,
        session_id=uuid4(),
        plan_id=EVAL_PLAN_ID if eval_case.session_has_plan else None,
        session_is_still_unnamed=eval_case.session_is_still_unnamed(),
    )
    return session_turn_tools.session_tools


def _append_add_gear_opening_turns(
    *, agent_service: AgentService, agent_session: AgentSession
) -> None:
    """Store the two turns the Gear screen's Add Item session starts with.

    `SessionService.start_add_gear_session` stores the same two texts: a
    hidden request and the visible question, so the eval sends Claude the
    session production sends.

    Args:
        agent_service: Stores the turns on the session.
        agent_session: The run's session, still empty.
    """
    agent_service.append_message(
        session=agent_session,
        role="user",
        is_visible_to_user=False,
        content=ADD_GEAR_REQUEST_TEXT,
    )
    agent_service.append_message(
        session=agent_session,
        role="assistant",
        is_visible_to_user=True,
        content=ADD_GEAR_OPENING_QUESTION,
    )


def run_case_once(
    *, eval_case: SessionAgentEvalCase, agent_service: AgentService
) -> SessionAgentRun:
    """Send one case through the production tool loop and record what Claude did.

    Args:
        eval_case: The case to send.
        agent_service: Sends each model call; its turn store is in memory.

    Returns:
        The tool calls and the final reply of this run.
    """
    agent_session = AgentSession(session_id=uuid4())
    if eval_case.starts_from_add_gear_button:
        _append_add_gear_opening_turns(
            agent_service=agent_service, agent_session=agent_session
        )
    for earlier_role, earlier_text in eval_case.earlier_turns:
        agent_service.append_message(
            session=agent_session,
            role=earlier_role,
            is_visible_to_user=True,
            content=earlier_text,
        )
    agent_service.append_message(
        session=agent_session,
        role="user",
        is_visible_to_user=True,
        content=eval_case.user_message,
    )
    system_prompt = build_session_system_prompt(
        session_has_plan=eval_case.session_has_plan,
        agent_voice_instruction=build_agent_voice_instruction(
            agent_name="Eval",
            agent_archetype=EVAL_AGENT_ARCHETYPE,
        ),
    )
    trailing_system_message = build_trailing_system_message(
        current_time_line=CURRENT_TIME_LINE.format(
            current_time_text=EVAL_CURRENT_TIME_TEXT
        ),
        plan_name=EVAL_PLAN_NAME if eval_case.session_has_plan else None,
        session_is_still_unnamed=eval_case.session_is_still_unnamed(),
    )
    run_tool_loop(
        agent_service=agent_service,
        session=agent_session,
        system=system_prompt,
        session_tools=build_eval_session_tools(eval_case=eval_case),
        trailing_system_message=trailing_system_message,
    )
    return extract_session_agent_run(messages=agent_session.messages)


def extract_session_agent_run(*, messages: list[dict[str, object]]) -> SessionAgentRun:
    """Read the tool calls and the final reply out of a session's turns.

    A `tool_use` block in an assistant turn is one call of our tools. The
    `tool_result` block with the same id says whether the tool accepted it:
    `is_error` true means the arguments were invalid or the tool refused. The
    API's own tool search is stored as `server_tool_use`, so it is not counted.

    Args:
        messages: The session's turns after the run, oldest first.

    Returns:
        Every call in order, and the text of the last assistant turn.
    """
    rejected_tool_use_ids: set[str] = set()
    for message in messages:
        content = message["content"]
        if message["role"] != "user" or not isinstance(content, list):
            continue
        for content_block in content:
            if content_block.get("type") == "tool_result" and content_block.get(
                "is_error"
            ):
                rejected_tool_use_ids.add(content_block["tool_use_id"])
    tool_calls: list[RecordedToolCall] = []
    for message in messages:
        content = message["content"]
        if message["role"] != "assistant" or not isinstance(content, list):
            continue
        for content_block in content:
            if content_block.get("type") != "tool_use":
                continue
            tool_calls.append(
                RecordedToolCall(
                    tool_name=content_block["name"],
                    tool_arguments=content_block["input"],
                    was_rejected=content_block["id"] in rejected_tool_use_ids,
                )
            )
    assistant_messages = [
        message for message in messages if message["role"] == "assistant"
    ]
    final_reply_text = ""
    if assistant_messages:
        final_reply_text = message_text(content=assistant_messages[-1]["content"]) or ""
    return SessionAgentRun(tool_calls=tool_calls, final_reply_text=final_reply_text)


def grade_session_agent_run(
    *, eval_case: SessionAgentEvalCase, session_agent_run: SessionAgentRun
) -> list[str]:
    """List every rule of the case that the run broke.

    Args:
        eval_case: The case with the rules.
        session_agent_run: What Claude did.

    Returns:
        One reason per broken rule. An empty list means the run passed.
    """
    failure_reasons: list[str] = []
    accepted_tool_names = [
        tool_call.tool_name for tool_call in session_agent_run.accepted_tool_calls()
    ]
    missing_tool_name = find_first_expected_tool_missing_in_order(
        expected_tool_names=list(eval_case.expected_tool_names),
        called_tool_names=accepted_tool_names,
    )
    if missing_tool_name is not None:
        failure_reasons.append(
            f"expected {missing_tool_name} in order {list(eval_case.expected_tool_names)}, "
            f"called {accepted_tool_names}"
        )
    forbidden_tool_names_called = [
        tool_name
        for tool_name in accepted_tool_names
        if tool_name in eval_case.forbidden_tool_names
    ]
    if forbidden_tool_names_called:
        failure_reasons.append(f"called forbidden tools {forbidden_tool_names_called}")
    if eval_case.extra_check is not None:
        extra_check_failure = eval_case.extra_check(session_agent_run)
        if extra_check_failure is not None:
            failure_reasons.append(extra_check_failure)
    return failure_reasons


def find_first_expected_tool_missing_in_order(
    *, expected_tool_names: list[str], called_tool_names: list[str]
) -> str | None:
    """Return the first expected tool that was not called after the ones before it.

    The expected tools must appear in the calls in the same order, with any
    other calls allowed between them. For example, expecting
    `get_shoot_schedule` then `propose_schedule_change` passes for the calls
    `set_session_name, get_shoot_schedule, propose_schedule_change`, and fails
    for `propose_schedule_change, get_shoot_schedule`.

    Args:
        expected_tool_names: The tools that must be called, in order.
        called_tool_names: The tools Claude called, in order.

    Returns:
        The first expected tool not found in order, or None when all were found.
    """
    next_call_position = 0
    for expected_tool_name in expected_tool_names:
        remaining_called_tool_names = called_tool_names[next_call_position:]
        if expected_tool_name not in remaining_called_tool_names:
            return expected_tool_name
        next_call_position += remaining_called_tool_names.index(expected_tool_name) + 1
    return None


@dataclasses.dataclass
class CaseResult:
    """The outcome of every run of one case.

    Attributes:
        eval_case: The case that ran.
        failure_reasons_per_run: For each run, the rules it broke. An empty
            list is a passed run.
    """

    eval_case: SessionAgentEvalCase
    failure_reasons_per_run: list[list[str]]

    def pass_rate(self) -> float:
        """Return the share of runs that passed, from 0.0 to 1.0."""
        passed_run_count = sum(
            1 for failure_reasons in self.failure_reasons_per_run if not failure_reasons
        )
        return passed_run_count / len(self.failure_reasons_per_run)


def run_and_grade_case(
    *, eval_case: SessionAgentEvalCase, agent_service: AgentService, run_count: int
) -> CaseResult:
    """Run one case several times and grade each run.

    A run that raises, such as a Bedrock error, counts as a failed run with
    the error as its reason, so one bad call does not stop the eval. A line
    is printed when the case finishes, because the full report only appears
    once every case is done.

    Args:
        eval_case: The case to run.
        agent_service: Sends each model call.
        run_count: How many times to run the case.

    Returns:
        The rules broken in each run.
    """
    failure_reasons_per_run: list[list[str]] = []
    for _ in range(run_count):
        try:
            session_agent_run = run_case_once(
                eval_case=eval_case, agent_service=agent_service
            )
        except Exception as run_error:
            failure_reasons_per_run.append(
                [f"run raised {type(run_error).__name__}: {run_error}"]
            )
            continue
        failure_reasons_per_run.append(
            grade_session_agent_run(
                eval_case=eval_case, session_agent_run=session_agent_run
            )
        )
    case_result = CaseResult(
        eval_case=eval_case, failure_reasons_per_run=failure_reasons_per_run
    )
    # flush=True makes the line appear now, not when the process ends, so a
    # long eval shows that it is moving.
    print(
        f"finished {eval_case.case_id}: {case_result.pass_rate():.0%} of {run_count} runs passed",
        flush=True,
    )
    return case_result


def calculate_quality_score_percent(*, case_results: list[CaseResult]) -> float:
    """Return the mean pass rate of the quality cases, as a percentage.

    Args:
        case_results: The results of every case that ran.

    Returns:
        The score from 0 to 100, or 100 when no quality case ran.
    """
    quality_pass_rates = [
        case_result.pass_rate()
        for case_result in case_results
        if not case_result.eval_case.is_must_pass
    ]
    if not quality_pass_rates:
        return 100.0
    return 100 * sum(quality_pass_rates) / len(quality_pass_rates)


def print_report(*, case_results: list[CaseResult]) -> None:
    """Print one line per case, then the reasons of every failed run.

    Args:
        case_results: The results of every case that ran.
    """
    for case_result in case_results:
        kind_label = "MUST" if case_result.eval_case.is_must_pass else "    "
        print(
            f"{kind_label} {case_result.pass_rate():>4.0%}  {case_result.eval_case.case_id}"
        )
        for run_number, failure_reasons in enumerate(
            case_result.failure_reasons_per_run, start=1
        ):
            for failure_reason in failure_reasons:
                print(f"           run {run_number}: {failure_reason}")


def decide_eval_passed(
    *,
    case_results: list[CaseResult],
    quality_score_percent: float,
    baseline_quality_score_percent: float | None,
) -> bool:
    """Say whether the eval passed: every must-pass run passed and the quality score held.

    Args:
        case_results: The results of every case that ran.
        quality_score_percent: The score of this eval.
        baseline_quality_score_percent: The saved score, or None when there
            is none to compare with.

    Returns:
        True when the eval passed.
    """
    failed_must_pass_cases = [
        case_result
        for case_result in case_results
        if case_result.eval_case.is_must_pass and case_result.pass_rate() < 1.0
    ]
    if failed_must_pass_cases:
        return False
    if baseline_quality_score_percent is None:
        return True
    lowest_allowed_score = baseline_quality_score_percent - ALLOWED_QUALITY_DROP_POINTS
    return quality_score_percent >= lowest_allowed_score


def read_baseline_quality_score_percent() -> float | None:
    """Return the saved quality score, or None when no baseline was saved yet."""
    if not BASELINE_PATH.exists():
        return None
    baseline = json.loads(BASELINE_PATH.read_text())
    return float(baseline["quality_score_percent"])


def save_baseline(
    *, case_results: list[CaseResult], quality_score_percent: float, model_id: str
) -> None:
    """Write this eval's scores as the new baseline.

    The per-case pass rates are kept too, so a later diff of the file shows
    which case got better or worse.

    Args:
        case_results: The results of every case.
        quality_score_percent: The score of this eval.
        model_id: The Bedrock model id the eval ran against.
    """
    case_pass_rates = {
        case_result.eval_case.case_id: round(case_result.pass_rate(), 3)
        for case_result in case_results
    }
    baseline = {
        "saved_on": date.today().isoformat(),
        "model_id": model_id,
        "runs_per_case": len(case_results[0].failure_reasons_per_run),
        "quality_score_percent": round(quality_score_percent, 1),
        "case_pass_rates": case_pass_rates,
    }
    BASELINE_PATH.write_text(json.dumps(baseline, indent=2) + "\n")


def parse_arguments() -> argparse.Namespace:
    """Read the command line options."""
    argument_parser = argparse.ArgumentParser(description="Run the session agent eval.")
    argument_parser.add_argument(
        "--runs", type=int, default=3, help="Runs per case (default 3)."
    )
    argument_parser.add_argument(
        "--case",
        action="append",
        dest="case_ids",
        help="Run only this case id. Repeat to run several. The baseline is not compared or saved.",
    )
    argument_parser.add_argument(
        "--save-baseline",
        action="store_true",
        help="Write this eval's scores to evals/session_agent_baseline.json.",
    )
    return argument_parser.parse_args()


def main() -> int:
    """Run the eval, print the report, and return the process exit code.

    Returns:
        0 when the eval passed, 1 when it failed.
    """
    command_line_options = parse_arguments()
    selected_cases = SESSION_AGENT_EVAL_CASES
    runs_every_case = command_line_options.case_ids is None
    if not runs_every_case:
        selected_cases = [
            eval_case
            for eval_case in SESSION_AGENT_EVAL_CASES
            if eval_case.case_id in command_line_options.case_ids
        ]
    agent_service = AgentService(db_service=cast(DbService, EvalDbService()))
    print(
        f"Running {len(selected_cases)} cases, {command_line_options.runs} runs each. "
        "The report prints when every case is done.",
        flush=True,
    )
    with ThreadPoolExecutor(max_workers=PARALLEL_RUN_COUNT) as executor:
        case_results = list(
            executor.map(
                lambda eval_case: run_and_grade_case(
                    eval_case=eval_case,
                    agent_service=agent_service,
                    run_count=command_line_options.runs,
                ),
                selected_cases,
            )
        )
    print_report(case_results=case_results)
    quality_score_percent = calculate_quality_score_percent(case_results=case_results)
    baseline_quality_score_percent = None
    if runs_every_case:
        baseline_quality_score_percent = read_baseline_quality_score_percent()
    print(f"\nQuality score: {quality_score_percent:.1f}%", end="")
    if baseline_quality_score_percent is None:
        print(" (no baseline compared)")
    else:
        print(
            f" (baseline {baseline_quality_score_percent:.1f}%, allowed drop {ALLOWED_QUALITY_DROP_POINTS:.0f} points)"
        )
    eval_passed = decide_eval_passed(
        case_results=case_results,
        quality_score_percent=quality_score_percent,
        baseline_quality_score_percent=baseline_quality_score_percent,
    )
    print("PASSED" if eval_passed else "FAILED")
    if command_line_options.save_baseline and runs_every_case:
        save_baseline(
            case_results=case_results,
            quality_score_percent=quality_score_percent,
            model_id=AgentSettingsService.load_from_env().agent_model_id,
        )
        print(f"Baseline saved to {BASELINE_PATH}")
    elif command_line_options.save_baseline:
        print("Baseline not saved: it is only saved when every case ran.")
    return 0 if eval_passed else 1


if __name__ == "__main__":
    sys.exit(main())
