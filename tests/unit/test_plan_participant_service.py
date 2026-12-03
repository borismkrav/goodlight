"""Checks that `PlanParticipantService` adds only allowed contacts and keeps each plan's people apart.

A fake database keeps the contacts and the plan rows in memory and applies the
rules of the stored functions: only the owner's, not archived, contacts can be
added, and a contact is on a plan once. A wrong rule here would put an archived
or someone else's contact on a plan, or let one plan change another plan's roles.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from psycopg.errors import UniqueViolation

from backend.bin.db_service import DbService
from backend.plan.plan_participant_service import (
    PlanParticipantNotFound,
    PlanParticipantRejected,
    PlanParticipantService,
)
from backend.schemas.participant_models import (
    AddedPlanParticipant,
    AddPlanParticipantEntry,
    PlanParticipant,
    RemovedPlanParticipant,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
OWNER_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
OTHER_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b2")
ACTIVE_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d1")
ARCHIVED_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d2")
SECOND_ACTIVE_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d3")
SAVED_AT = datetime(year=2026, month=10, day=27, hour=12, tzinfo=UTC)


class PlanParticipantDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps the plan rows in memory.

    It knows three contacts of `OWNER_PERSON_ID`: two active and one archived.
    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no one on any plan."""
        self.insert_plan_participant_call_count = 0
        self.plan_participants: dict[UUID, PlanParticipant] = {}
        self.archived_by_participant_id = {
            ACTIVE_PARTICIPANT_ID: False,
            SECOND_ACTIVE_PARTICIPANT_ID: False,
            ARCHIVED_PARTICIPANT_ID: True,
        }

    def list_plan_participants(self, *, plan_id: UUID) -> list[PlanParticipant]:
        """Return the plan's rows, archived contacts included."""
        return [row for row in self.plan_participants.values() if row.plan_id == plan_id]

    def insert_plan_participant(
        self, *, plan_id: UUID, owner_person_id: UUID, participants: list[dict[str, str]]
    ) -> list[AddedPlanParticipant]:
        """Add every listed contact, or none: an unusable contact returns no rows.

        Like the stored function, it returns nothing when any contact is not
        the owner's or is archived, and raises `UniqueViolation` before adding
        anyone when a contact is already on the plan.
        """
        self.insert_plan_participant_call_count += 1
        participant_ids = [UUID(participant["participant_id"]) for participant in participants]
        for participant_id in participant_ids:
            is_archived = self.archived_by_participant_id.get(participant_id)
            if owner_person_id != OWNER_PERSON_ID or is_archived is None or is_archived:
                return []
        already_on_plan_ids = {
            row.participant_id for row in self.plan_participants.values() if row.plan_id == plan_id
        }
        if already_on_plan_ids.intersection(participant_ids):
            raise UniqueViolation("duplicate key value violates unique constraint")
        added_rows = [
            PlanParticipant(
                participant_id=UUID(participant["participant_id"]),
                owner_person_id=owner_person_id,
                first_name="Maya",
                created_at=SAVED_AT,
                updated_at=SAVED_AT,
                plan_participant_id=uuid4(),
                plan_id=plan_id,
                plan_role=participant["plan_role"],
                added_to_plan_at=SAVED_AT,
                plan_participant_updated_at=SAVED_AT,
            )
            for participant in participants
        ]
        for added_row in added_rows:
            self.plan_participants[added_row.plan_participant_id] = added_row
        return [
            AddedPlanParticipant(plan_participant_id=added_row.plan_participant_id)
            for added_row in added_rows
        ]

    def update_plan_participant_role(
        self, *, plan_id: UUID, plan_participant_id: UUID, plan_role: str
    ) -> PlanParticipant | None:
        """Change a role of a row of the plan, or return None."""
        stored_row = self.plan_participants.get(plan_participant_id)
        if stored_row is None or stored_row.plan_id != plan_id:
            return None
        changed_row = stored_row.model_copy(update={"plan_role": plan_role})
        self.plan_participants[plan_participant_id] = changed_row
        return changed_row

    def delete_plan_participant(
        self, *, plan_id: UUID, plan_participant_id: UUID
    ) -> RemovedPlanParticipant | None:
        """Remove a row of the plan and return its id, or return None."""
        stored_row = self.plan_participants.get(plan_participant_id)
        if stored_row is None or stored_row.plan_id != plan_id:
            return None
        del self.plan_participants[plan_participant_id]
        return RemovedPlanParticipant(plan_participant_id=plan_participant_id)


