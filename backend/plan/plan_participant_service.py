"""Own the people on a plan: list them, add several, change a role, and take one off.

`PlanParticipantService` is the one owner of `planner.plan_participant`, a
participant's place on one plan with the role the person has on that shoot. The
People tab lists the plan's people (`list_plan_participants`), adds several at
once from the person's contact list (`add_participants`), changes a role
(`change_role`), and removes someone from the plan (`remove_participant`). The
PDF reads the same list.

Every method takes ids the caller has already checked: the route checked that
the person owns the plan. The plan id is matched together with the row id in
every stored function, so a row of another plan is reported as missing.
Removing someone from a plan never deletes the contact; `ParticipantService`
does that.
"""

from uuid import UUID

from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from backend.bin.db_service import DbService
from backend.schemas.participant_models import (
    AddedPlanParticipant,
    AddPlanParticipantEntry,
    PlanParticipant,
    RemovedPlanParticipant,
)


class PlanParticipantNotFound(Exception):
    """Raised when a plan participant id is not a row of the plan in the URL."""


class PlanParticipantRejected(Exception):
    """Raised when the contacts cannot be put on a plan.

    The route returns this as HTTP 409. It means a contact is archived, does
    not belong to the person, or is already on the plan. Nobody in the request
    was added.

    Attributes:
        detail: Why the contacts were refused, written for the screen.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the contacts were refused.
        """
        self.detail = detail
        super().__init__(detail)


class PlanParticipantService:
    """Read and change the people on a plan.

    The class is built once in `main.py` with the database connection, and
    the tests replace the connection with a fake.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the connection the methods call through.

        Args:
            db_service: Runs the `planner.*plan_participant*` stored functions.
        """
        self._db_service = db_service

    def list_plan_participants(self, *, plan_id: UUID) -> list[PlanParticipant]:
        """Return the plan's people with their names, notes, and ways to be reached.

        An archived contact that is already on the plan is returned too:
        archiving never removes a person from a plan.

        Args:
            plan_id: The plan whose people are listed.

        Returns:
            One row per person, in the order they were added. Empty when the
            plan has none.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_participants",
            parameters={"_plan_id": plan_id},
            row_model=PlanParticipant,
        )

    def add_participants(
        self,
        *,
        plan_id: UUID,
        owner_person_id: UUID,
        participants: list[AddPlanParticipantEntry],
    ) -> list[AddedPlanParticipant]:
        """Put several of the person's contacts on the plan, each in a role.

        One stored function call adds every contact, so the whole group is
        added or none of it is. The stored function adds only contacts that
        belong to `owner_person_id` and are not archived, and it returns no
        rows when any contact in the request fails that test. A contact that
        is already on the plan is refused by the unique key
        `uq_plan_participant_plan_participant`. The database decides, instead
        of a lookup before the write, so two quick adds of one contact cannot
        both get in.

        Args:
            plan_id: The plan the contacts are added to.
            owner_person_id: The person who owns both the plan and the contacts.
            participants: The contacts to add, each with the role the person has
                on this shoot, in the order they should be listed.

        Returns:
            The ids of the new places on the plan, in the order of
            `participants`.

        Raises:
            PlanParticipantRejected: A contact is archived, is not the person's,
                or is already on the plan. Nobody was added.
        """
        participants_json = [
            participant.model_dump(mode="json") for participant in participants
        ]
        try:
            added_plan_participants = self._db_service.call_sp_many(
                sp_name="planner.insert_plan_participant",
                parameters={
                    "_plan_id": plan_id,
                    "_owner_person_id": owner_person_id,
                    "_participants": Jsonb(obj=participants_json),
                },
                row_model=AddedPlanParticipant,
            )
        except UniqueViolation:
            raise PlanParticipantRejected(
                detail="One of these people is already on the plan, so nobody was added."
            ) from None
        if not added_plan_participants:
            raise PlanParticipantRejected(
                detail=(
                    "One of these contacts is archived or no longer exists, "
                    "so nobody was added."
                )
            )
        return added_plan_participants

    def change_role(
        self, *, plan_id: UUID, plan_participant_id: UUID, plan_role: str
    ) -> PlanParticipant:
        """Change what one person does on the plan.

        Args:
            plan_id: The plan the person is on.
            plan_participant_id: The person's place on the plan.
            plan_role: The new role.

        Returns:
            The person's place on the plan after the change.

        Raises:
            PlanParticipantNotFound: The plan has no row with this id.
        """
        changed_plan_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_participant_role",
            parameters={
                "_plan_id": plan_id,
                "_plan_participant_id": plan_participant_id,
                "_plan_role": plan_role,
            },
            row_model=PlanParticipant,
        )
        if changed_plan_participant is None:
            raise PlanParticipantNotFound
        return changed_plan_participant

    def remove_participant(self, *, plan_id: UUID, plan_participant_id: UUID) -> None:
        """Take one person off the plan. Their contact stays in the contact list.

        Args:
            plan_id: The plan the person is on.
            plan_participant_id: The person's place on the plan.

        Raises:
            PlanParticipantNotFound: The plan has no row with this id.
        """
        removed_plan_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_plan_participant",
            parameters={"_plan_id": plan_id, "_plan_participant_id": plan_participant_id},
            row_model=RemovedPlanParticipant,
        )
        if removed_plan_participant is None:
            raise PlanParticipantNotFound
