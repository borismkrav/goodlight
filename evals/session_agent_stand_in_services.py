"""Stand-in services under the eval's real `ToolRegistryService`, no database.

The eval runs the production tool handlers, so every tool result Claude reads
is the text production writes, built by the same code. Only the layer under
the handlers is replaced:

1. `EvalDbService` stands in for `DbService`. It returns the fixed rows of
   `evals/session_agent_plan_data.py` to the list stored functions, so the
   real `PlanGearService`, `ShotService`, `TimelineService`,
   `PlanReferenceService`, and `PlaceResolutionService` describe the plan
   with their own code.
2. `EvalPlanService` stands in for `PlanService`, which needs a geocoder and
   model calls. It returns the fixed plan, and builds a proposal by merging
   the change onto the fixed schedule.
3. Four subclasses replace one writing method each (`propose_gear_cards`,
   `suggest_plan_gear`, `suggest_shots`, `suggest_timeline_entries`). The
   real methods store rows; these report every item as stored, except a
   lens with no mount, which gets the mount question the real review asks.

A case can set two switches through `build_eval_tool_registry_service`: a
reason to refuse every schedule change, and whether the session already
holds location cards.

Without this, the eval returned hand-copied tool texts that drifted from the
real ones, so Claude was graded on answers to text production never sends.
"""

from collections import Counter
from datetime import time
from typing import cast
from uuid import UUID, uuid4

from pydantic import BaseModel

from backend.agent.agent_service import AgentService
from backend.agent.agent_tools.tool_registry_service import ToolRegistryService
from backend.bin.db_service import DbService
from backend.place.place_resolution_service import (
    PlaceGeocoder,
    PlaceResolutionService,
    TimezoneLookup,
)
from backend.plan.plan_gear_service import (
    PlanGearService,
    PlanGearSuggestionOutcome,
)
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import PlanService, ScheduleChangeRejected
from backend.plan.shoot_window import format_minute_range_for_claude
from backend.plan.shot_service import ShotService, ShotSuggestionOutcome
from backend.plan.timeline_service import (
    TimelineService,
    TimelineSuggestionOutcome,
)
from backend.schemas.gear_models import (
    GearCardDetails,
    GearMentions,
    GearProposal,
    GearType,
)
from backend.schemas.models import (
    Plan,
    Session,
    ShootScheduleChange,
    ShootScheduleProposal,
)
from backend.schemas.plan_gear_models import PlanGear, PlanGearSuggestion
from backend.schemas.plan_search_models import (
    FindPlansFilterInput,
    PlanGroupCount,
    PlanSearchResult,
    PlanSearchRow,
)
from backend.schemas.shot_models import Shot, ShotSuggestion
from backend.schemas.timeline_models import TimelineEntry, TimelineSuggestion
from backend.user.gear_review_service import GearIssue, GearReviewService
from backend.user.gear_service import GearCardsOffer, GearService
from evals.session_agent_plan_data import (
    EVAL_LOCALITY,
    EVAL_PERSON_ID,
    EVAL_PLAN,
    EVAL_ROWS_BY_STORED_FUNCTION,
    EVAL_ROWS_STORED_AT,
    EVAL_SHOOT_SCHEDULE,
)

# Stands in for a collaborator that the eval never reaches. Calling any
# method on it raises AttributeError, which shows the eval left its path.
_UNUSED_COLLABORATOR = object()


