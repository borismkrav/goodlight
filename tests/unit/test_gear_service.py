"""Checks that `GearService` stores gear cards and that only a card's button changes a person's gear.

A fake database keeps the cards in memory and answers the catalog and
`planner.person_gear` stored functions, and a fake review returns fixed
cards, so no Postgres is needed. A wrong rule here would save gear the person
never confirmed, save a card twice, or lose a product the catalog lacked.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest

from backend.bin.db_service import DbService
from backend.schemas.gear_models import (
    GearCardDetails,
    GearMentions,
    GearProposal,
    Lens,
    OwnedGear,
    OwnedGearUsage,
    PersonGear,
)
from backend.user.gear_review_service import (
    GearCardCandidate,
    GearReview,
    GearReviewService,
)
from backend.user.gear_service import (
    GearCardActionRejected,
    GearItemChangeRejected,
    GearItemNotOwned,
    GearProposalNotFound,
    GearService,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c2")
OTHER_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c9")
CATALOG_LENS_ID = UUID("00000000-0000-0000-0000-0000000000e1")
NEW_LENS_ID = UUID("00000000-0000-0000-0000-0000000000e2")
NOW = datetime(year=2026, month=10, day=16, hour=12, tzinfo=UTC)
STORED_OWNED_QUANTITY = 3

LENS_DETAILS = GearCardDetails(
    display_name="Acme 50mm f/1.8",
    maker="Acme",
    model="50mm f/1.8",
    mount_name="Sony E",
    focal_length_min_mm=50,
    focal_length_max_mm=50,
    max_aperture=1.8,
)


class GearCardDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps gear cards and records gear writes.

    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no cards and no recorded writes."""
        self.gear_proposals: dict[UUID, GearProposal] = {}
        self.upserted_person_gear: list[tuple[UUID, int]] = []
        self.archive_changes: list[tuple[UUID, bool]] = []
        self.inserted_lens_models: list[str] = []
        self.archived_item_ids: set[UUID] = set()
        self.owned_item_ids: set[UUID] = set()
        self.default_changes: list[tuple[UUID, bool]] = []
        self.usage_by_item_id: dict[UUID, OwnedGearUsage] = {}

    def add_card(
        self, *, item_id: UUID | None, card_state: str, quantity: int = 1
    ) -> GearProposal:
        """Store one lens card in `SESSION_ID` and return it."""
        gear_proposal = GearProposal(
            gear_proposal_id=uuid4(),
            session_id=SESSION_ID,
            gear_type="lens",
            item_id=item_id,
            gear_details=LENS_DETAILS,
            card_state=card_state,
            quantity=quantity,
            created_at=NOW,
        )
        self.gear_proposals[gear_proposal.gear_proposal_id] = gear_proposal
        return gear_proposal

    def insert_gear_proposal(self, **card_fields: object) -> GearProposal:
        """Store a new card, as `planner.insert_gear_proposal` would."""
        gear_proposal = GearProposal.model_validate(
            {"gear_proposal_id": uuid4(), **card_fields}
        )
        self.gear_proposals[gear_proposal.gear_proposal_id] = gear_proposal
        return gear_proposal

    def get_gear_proposal(
        self, *, session_id: UUID, gear_proposal_id: UUID
    ) -> GearProposal | None:
        """Return the card only when it belongs to the session."""
        gear_proposal = self.gear_proposals.get(gear_proposal_id)
        if gear_proposal is None or gear_proposal.session_id != session_id:
            return None
        return gear_proposal

    def resolve_gear_proposal(
        self,
        *,
        gear_proposal_id: UUID,
        card_state: str,
        item_id: UUID,
        quantity: int,
        resolved_at: datetime,
    ) -> GearProposal | None:
        """Change the card only while it offers the matching button, as the stored function does."""
        offered_state_by_resolved_state = {
            "saved": "save_offered",
            "unarchived": "unarchive_offered",
        }
        gear_proposal = self.gear_proposals[gear_proposal_id]
        if gear_proposal.card_state != offered_state_by_resolved_state[card_state]:
            return None
        resolved_gear_proposal = gear_proposal.model_copy(
            update={
                "card_state": card_state,
                "item_id": item_id,
                "quantity": quantity,
                "resolved_at": resolved_at,
            }
        )
        self.gear_proposals[gear_proposal_id] = resolved_gear_proposal
        return resolved_gear_proposal

    def insert_lens(self, **lens_fields: object) -> Lens:
        """Record the new catalog lens and return it with a fixed id."""
        self.inserted_lens_models.append(str(lens_fields["model"]))
        return Lens(
            item_id=NEW_LENS_ID,
            maker=str(lens_fields["maker"]),
            model=str(lens_fields["model"]),
            mount_id=uuid4(),
            mount_name=str(lens_fields["mount_name"]),
            focal_length_min_mm=50,
            focal_length_max_mm=50,
            max_aperture=1.8,
            record_status="pending",
            record_source="user_submitted",
        )

    def get_person_gear(self, *, person_id: UUID, item_id: UUID) -> PersonGear | None:
        """Return the row of an item the test owns or archived, else no row."""
        if item_id in self.archived_item_ids:
            return self._person_gear(
                item_id=item_id, quantity=STORED_OWNED_QUANTITY, is_archived=True
            )
        if item_id in self.owned_item_ids:
            return self._person_gear(
                item_id=item_id, quantity=STORED_OWNED_QUANTITY, is_archived=False
            )
        return None

    def set_person_gear_default(
        self, *, person_id: UUID, item_id: UUID, is_default: bool
    ) -> PersonGear:
        """Record the default change."""
        self.default_changes.append((item_id, is_default))
        return self._person_gear(
            item_id=item_id, quantity=STORED_OWNED_QUANTITY, is_archived=False
        )

    def switch_gear_proposal_to_unarchive(
        self, *, gear_proposal_id: UUID, item_id: UUID, quantity: int
    ) -> GearProposal | None:
        """Turn a Save card into an Unarchive card, as the stored function does."""
        gear_proposal = self.gear_proposals[gear_proposal_id]
        if gear_proposal.card_state != "save_offered":
            return None
        unarchive_card = gear_proposal.model_copy(
            update={"card_state": "unarchive_offered", "item_id": item_id, "quantity": quantity}
        )
        self.gear_proposals[gear_proposal_id] = unarchive_card
        return unarchive_card

    def upsert_person_gear(self, *, person_id: UUID, item_id: UUID, quantity: int) -> PersonGear:
        """Record which item was saved with which count."""
        self.upserted_person_gear.append((item_id, quantity))
        return self._person_gear(item_id=item_id, quantity=quantity, is_archived=False)

    def set_person_gear_archived(
        self, *, person_id: UUID, item_id: UUID, is_archived: bool
    ) -> PersonGear | None:
        """Record the archive change and return the stored row, or no row for an item not owned."""
        if item_id not in self.owned_item_ids | self.archived_item_ids:
            return None
        self.archive_changes.append((item_id, is_archived))
        return self._person_gear(
            item_id=item_id, quantity=STORED_OWNED_QUANTITY, is_archived=is_archived
        )

    def count_owned_gear_usage(self, *, person_id: UUID, item_id: UUID) -> OwnedGearUsage:
        """Return the usage a test set for the item, or zeros, like the stored function."""
        return self.usage_by_item_id.get(
            item_id, OwnedGearUsage(plan_count=0, shot_count=0)
        )

    def list_person_cameras(self, *, person_id: UUID) -> list[object]:
        """Return no cameras."""
        return []

    def list_person_lenses(self, *, person_id: UUID) -> list[object]:
        """Return no lenses."""
        return []

    def list_person_mount_adapters(self, *, person_id: UUID) -> list[object]:
        """Return no adapters."""
        return []

    def _person_gear(self, *, item_id: UUID, quantity: int, is_archived: bool) -> PersonGear:
        """Build the `planner.person_gear` row a write returns."""
        return PersonGear(
            person_id=PERSON_ID,
            item_id=item_id,
            gear_type="lens",
            quantity=quantity,
            is_default=False,
            is_archived=is_archived,
            created_at=NOW,
        )


