"""Ask Claude for place names that fit a finished shoot schedule.

`LocationCandidateService` is a forced tool call, the same shape as
`ShootScheduleService.extract_schedule`. It returns place names, a short label,
and three bullets. The search area is the narrowest area the schedule names:
the neighborhood and borough when the user gave them, such as "DUMBO,
Brooklyn, New York", otherwise the city. It does not check whether a name
lands in that area. `PlanLocationService` does that with
`PlaceResolutionService`. A landmark the user named gets no call here,
because `PlanService` approves it as the location without a card.
"""

from pydantic import BaseModel, Field

from backend.agent.agent_service import (
    AgentSession,
    AgentService,
    ReplyEffort,
    ToolCallRejected,
)
from backend.schemas.models import LocationCandidate, ShootSchedule

SUGGEST_PLACES_TOOL_NAME = "submit_location_candidates"
# The cap holds the model's thinking as well as the places. 1200 left room only
# for the places, so a long thought cut the tool call off.
MAX_CANDIDATE_OUTPUT_TOKENS = 6000
# Picking places that fit the subject, the light, and the area is a judgment,
# so the model keeps its full thinking.
CANDIDATE_REPLY_EFFORT: ReplyEffort = "high"
MAX_CANDIDATE_ATTEMPTS = 3

SUGGEST_PLACES_SYSTEM_PROMPT = """Suggest photo shoot locations by calling submit_location_candidates.
Every place must be inside the area named in the request. When the request names a neighborhood or a borough, stay inside it, not only inside the city.
Match the subject and time of day from the shoot schedule.
Give each place a short label and exactly three short bullets that say why it fits.
Every place in one answer must be a different place. Do not repeat a name in that list.
Do not repeat a name listed in rejected_names.
Do not invent coordinates.
"""


class SuggestPlacesInput(BaseModel):
    """The arguments Claude must fill for a search inside a city or an area of it."""

    places: list[LocationCandidate] = Field(min_length=1)


class LocationCandidatesRejected(ToolCallRejected):
    """Raised when Claude does not return valid location candidates.

    `PlanLocationService` catches this and stores the slot as unresolved, so
    one bad answer leaves an open card instead of failing the plan.
    """


class LocationCandidateService:
    """Ask Claude for place names, labels, and match bullets.

    The Claude client lives on `AgentService`. This class builds the
    request turn and the tool definition, validates the arguments, and
    answers each tool call with a `tool_result` so the next request is
    accepted.

    Each call starts from a fresh message list. The request text already
    holds the shoot schedule, the search area and the names to avoid, so replaying the
    plan's whole session and every earlier search round would only add input
    tokens. The turns are still stored under the plan's session, so
    the plan's cost totals include them.
    """

    def __init__(self, *, agent_service: AgentService) -> None:
        """Store the service that sends candidate calls and writes their turns.

        Args:
            agent_service: Sends each model call and writes each turn.
        """
        self._agent_service = agent_service

    def suggest_places(
        self,
        *,
        session: AgentSession,
        locality: str,
        country: str,
        shoot_schedule: ShootSchedule,
        count: int,
        rejected_names: list[str],
        user_steering: str | None = None,
    ) -> list[LocationCandidate]:
        """Return place candidates in the schedule's area that fit the shoot schedule.

        The area is written from the narrowest level out, such as
        "DUMBO, Brooklyn, New York, United States", so Claude keeps to the
        neighborhood and borough the user named. A schedule that names no
        borough or neighborhood is searched in the whole locality.

        Args:
            session: The plan's message list. Only its session id
                is used.
            locality: The resolved locality (city or town) name.
            country: The resolved country name.
            shoot_schedule: The finished schedule for this plan. Its
                `neighborhood` and `sublocality` narrow the search area.
            count: How many places to ask for.
            rejected_names: Names already shown, refused by the user, or
                refused by the area check, so Claude does not repeat them.
            user_steering: The user's sentence for this search. None when the
                user gave no words for this search. The area on the plan stays
                the area that is searched.

        Returns:
            Up to `count` candidates Claude returned.

        Raises:
            LocationCandidatesRejected: The model did not return valid places.
        """
        steering_text = ""
        if user_steering:
            steering_text = (
                f" The user asked: {user_steering}. "
                "Keep the same area and the same shoot schedule."
            )
        area_levels = (
            shoot_schedule.neighborhood,
            shoot_schedule.sublocality,
            locality,
            country,
        )
        area_names = [area_level for area_level in area_levels if area_level is not None]
        request_text = (
            f"Suggest {count} locations in {', '.join(area_names)}. "
            f"Subject: {shoot_schedule.subject}. "
            f"Time of day: {shoot_schedule.time_of_day}. "
            f"Rejected names: {', '.join(rejected_names) if rejected_names else 'none'}."
            f"{steering_text}"
        )
        candidate_session = AgentSession(session_id=session.session_id)
        self._agent_service.append_message(
            session=candidate_session,
            role="user",
            is_visible_to_user=False,
            content=request_text,
        )
        submitted, tool_use_id = self._agent_service.send_forced_tool(
            session=candidate_session,
            system=SUGGEST_PLACES_SYSTEM_PROMPT,
            tool_name=SUGGEST_PLACES_TOOL_NAME,
            tool_description=(
                f"Submit {count} different places in the named area. "
                "Each place needs a name, a short label, and exactly three short bullets."
            ),
            input_model=SuggestPlacesInput,
            max_tokens=MAX_CANDIDATE_OUTPUT_TOKENS,
            effort=CANDIDATE_REPLY_EFFORT,
            max_attempts=MAX_CANDIDATE_ATTEMPTS,
            rejection_error=LocationCandidatesRejected,
        )
        self._agent_service.append_tool_result(
            session=candidate_session,
            tool_use_id=tool_use_id,
            text="Location candidates accepted.",
        )
        return submitted.places[:count]