class EvalDbService:
    """Answer the eval's stored function calls with fixed rows; refuse the rest.

    `AgentService` stores every turn with `planner.insert_message`. The turns
    the next model call replays are on the `AgentSession`, so the write is
    accepted and dropped. `set_session_name` renames through
    `planner.update_session_name`, and the sun times read the city through
    `caches.get_locality`. Every list stored function returns its rows from
    `EVAL_ROWS_BY_STORED_FUNCTION`. Any other stored function means a
    handler reached code the eval does not stand in for, so it raises.
    """

    def call_sp_one(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[BaseModel],
    ) -> None:
        """Accept a turn write and return nothing.

        Args:
            sp_name: The stored function the service called.
            parameters: Its arguments. Unused.
            row_model: The row type the service expects. Unused.

        Raises:
            RuntimeError: The stored function is not `planner.insert_message`.
        """
        del parameters, row_model
        if sp_name != "planner.insert_message":
            raise RuntimeError(f"The eval does not support {sp_name}.")

    def call_sp_one_or_none(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[BaseModel],
    ) -> BaseModel:
        """Return the renamed session, or the plan's city.

        Args:
            sp_name: The stored function the service called.
            parameters: Its arguments. The rename reads the session id and
                the new name from them.
            row_model: The row type the service expects. Unused.

        Returns:
            The session with its new name, or the cached city.

        Raises:
            RuntimeError: The eval does not answer this stored function.
        """
        del row_model
        if sp_name == "caches.get_locality":
            return EVAL_LOCALITY
        if sp_name == "planner.update_session_name":
            return Session(
                session_id=cast(UUID, parameters["_session_id"]),
                person_id=EVAL_PERSON_ID,
                session_name=str(parameters["_session_name"]),
                created_at=EVAL_ROWS_STORED_AT,
            )
        raise RuntimeError(f"The eval does not support {sp_name}.")

    def call_sp_many(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[BaseModel],
    ) -> list[BaseModel]:
        """Return the fixed rows of a list stored function.

        Args:
            sp_name: The stored function the service called.
            parameters: Its arguments. Unused, because the eval has one
                person and one plan.
            row_model: The row type the service expects. Unused.

        Returns:
            A copy of the rows, so a caller that adds to the list does not
            change the next run's rows.

        Raises:
            RuntimeError: The eval has no rows for this stored function.
        """
        del parameters, row_model
        if sp_name not in EVAL_ROWS_BY_STORED_FUNCTION:
            raise RuntimeError(f"The eval does not support {sp_name}.")
        return list(EVAL_ROWS_BY_STORED_FUNCTION[sp_name])