class FixedGearReview:
    """Stand-in for `GearReviewService` that returns the cards a test sets."""

    def __init__(self, *, card_candidates: list[GearCardCandidate]) -> None:
        """Hold the cards to return."""
        self._card_candidates = card_candidates

    def review(self, *, gear_mentions: GearMentions, owned_gear: OwnedGear) -> GearReview:
        """Return the configured cards and no issues."""
        return GearReview(card_candidates=self._card_candidates)


def _gear_service(
    *, gear_card_db: GearCardDb, card_candidates: list[GearCardCandidate] | None = None
) -> GearService:
    """Build the gear service over the fake database, a fixed review, and a fixed clock."""
    return GearService(
        db_service=cast(DbService, gear_card_db),
        gear_review_service=cast(
            GearReviewService, FixedGearReview(card_candidates=card_candidates or [])
        ),
        clock=lambda: NOW,
    )


def test_proposing_stores_one_card_per_item_and_changes_no_gear() -> None:
    """A session message only stores cards. Nothing reaches `planner.person_gear` yet."""
    gear_card_db = GearCardDb()
    card_candidate = GearCardCandidate(
        gear_type="lens",
        item_id=CATALOG_LENS_ID,
        gear_details=LENS_DETAILS,
        card_state="save_offered",
        quantity=1,
    )
    gear_service = _gear_service(gear_card_db=gear_card_db, card_candidates=[card_candidate])

    gear_cards_offer = gear_service.propose_gear_cards(
        person_id=PERSON_ID, session_id=SESSION_ID, gear_mentions=GearMentions()
    )

    assert [card.item_id for card in gear_cards_offer.gear_proposals] == [CATALOG_LENS_ID]
    assert gear_cards_offer.gear_proposals[0].created_at == NOW
    assert gear_card_db.upserted_person_gear == []


