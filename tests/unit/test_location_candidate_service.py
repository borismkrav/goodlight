"""Checks the request `LocationCandidateService.suggest_places` sends to Claude.

The request text is the only place the search area reaches Claude, so these
tests pin that a borough and a neighborhood the schedule names are part of
it. Without them Claude suggests places anywhere in New York for a plan the
user set in DUMBO.
"""

from typing import Any, cast
from uuid import UUID

from backend.agent.agent_service import AgentSession, AgentService
from backend.plan.location_candidate_service import (
    LocationCandidateService,
    SuggestPlacesInput,
)
from backend.schemas.models import LocationCandidate, ShootSchedule


class RecordingAgentService:
    """Stand-in for `AgentService` that records the request text and answers with one place."""

    def __init__(self) -> None:
        """Start with no recorded messages."""
        self.appended_contents: list[str] = []

    def append_message(self, **message_fields: Any) -> None:
        """Record the text of the request turn.

        Args:
            **message_fields: The message arguments. `content` is recorded.
        """
        self.appended_contents.append(str(message_fields["content"]))

    def send_forced_tool(self, **tool_call_fields: Any) -> tuple[SuggestPlacesInput, str]:
        """Answer with one fixed place, as Claude's tool call would.

        Args:
            **tool_call_fields: The tool call arguments. Unused.

        Returns:
            The validated arguments and the tool use id.
        """
        del tool_call_fields
        answer = SuggestPlacesInput(
            places=[
                LocationCandidate(
                    name="Pebble Beach",
                    label="Waterfront",
                    match_bullets=["Bridge view", "Open sky", "Cobblestones"],
                )
            ]
        )
        return answer, "tool-1"

    def append_tool_result(self, **tool_result_fields: Any) -> None:
        """Accept the tool result. Nothing is recorded.

        Args:
            **tool_result_fields: The tool result arguments. Unused.
        """
        del tool_result_fields


def _suggest_with(*, shoot_schedule: ShootSchedule) -> str:
    """Run one suggestion for New York and return the request text Claude received.

    Args:
        shoot_schedule: The schedule whose area the request should name.

    Returns:
        The text of the request turn.
    """
    agent_service = RecordingAgentService()
    candidate_service = LocationCandidateService(
        agent_service=cast(AgentService, agent_service)
    )
    candidate_service.suggest_places(
        session=AgentSession(session_id=UUID(int=1)),
        locality="New York",
        country="United States",
        shoot_schedule=shoot_schedule,
        count=3,
        rejected_names=[],
    )
    return agent_service.appended_contents[0]


def test_the_request_names_the_neighborhood_and_borough_before_the_city() -> None:
    """A DUMBO, Brooklyn plan asks for places in "DUMBO, Brooklyn, New York, United States"."""
    request_text = _suggest_with(
        shoot_schedule=ShootSchedule(
            subject="architecture",
            neighborhood="DUMBO",
            sublocality="Brooklyn",
            locality="New York",
        )
    )

    assert "locations in DUMBO, Brooklyn, New York, United States." in request_text


def test_a_schedule_with_no_borough_searches_the_whole_city() -> None:
    """A plan that names only the city asks for places in the city."""
    request_text = _suggest_with(
        shoot_schedule=ShootSchedule(subject="architecture", locality="New York")
    )

    assert "locations in New York, United States." in request_text