@pytest.fixture(name="plan_participant_db")
def plan_participant_db_fixture() -> PlanParticipantDb:
    """Return a fake database with no one on any plan."""
    return PlanParticipantDb()


@pytest.fixture(name="plan_participant_service")
def plan_participant_service_fixture(
    plan_participant_db: PlanParticipantDb,
) -> PlanParticipantService:
    """Return the service over the fake database."""
    return PlanParticipantService(db_service=cast(DbService, plan_participant_db))


def entry_of(*, participant_id: UUID, plan_role: str) -> AddPlanParticipantEntry:
    """Return the request entry that puts `participant_id` on a plan in `plan_role`."""
    return AddPlanParticipantEntry(participant_id=participant_id, plan_role=plan_role)


def add_participants_to_plan(
    *,
    plan_participant_service: PlanParticipantService,
    entries: list[AddPlanParticipantEntry],
    owner_person_id: UUID = OWNER_PERSON_ID,
    plan_id: UUID = PLAN_ID,
) -> list[AddedPlanParticipant]:
    """Add `entries` to `plan_id` as `owner_person_id`."""
    return plan_participant_service.add_participants(
        plan_id=plan_id, owner_person_id=owner_person_id, participants=entries
    )


def add_active_participant(
    *, plan_participant_service: PlanParticipantService, plan_role: str = "Model"
) -> AddedPlanParticipant:
    """Put the active contact on `PLAN_ID` in `plan_role` and return its new place."""
    return add_participants_to_plan(
        plan_participant_service=plan_participant_service,
        entries=[entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role=plan_role)],
    )[0]


def test_a_plan_with_no_people_lists_nothing(
    plan_participant_service: PlanParticipantService,
) -> None:
    """The People tab shows its empty state from an empty list, not an error."""
    assert plan_participant_service.list_plan_participants(plan_id=PLAN_ID) == []


def test_an_added_contact_is_listed_with_its_role(
    plan_participant_service: PlanParticipantService,
) -> None:
    """The tab shows the person next to the role they were added with."""
    added_row = add_active_participant(
        plan_participant_service=plan_participant_service, plan_role="HMUA"
    )

    listed_rows = plan_participant_service.list_plan_participants(plan_id=PLAN_ID)

    assert [row.plan_participant_id for row in listed_rows] == [added_row.plan_participant_id]
    assert listed_rows[0].plan_role == "HMUA"


def test_an_archived_contact_cannot_be_added(
    plan_participant_service: PlanParticipantService,
) -> None:
    """Archiving takes a contact out of the choices for a plan."""
    with pytest.raises(PlanParticipantRejected, match="archived"):
        add_participants_to_plan(
            plan_participant_service=plan_participant_service,
            entries=[entry_of(participant_id=ARCHIVED_PARTICIPANT_ID, plan_role="Model")],
        )


def test_another_persons_contact_cannot_be_added(
    plan_participant_service: PlanParticipantService,
) -> None:
    """A contact id of someone else is refused, not added."""
    with pytest.raises(PlanParticipantRejected):
        add_participants_to_plan(
            plan_participant_service=plan_participant_service,
            entries=[entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role="Model")],
            owner_person_id=OTHER_PERSON_ID,
        )


def test_a_contact_cannot_be_on_a_plan_twice(
    plan_participant_service: PlanParticipantService,
) -> None:
    """The second add is refused with a sentence the tab shows."""
    add_active_participant(plan_participant_service=plan_participant_service)

    with pytest.raises(PlanParticipantRejected, match="already on the plan"):
        add_active_participant(plan_participant_service=plan_participant_service)