def test_save_adds_the_catalog_item_with_the_chosen_count() -> None:
    """The count the person set with "+" and "-" is the count stored."""
    gear_card_db = GearCardDb()
    gear_proposal = gear_card_db.add_card(item_id=CATALOG_LENS_ID, card_state="save_offered")

    saved_card = _gear_service(gear_card_db=gear_card_db).save_gear_proposal(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        gear_proposal_id=gear_proposal.gear_proposal_id,
        quantity=2,
    )

    assert gear_card_db.upserted_person_gear == [(CATALOG_LENS_ID, 2)]
    assert saved_card.card_state == "saved"
    assert saved_card.resolved_at == NOW


def test_save_adds_a_product_the_catalog_lacks_and_keeps_its_new_id() -> None:
    """A card with no catalog item adds the lens to the catalog first, then saves that item."""
    gear_card_db = GearCardDb()
    gear_proposal = gear_card_db.add_card(item_id=None, card_state="save_offered")

    saved_card = _gear_service(gear_card_db=gear_card_db).save_gear_proposal(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        gear_proposal_id=gear_proposal.gear_proposal_id,
        quantity=1,
    )

    assert gear_card_db.inserted_lens_models == ["50mm f/1.8"]
    assert gear_card_db.upserted_person_gear == [(NEW_LENS_ID, 1)]
    assert saved_card.item_id == NEW_LENS_ID


def test_save_on_an_archived_item_offers_unarchive_and_saves_nothing() -> None:
    """Save never restores an archived item silently: the card asks for Unarchive instead."""
    gear_card_db = GearCardDb()
    gear_card_db.archived_item_ids.add(CATALOG_LENS_ID)
    gear_proposal = gear_card_db.add_card(item_id=CATALOG_LENS_ID, card_state="save_offered")

    switched_card = _gear_service(gear_card_db=gear_card_db).save_gear_proposal(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        gear_proposal_id=gear_proposal.gear_proposal_id,
        quantity=1,
    )

    assert switched_card.card_state == "unarchive_offered"
    assert switched_card.quantity == STORED_OWNED_QUANTITY
    assert gear_card_db.upserted_person_gear == []


