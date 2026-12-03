"""Write the sentence a person reads when their plan stops.

A plan that fails stores a reason in `failure_reason`, and the plan page and the
session show it as it is. The reason used to be the exception's type and message,
such as "ShootScheduleRejected: Your reply reached the output token limit...",
which is the program's internal error and the instruction the app sends to the
model, not something a photographer can act on. These functions write plain
sentences instead. The technical error is still in the API log with its
traceback, because the route that ran the step lets the exception reach the
server's error handler.

Every sentence ends by naming the way forward: a failed plan takes no new
message, so the plan page offers a button that starts a new plan from the same
request.
"""

from typing import Literal

SCHEDULE_STEP_FAILURE_REASON = (
    "The assistant could not read the shoot's date, time and place from the session, "
    "so this plan stopped. Start a new plan from this request to try again."
)
SCOUTING_STEP_FAILURE_REASON = (
    "The location search could not finish, so this plan stopped. "
    "Start a new plan from this request to try again."
)


def failure_reason_for_step(*, failed_step: Literal["schedule", "scouting"]) -> str:
    """Return the sentence stored when a step of the plan raises.

    The sentence depends only on which step stopped, not on the exception,
    because the person's next action is the same for every error in that step.

    Args:
        failed_step: `schedule` when reading the date, time and place failed, or
            `scouting` when the location search failed.

    Returns:
        A plain sentence that says what stopped and what to do next.
    """
    if failed_step == "schedule":
        return SCHEDULE_STEP_FAILURE_REASON
    return SCOUTING_STEP_FAILURE_REASON


def failure_reason_for_follow_up_limit(
    *, follow_up_limit: int, missing_schedule_groups: list[str]
) -> str:
    """Return the sentence stored when the assistant ran out of follow-up questions.

    Example: "The assistant asked 15 times and still did not have the shoot's
    subject and time, so this plan stopped. Start a new plan from this request
    to try again."

    Args:
        follow_up_limit: How many questions the assistant was allowed to ask.
        missing_schedule_groups: The schedule groups still missing, such as
            `["subject", "time"]`. `ShootSchedule.missing_schedule_groups`
            names them with plain words (subject, place, day, time), so they
            are shown as they are.

    Returns:
        A plain sentence that names what was still missing.
    """
    missing_text = _join_with_and(words=missing_schedule_groups)
    return (
        f"The assistant asked {follow_up_limit} times and still did not have the "
        f"shoot's {missing_text}, so this plan stopped. "
        "Start a new plan from this request to try again."
    )


def _join_with_and(*, words: list[str]) -> str:
    """Join words as a person writes a list: "a", "a and b", "a, b and c".

    Args:
        words: The words to join, in order.

    Returns:
        The joined text.
    """
    if len(words) <= 1:
        return "".join(words)
    leading_words = ", ".join(words[:-1])
    return f"{leading_words} and {words[-1]}"