def test_several_contacts_are_added_with_one_stored_function_call(
    plan_participant_service: PlanParticipantService, plan_participant_db: PlanParticipantDb
) -> None:
    """A whole crew goes in with one database call, each person with their own role."""
    added_places = add_participants_to_plan(
        plan_participant_service=plan_participant_service,
        entries=[
            entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role="Model"),
            entry_of(participant_id=SECOND_ACTIVE_PARTICIPANT_ID, plan_role="HMUA"),
        ],
    )

    listed_rows = plan_participant_service.list_plan_participants(plan_id=PLAN_ID)
    assert [place.plan_participant_id for place in added_places] == [
        row.plan_participant_id for row in listed_rows
    ]
    assert [row.plan_role for row in listed_rows] == ["Model", "HMUA"]
    assert plan_participant_db.insert_plan_participant_call_count == 1


def test_one_unusable_contact_adds_nobody(
    plan_participant_service: PlanParticipantService,
) -> None:
    """A crew is added together or not at all, so the form can be corrected and sent again."""
    with pytest.raises(PlanParticipantRejected, match="nobody was added"):
        add_participants_to_plan(
            plan_participant_service=plan_participant_service,
            entries=[
                entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role="Model"),
                entry_of(participant_id=ARCHIVED_PARTICIPANT_ID, plan_role="HMUA"),
            ],
        )

    assert plan_participant_service.list_plan_participants(plan_id=PLAN_ID) == []


def test_a_contact_already_on_the_plan_adds_nobody(
    plan_participant_service: PlanParticipantService,
) -> None:
    """A repeat in the group refuses the whole group, including the new contact."""
    add_active_participant(plan_participant_service=plan_participant_service)

    with pytest.raises(PlanParticipantRejected, match="already on the plan"):
        add_participants_to_plan(
            plan_participant_service=plan_participant_service,
            entries=[
                entry_of(participant_id=SECOND_ACTIVE_PARTICIPANT_ID, plan_role="HMUA"),
                entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role="Assistant"),
            ],
        )

    assert len(plan_participant_service.list_plan_participants(plan_id=PLAN_ID)) == 1


def test_the_same_contact_can_be_on_two_plans(
    plan_participant_service: PlanParticipantService,
) -> None:
    """The role belongs to the plan, so one contact can be on many plans."""
    add_active_participant(plan_participant_service=plan_participant_service)

    add_participants_to_plan(
        plan_participant_service=plan_participant_service,
        entries=[entry_of(participant_id=ACTIVE_PARTICIPANT_ID, plan_role="Assistant")],
        plan_id=OTHER_PLAN_ID,
    )

    assert len(plan_participant_service.list_plan_participants(plan_id=PLAN_ID)) == 1
    assert len(plan_participant_service.list_plan_participants(plan_id=OTHER_PLAN_ID)) == 1


def test_changing_a_role_changes_only_that_row(
    plan_participant_service: PlanParticipantService,
) -> None:
    """The person stays on the plan with the new role."""
    added_row = add_active_participant(plan_participant_service=plan_participant_service)

    changed_row = plan_participant_service.change_role(
        plan_id=PLAN_ID, plan_participant_id=added_row.plan_participant_id, plan_role="Stylist"
    )

    assert changed_row.plan_role == "Stylist"
    assert changed_row.participant_id == ACTIVE_PARTICIPANT_ID


def test_a_role_of_another_plan_is_a_not_found(
    plan_participant_service: PlanParticipantService,
) -> None:
    """A row id from plan A cannot be changed through plan B's URL."""
    added_row = add_active_participant(plan_participant_service=plan_participant_service)

    with pytest.raises(PlanParticipantNotFound):
        plan_participant_service.change_role(
            plan_id=OTHER_PLAN_ID,
            plan_participant_id=added_row.plan_participant_id,
            plan_role="Stylist",
        )


def test_removing_takes_the_person_off_the_plan(
    plan_participant_service: PlanParticipantService,
) -> None:
    """A removed person is no longer listed, and removing again is a not-found."""
    added_row = add_active_participant(plan_participant_service=plan_participant_service)

    plan_participant_service.remove_participant(
        plan_id=PLAN_ID, plan_participant_id=added_row.plan_participant_id
    )

    assert plan_participant_service.list_plan_participants(plan_id=PLAN_ID) == []
    with pytest.raises(PlanParticipantNotFound):
        plan_participant_service.remove_participant(
            plan_id=PLAN_ID, plan_participant_id=added_row.plan_participant_id
        )