def test_a_card_that_was_already_saved_cannot_be_saved_again() -> None:
    """Pressing Save twice must not store the item twice."""
    gear_card_db = GearCardDb()
    gear_proposal = gear_card_db.add_card(item_id=CATALOG_LENS_ID, card_state="saved")

    with pytest.raises(GearCardActionRejected):
        _gear_service(gear_card_db=gear_card_db).save_gear_proposal(
            person_id=PERSON_ID,
            session_id=SESSION_ID,
            gear_proposal_id=gear_proposal.gear_proposal_id,
            quantity=1,
        )

    assert gear_card_db.upserted_person_gear == []


def test_unarchive_brings_the_item_back_with_its_stored_count() -> None:
    """The archived lens is unarchived, and the card shows the count it had before."""
    gear_card_db = GearCardDb()
    gear_card_db.archived_item_ids.add(CATALOG_LENS_ID)
    gear_proposal = gear_card_db.add_card(
        item_id=CATALOG_LENS_ID, card_state="unarchive_offered"
    )

    unarchived_card = _gear_service(gear_card_db=gear_card_db).unarchive_gear_proposal(
        person_id=PERSON_ID,
        session_id=SESSION_ID,
        gear_proposal_id=gear_proposal.gear_proposal_id,
    )

    assert gear_card_db.archive_changes == [(CATALOG_LENS_ID, False)]
    assert unarchived_card.card_state == "unarchived"
    assert unarchived_card.quantity == STORED_OWNED_QUANTITY


def test_the_usage_of_an_owned_item_counts_the_plans_and_shots_that_use_it() -> None:
    """The Gear screen shows these numbers in the confirm dialog before an item is archived."""
    gear_card_db = GearCardDb()
    gear_card_db.usage_by_item_id[CATALOG_LENS_ID] = OwnedGearUsage(plan_count=2, shot_count=5)

    owned_gear_usage = _gear_service(gear_card_db=gear_card_db).count_owned_gear_usage(
        person_id=PERSON_ID, item_id=CATALOG_LENS_ID
    )

    assert owned_gear_usage == OwnedGearUsage(plan_count=2, shot_count=5)


def test_a_card_of_another_session_is_not_found() -> None:
    """A button can only act on a card of the session in the URL."""
    gear_card_db = GearCardDb()
    gear_proposal = gear_card_db.add_card(item_id=CATALOG_LENS_ID, card_state="save_offered")

    with pytest.raises(GearProposalNotFound):
        _gear_service(gear_card_db=gear_card_db).save_gear_proposal(
            person_id=PERSON_ID,
            session_id=OTHER_SESSION_ID,
            gear_proposal_id=gear_proposal.gear_proposal_id,
            quantity=1,
        )


def test_make_default_on_an_owned_item_sets_the_flag_and_returns_the_inventory() -> None:
    """The screen redraws every card from the inventory the change returns."""
    gear_card_db = GearCardDb()
    gear_card_db.owned_item_ids.add(CATALOG_LENS_ID)

    inventory = _gear_service(gear_card_db=gear_card_db).set_gear_default(
        person_id=PERSON_ID, item_id=CATALOG_LENS_ID, is_default=True
    )

    assert gear_card_db.default_changes == [(CATALOG_LENS_ID, True)]
    assert inventory.lenses == []


def test_an_archived_item_cannot_become_the_default() -> None:
    """An archived item counts as not owned, so Make Default is refused and nothing changes."""
    gear_card_db = GearCardDb()
    gear_card_db.archived_item_ids.add(CATALOG_LENS_ID)

    with pytest.raises(GearItemChangeRejected):
        _gear_service(gear_card_db=gear_card_db).set_gear_default(
            person_id=PERSON_ID, item_id=CATALOG_LENS_ID, is_default=True
        )

    assert gear_card_db.default_changes == []


def test_an_item_the_person_does_not_own_cannot_be_changed() -> None:
    """Make Default and Archive both refuse an item that is not in the person's gear."""
    gear_service = _gear_service(gear_card_db=GearCardDb())

    with pytest.raises(GearItemNotOwned):
        gear_service.set_gear_default(person_id=PERSON_ID, item_id=CATALOG_LENS_ID, is_default=True)
    with pytest.raises(GearItemNotOwned):
        gear_service.set_gear_archived(person_id=PERSON_ID, item_id=CATALOG_LENS_ID, is_archived=True)