class EvalPlanService:
    """Stand in for `PlanService` with the eval's one plan.

    `PlanService` needs a geocoder, a location search, and model calls, so
    the eval does not build it. This class has only the methods the tool
    handlers call, and the arguments they pass.

    Attributes:
        plan_search_rows: What `find_plans` returns, given by the case.
        schedule_change_refusal: The reason every schedule change is
            refused, or None to accept every change.
        session_has_cards: True when the session already holds location
            cards, so a new search gets the "Scout in a new session" button.
    """

    def __init__(
        self,
        *,
        plan_search_rows: tuple[PlanSearchRow, ...],
        schedule_change_refusal: str | None,
        session_has_cards: bool,
    ) -> None:
        """Keep what the case says the plan's reads and checks return.

        Args:
            plan_search_rows: What `find_plans` returns, given by the case.
            schedule_change_refusal: The reason every schedule change is
                refused, or None to accept every change.
            session_has_cards: True when the session already holds location
                cards.
        """
        self.plan_search_rows = plan_search_rows
        self.schedule_change_refusal = schedule_change_refusal
        self.session_has_cards = session_has_cards

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the eval plan, whatever the id.

        Args:
            plan_id: The session's plan. Unused, because there is one plan.

        Returns:
            The eval plan.
        """
        del plan_id
        return EVAL_PLAN

    def start_plan(
        self, *, user_request: str, person_id: UUID, session_id: UUID
    ) -> Plan:
        """Return a new plan that is still gathering its schedule.

        Args:
            user_request: The person's request, in their words.
            person_id: The person who starts the plan.
            session_id: The session that becomes the plan's first. Unused.

        Returns:
            The started plan.
        """
        del session_id
        return Plan(
            plan_id=uuid4(),
            person_id=person_id,
            created_at=EVAL_ROWS_STORED_AT,
            user_request=user_request,
            plan_status="shoot_schedule",
            shoot_schedule_id=uuid4(),
            shoot_schedule_status="started",
            shoot_schedule_location_id=uuid4(),
        )

    def propose_schedule_change(
        self,
        *,
        plan_id: UUID,
        session_id: UUID,
        shoot_schedule_change: ShootScheduleChange,
    ) -> ShootScheduleProposal:
        """Merge the change onto the eval schedule and return it as a proposal.

        The merge is the real `ShootSchedule.merge`, so the proposal card text
        Claude reads holds the same fields production would.

        shortcut: no place lookup and no sun window turned into clock times,
        so a city change is never refused and a sun window has no clock times
        in the result. Build the real `ShootScheduleService` here if a case
        grades the proposal text.

        Args:
            plan_id: The plan whose schedule would change. Unused.
            session_id: The session the card appears in.
            shoot_schedule_change: The fields Claude wants changed.

        Returns:
            The proposal, holding the complete merged schedule.

        Raises:
            ScheduleChangeRejected: The case gives a refusal, such as a place
                that was not found.
        """
        del plan_id
        if self.schedule_change_refusal is not None:
            raise ScheduleChangeRejected(detail=self.schedule_change_refusal)
        merged_shoot_schedule = EVAL_SHOOT_SCHEDULE.merge(
            extracted=shoot_schedule_change.schedule_fields()
        )
        return ShootScheduleProposal(
            shoot_schedule_id=uuid4(),
            proposed_in_session_id=session_id,
            shoot_schedule=merged_shoot_schedule,
            locality_id=EVAL_LOCALITY.locality_id,
            shoot_schedule_status="proposed",
            created_at=EVAL_ROWS_STORED_AT,
        )

    def find_plans(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> PlanSearchResult:
        """Return the case's search rows, whatever the filters.

        The real filtering runs in Postgres. A case grades the filters Claude
        sends, and gives the rows those filters would match.

        Args:
            person_id: The person whose plans are searched. Unused.
            find_plans_filter_input: The filters Claude sent. Unused.

        Returns:
            The case's rows, with their count.
        """
        del person_id, find_plans_filter_input
        return PlanSearchResult(
            total_matching_count=len(self.plan_search_rows),
            matches=list(self.plan_search_rows),
        )

    def list_plan_counts_by_group(
        self, *, person_id: UUID, find_plans_filter_input: FindPlansFilterInput
    ) -> list[PlanGroupCount]:
        """Count the case's search rows by the field Claude grouped by.

        Args:
            person_id: The person whose plans are counted. Unused.
            find_plans_filter_input: The filters, with `group_by` set.

        Returns:
            One count per value of the grouping field.
        """
        del person_id
        group_by = find_plans_filter_input.group_by
        group_values: list[str | None] = []
        for plan_search_row in self.plan_search_rows:
            group_values.append(
                _read_group_value(
                    plan_search_row=plan_search_row, group_by=str(group_by)
                )
            )
        plan_count_by_group_value = Counter(group_values)
        return [
            PlanGroupCount(group_value=group_value, plan_count=plan_count)
            for group_value, plan_count in plan_count_by_group_value.items()
        ]

    def session_cards_await_approval(
        self, *, plan: Plan, session_id: UUID
    ) -> bool:
        """Say no session has cards waiting, so a revision is a new search.

        Args:
            plan: The eval plan. Unused.
            session_id: The session. Unused.

        Returns:
            False.
        """
        del plan, session_id
        return False

    def session_has_location_cards(
        self, *, plan: Plan, session_id: UUID
    ) -> bool:
        """Say whether the session already holds location cards, as set.

        Args:
            plan: The eval plan. Unused.
            session_id: The session. Unused.

        Returns:
            True when a new search must go to a new session.
        """
        del plan, session_id
        return self.session_has_cards


class EvalGearService(GearService):
    """The real `GearService`, except that `propose_gear_cards` stores nothing.

    The person's gear is still read by the real methods, through
    `EvalDbService`.
    """

    def propose_gear_cards(
        self, *, person_id: UUID, session_id: UUID, gear_mentions: GearMentions
    ) -> GearCardsOffer:
        """Return a Save card per item, or a mount question for a lens.

        A lens sold in several mounts needs its mount before it gets a card,
        and the real review asks for it with a `lens_mount_unknown` issue.
        This stand-in asks the same whenever Claude sent no mount.

        shortcut: no catalog lookup, so no other missing fact is reported.
        Build the real `GearReviewService` on catalog rows if a case grades
        another question.

        Args:
            person_id: The person whose gear the cards are for. Unused.
            session_id: The session the cards appear in.
            gear_mentions: The items Claude passed.

        Returns:
            One card per complete item, and one issue per lens with no mount.
        """
        del person_id
        lenses_with_mount = [
            lens for lens in gear_mentions.lenses if lens.mount_name is not None
        ]
        mount_questions = [
            GearIssue(
                issue_kind="lens_mount_unknown",
                subject=_join_maker_and_model(
                    maker=lens.maker, model=lens.model
                ),
                detail=(
                    "this lens is sold for several mounts. Ask which mount the "
                    "person's copy has, then call save_gear again with "
                    "mount_name set."
                ),
            )
            for lens in gear_mentions.lenses
            if lens.mount_name is None
        ]
        gear_cards = [
            _build_save_card(
                session_id=session_id,
                gear_type="camera",
                gear_details=GearCardDetails(
                    display_name=_join_maker_and_model(
                        maker=camera.maker, model=camera.model
                    ),
                    maker=camera.maker,
                    model=camera.model,
                    mount_name=camera.mount_name,
                    crop_factor=camera.crop_factor,
                ),
                quantity=camera.quantity,
            )
            for camera in gear_mentions.cameras
        ]
        gear_cards.extend(
            _build_save_card(
                session_id=session_id,
                gear_type="lens",
                gear_details=GearCardDetails(
                    display_name=_join_maker_and_model(
                        maker=lens.maker, model=lens.model
                    ),
                    maker=lens.maker,
                    model=lens.model,
                    mount_name=lens.mount_name,
                    focal_length_min_mm=lens.focal_length_min_mm,
                    focal_length_max_mm=lens.focal_length_max_mm,
                    max_aperture=lens.max_aperture,
                ),
                quantity=lens.quantity,
            )
            for lens in lenses_with_mount
        )
        gear_cards.extend(
            _build_save_card(
                session_id=session_id,
                gear_type="mount_adapter",
                gear_details=GearCardDetails(
                    display_name=_join_maker_and_model(
                        maker=mount_adapter.maker, model=mount_adapter.model
                    ),
                    maker=mount_adapter.maker,
                    model=mount_adapter.model,
                    mount_name=mount_adapter.from_mount_name,
                    to_mount_name=mount_adapter.to_mount_name,
                ),
                quantity=mount_adapter.quantity,
            )
            for mount_adapter in gear_mentions.mount_adapters
        )
        return GearCardsOffer(gear_proposals=gear_cards, issues=mount_questions)


class EvalPlanGearService(PlanGearService):
    """The real `PlanGearService`, except that it stores no suggestion.

    `describe_plan_gear_context` is the real method, so `get_plan_gear`
    returns production's text.
    """

    def suggest_plan_gear(
        self,
        *,
        plan_id: UUID,
        person_id: UUID,
        suggestions: list[PlanGearSuggestion],
    ) -> PlanGearSuggestionOutcome:
        """Report every suggestion as stored, with status `suggested`.

        shortcut: no item is skipped and no lens fit is checked. Run the real
        method on rows `EvalDbService` stores if a case grades those notes.

        Args:
            plan_id: The plan the suggestions are for.
            person_id: The person whose inventory is checked. Unused.
            suggestions: The items Claude passed.

        Returns:
            One stored row per suggestion.
        """
        del person_id
        stored_gear = [
            PlanGear(
                plan_gear_id=uuid4(),
                plan_id=plan_id,
                item_id=None,
                gear_type=suggestion.gear_type,
                display_name=suggestion.display_name,
                gear_source=suggestion.gear_source,
                rental_cost=suggestion.rental_cost,
                rental_currency=suggestion.rental_currency,
                plan_gear_status="suggested",
                created_at=EVAL_ROWS_STORED_AT,
            )
            for suggestion in suggestions
        ]
        return PlanGearSuggestionOutcome(stored_gear=stored_gear)


class EvalShotService(ShotService):
    """The real `ShotService`, except that `suggest_shots` stores nothing.

    `describe_shot_context` is the real method, so `get_shot_context`
    returns production's text.
    """

    def suggest_shots(
        self, *, plan_id: UUID, suggestions: list[ShotSuggestion]
    ) -> ShotSuggestionOutcome:
        """Report every suggestion as a stored shot with status `suggested`.

        shortcut: no shot is skipped and no kit name or setup is matched. Run
        the real method on rows `EvalDbService` stores if a case grades those
        notes.

        Args:
            plan_id: The plan the shots are for.
            suggestions: The shots Claude passed.

        Returns:
            One stored shot per suggestion.
        """
        stored_shots = [
            Shot(
                shot_id=uuid4(),
                plan_id=plan_id,
                shot_setup_id=None,
                sequence=sequence,
                title=suggestion.title,
                description=suggestion.description,
                shot_type=suggestion.shot_type,
                pose=suggestion.pose,
                lighting=suggestion.lighting,
                plan_gear_ids=[],
                capture_status="planned",
                captured_at=None,
                shot_status="suggested",
                reference_image_updated_at=None,
                created_at=EVAL_ROWS_STORED_AT,
            )
            for sequence, suggestion in enumerate(suggestions, start=1)
        ]
        return ShotSuggestionOutcome(stored_shots=stored_shots)


class EvalTimelineService(TimelineService):
    """The real `TimelineService`, except that it stores no suggested block.

    The describe methods are the real ones, so `get_day_context` and
    `get_shot_context` return production's text.
    """

    def suggest_timeline_entries(
        self, *, plan_id: UUID, suggestions: list[TimelineSuggestion]
    ) -> TimelineSuggestionOutcome:
        """Report every suggestion as a stored block with status `suggested`.

        shortcut: no block is skipped and no overlap is reported. Run the real
        method on rows `EvalDbService` stores if a case grades those notes.

        Args:
            plan_id: The plan the blocks are for.
            suggestions: The blocks Claude passed.

        Returns:
            One stored block per suggestion, with its description.
        """
        stored_entries: list[TimelineEntry] = []
        stored_descriptions: list[str] = []
        for suggestion in suggestions:
            stored_entry = TimelineEntry(
                timeline_entry_id=uuid4(),
                plan_id=plan_id,
                start_minute_of_shoot_day=_minute_of_day(
                    clock_time=suggestion.starts_at_local
                ),
                end_minute_of_shoot_day=_minute_of_day(
                    clock_time=suggestion.ends_at_local
                ),
                title=suggestion.title,
                entry_kind=suggestion.entry_kind,
                shot_id=None,
                shot_setup_id=None,
                is_locked=False,
                timeline_status="suggested",
                created_at=EVAL_ROWS_STORED_AT,
            )
            stored_entries.append(stored_entry)
            stored_descriptions.append(
                _describe_suggested_block(
                    suggestion=suggestion, stored_entry=stored_entry
                )
            )
        return TimelineSuggestionOutcome(
            stored_entries=stored_entries,
            stored_descriptions=stored_descriptions,
        )


def build_eval_tool_registry_service(
    *,
    plan_search_rows: tuple[PlanSearchRow, ...],
    schedule_change_refusal: str | None,
    session_has_cards: bool,
) -> ToolRegistryService:
    """Build the real `ToolRegistryService` on the eval's stand-in services.

    The services are wired the way `backend/main.py` wires them, so a
    handler reaches the same code it reaches in production down to the
    database call.

    Args:
        plan_search_rows: What `find_plans` returns for this case.
        schedule_change_refusal: The reason every schedule change is
            refused, or None to accept every change.
        session_has_cards: True when the session already holds location
            cards.

    Returns:
        The registry whose handlers the eval runs.
    """
    eval_db_service = cast(DbService, EvalDbService())
    eval_plan_service = cast(
        PlanService,
        EvalPlanService(
            plan_search_rows=plan_search_rows,
            schedule_change_refusal=schedule_change_refusal,
            session_has_cards=session_has_cards,
        ),
    )
    gear_service = EvalGearService(
        db_service=eval_db_service,
        gear_review_service=cast(GearReviewService, _UNUSED_COLLABORATOR),
    )
    plan_gear_service = EvalPlanGearService(
        db_service=eval_db_service, gear_service=gear_service
    )
    shot_service = EvalShotService(
        db_service=eval_db_service, plan_gear_service=plan_gear_service
    )
    return ToolRegistryService(
        plan_service=eval_plan_service,
        gear_service=gear_service,
        plan_gear_service=plan_gear_service,
        shot_service=shot_service,
        plan_reference_service=PlanReferenceService(db_service=eval_db_service),
        timeline_service=EvalTimelineService(
            db_service=eval_db_service,
            shot_service=shot_service,
            plan_service=eval_plan_service,
        ),
        db_service=eval_db_service,
        agent_service=cast(AgentService, _UNUSED_COLLABORATOR),
        place_resolution_service=PlaceResolutionService(
            db_service=eval_db_service,
            place_geocoder=cast(PlaceGeocoder, _UNUSED_COLLABORATOR),
            timezone_lookup=cast(TimezoneLookup, _UNUSED_COLLABORATOR),
        ),
    )


def _read_group_value(
    *, plan_search_row: PlanSearchRow, group_by: str
) -> str | None:
    """Return the value a plan is grouped under, as the stored function does.

    A month is the shoot date as `YYYY-MM`. Every other grouping field is a
    column of the row.

    Args:
        plan_search_row: The plan.
        group_by: The field Claude grouped by.

    Returns:
        The plan's value, or None when it has none.
    """
    if group_by != "shoot_month":
        return getattr(plan_search_row, group_by)
    if plan_search_row.shoot_date is None:
        return None
    return f"{plan_search_row.shoot_date:%Y-%m}"


def _build_save_card(
    *,
    session_id: UUID,
    gear_type: GearType,
    gear_details: GearCardDetails,
    quantity: int | None,
) -> GearProposal:
    """Return a gear card with a Save button, as a stored row.

    Args:
        session_id: The session the card appears in.
        gear_type: `camera`, `lens`, or `mount_adapter`.
        gear_details: What the card shows.
        quantity: The count the person gave, or None for one.

    Returns:
        The card row.
    """
    return GearProposal(
        gear_proposal_id=uuid4(),
        session_id=session_id,
        gear_type=gear_type,
        gear_details=gear_details,
        card_state="save_offered",
        quantity=quantity or 1,
        created_at=EVAL_ROWS_STORED_AT,
    )


def _join_maker_and_model(*, maker: str | None, model: str | None) -> str:
    """Join the maker and model Claude sent into a card name, skipping gaps."""
    name_parts = [name_part for name_part in (maker, model) if name_part]
    return " ".join(name_parts) or "Unnamed item"


def _minute_of_day(*, clock_time: time) -> int:
    """Return the minutes from midnight to a clock time, as blocks store it."""
    return clock_time.hour * 60 + clock_time.minute


def _describe_suggested_block(
    *, suggestion: TimelineSuggestion, stored_entry: TimelineEntry
) -> str:
    """Describe a stored block by name and times, as `Arrive (15:30-15:45)`.

    Args:
        suggestion: The block Claude passed, for its name.
        stored_entry: The stored block, for its times.

    Returns:
        The block's description.
    """
    block_name = (
        suggestion.title
        or suggestion.shot_title
        or suggestion.shot_setup_name
        or suggestion.entry_kind
    )
    time_range = format_minute_range_for_claude(
        start_minute_of_shoot_day=stored_entry.start_minute_of_shoot_day,
        end_minute_of_shoot_day=stored_entry.end_minute_of_shoot_day,
    )
    return f"{block_name} ({time_range})"
