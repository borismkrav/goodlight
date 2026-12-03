"""Own a person's gear: the inventory, the gear cards in sessions, and the catalog rows they add.

`GearService` is the one owner of `planner.person_gear` and
`planner.gear_proposal`, and the only code that adds rows to the gear
catalog (`gear.insert_camera`, `gear.insert_lens`, `gear.insert_mount_adapter`).
It serves three callers:

1. The Gear screen reads the inventory with `get_inventory`, which adds which
   lens fits which body (`find_camera_lens_fits`), and changes an item from
   its menu with `set_gear_default` and `set_gear_archived`, and asks how many
   plans and shots use an item before it is archived (`count_owned_gear_usage`).
2. The `save_gear` session tool calls `propose_gear_cards`. `GearReviewService`
   matches the items against the catalog and the person's gear, and this
   service stores one card per item in `planner.gear_proposal`. Nothing about
   the person's gear changes yet.
3. A card button calls `save_gear_proposal` or `unarchive_gear_proposal`. Only
   these two methods change `planner.person_gear` from a session, so a session
   message alone never adds or changes gear.

Every method takes ids the caller has already checked: the person comes from
the `X-Person-Id` header, and the session was loaded as one of that person's
sessions.
"""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from backend.base_service import BaseService
from backend.bin.db_service import DbService
from backend.bin.numeric_parameter import to_numeric_parameter
from backend.schemas.gear_models import (
    Camera,
    GearCardDetails,
    GearCardState,
    GearInventory,
    GearMentions,
    GearProposal,
    GearType,
    Lens,
    MountAdapter,
    OwnedCamera,
    OwnedGear,
    OwnedGearUsage,
    OwnedLens,
    OwnedMountAdapter,
    PersonGear,
    RecordSource,
)
from backend.user.gear_compatibility import find_camera_lens_fits
from backend.user.gear_review_service import GearIssue, GearReviewService

USER_SUBMITTED_SOURCE: RecordSource = "user_submitted"


class GearProposalNotFound(Exception):
    """Raised when a card id is not a card of the session in the URL."""


class GearItemNotOwned(Exception):
    """Raised when a Gear screen action names an item the person does not own."""


class GearItemChangeRejected(Exception):
    """Raised when an item the person owns cannot take the change asked for.

    Today this is Make Default on an archived item, which counts as not owned.

    Attributes:
        detail: Why the change was refused.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the change was refused.
        """
        self.detail = detail
        super().__init__(detail)


class GearCardActionRejected(Exception):
    """Raised when a card button cannot do what was pressed.

    The card was already pressed, or offers the other button. The reason is
    sent to the screen, which shows the card's current state.

    Attributes:
        detail: Why the button was refused.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the button was refused.
        """
        self.detail = detail
        super().__init__(detail)


class GearCardDetailsIncomplete(Exception):
    """Raised when a card for a product not in the catalog lacks a fact its catalog row needs.

    `GearReviewService` only offers such a card once every fact is known, so
    this means that rule was skipped.
    """


class GearCardsOffer(BaseModel):
    """What `propose_gear_cards` stored, and what it could not store yet.

    Attributes:
        gear_proposals: The cards stored for this message, in review order.
        issues: The facts still missing. Claude asks the person for them.
    """

    gear_proposals: list[GearProposal] = Field(default_factory=list)
    issues: list[GearIssue] = Field(default_factory=list)


def describe_gear_proposal(*, gear_proposal: GearProposal) -> str:
    """Describe one gear card in words: its name, its mount, and what it offers.

    `ToolRegistryService` sends this to Claude in the `save_gear` result and
    stores it as the text of the session turn that places the cards, so Claude
    knows what the person sees when the session is replayed. An example is
    "Sony ILCE-7M4 (Sony E): Save button, starting at quantity 1".

    Args:
        gear_proposal: The stored card.
    """
    gear_details = gear_proposal.gear_details
    card_name = gear_details.display_name
    should_add_mount_to_name = (
        gear_proposal.gear_type != "mount_adapter" and gear_details.mount_name is not None
    )
    if should_add_mount_to_name:
        card_name = f"{card_name} ({gear_details.mount_name})"
    offer_texts_by_card_state: dict[GearCardState, str] = {
        "save_offered": f"Save button, starting at quantity {gear_proposal.quantity}",
        "saved": f"saved with quantity {gear_proposal.quantity}",
        "unarchive_offered": "archived by the person earlier, Unarchive button",
        "unarchived": "unarchived",
        "already_owned": "already in the person's gear, no button",
    }
    return f"{card_name}: {offer_texts_by_card_state[gear_proposal.card_state]}"


class GearService(BaseService):
    """Read a person's gear, store gear cards, and apply a card's button.

    The database, the review, and the clock are passed in so a test can
    replace them.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        gear_review_service: GearReviewService,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Keep the collaborators every gear operation uses.

        Args:
            db_service: Runs the `planner.*` and `gear.*` stored functions.
            gear_review_service: Matches mentioned gear and lists missing facts.
            clock: Returns the instant stored on a card. When omitted, the
                clock is UTC now.
        """
        self._db_service = db_service
        self._gear_review_service = gear_review_service
        super().__init__(clock=clock)

    def get_inventory(self, *, person_id: UUID) -> GearInventory:
        """Return everything one person owns, and which lens fits which body.

        The Gear screen marks each lens as native, adapted, or incompatible
        for the body the person selects. The fits are worked out here, from
        the gear just read, so the screen does not repeat the mount rule and
        the answer always matches the stored gear. Archived items are listed,
        because the screen shows them greyed out, and are left out of the
        fits, because they count as not owned.

        Args:
            person_id: The person whose gear is listed.
        """
        owned_gear = self._load_owned_gear(person_id=person_id)
        camera_lens_fits = find_camera_lens_fits(owned_gear=owned_gear)
        return GearInventory(
            cameras=owned_gear.cameras,
            lenses=owned_gear.lenses,
            mount_adapters=owned_gear.mount_adapters,
            camera_lens_fits=camera_lens_fits,
        )

    def set_gear_default(
        self, *, person_id: UUID, item_id: UUID, is_default: bool
    ) -> GearInventory:
        """Make an item the person's default of its gear type, or stop it being the default.

        Other parts of the app read the default, such as the camera a plan
        starts with. Making an item the default clears the old default of the
        same type, because a person has one default camera, one default lens,
        and one default adapter. Removing it leaves no default of that type.

        Args:
            person_id: The person whose item it is.
            item_id: The catalog item whose flag changes.
            is_default: True for Make Default, False for Remove Default.

        Returns:
            The inventory after the change, so the screen redraws every card.

        Raises:
            GearItemNotOwned: The person does not own the item.
            GearItemChangeRejected: The item is archived.
        """
        owned_copy = self._find_person_gear(person_id=person_id, item_id=item_id)
        if owned_copy is None:
            raise GearItemNotOwned
        if owned_copy.is_archived:
            raise GearItemChangeRejected(detail="an archived item cannot be the default")
        self._db_service.call_sp_one_or_none(
            sp_name="planner.set_person_gear_default",
            parameters={
                "_person_id": person_id,
                "_item_id": item_id,
                "_is_default": is_default,
            },
            row_model=PersonGear,
        )
        return self.get_inventory(person_id=person_id)

    def set_gear_archived(
        self, *, person_id: UUID, item_id: UUID, is_archived: bool
    ) -> GearInventory:
        """Archive an item the person owns, or bring an archived one back.

        An archived item stays stored and counts as not owned: it fits no
        body, and archiving it clears its default flag, with no other item
        becoming the default. Archiving also removes the item from the kit list
        of every plan of the person that lists it as owned, and from every shot
        that planned it, because a plan must not list gear the person no longer
        has. Unarchiving does not put it back on those plans.

        Args:
            person_id: The person whose item it is.
            item_id: The catalog item to archive or unarchive.
            is_archived: True for Archive, False for Unarchive.

        Returns:
            The inventory after the change, so the screen redraws every card.

        Raises:
            GearItemNotOwned: The person does not own the item.
        """
        changed_person_gear = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_person_gear_archived",
            parameters={
                "_person_id": person_id,
                "_item_id": item_id,
                "_is_archived": is_archived,
            },
            row_model=PersonGear,
        )
        if changed_person_gear is None:
            raise GearItemNotOwned
        return self.get_inventory(person_id=person_id)

    def count_owned_gear_usage(self, *, person_id: UUID, item_id: UUID) -> OwnedGearUsage:
        """Count the plans and shots that use an item of the person's gear, before they archive it.

        Archiving the item removes it from those plans and shots (see
        `set_gear_archived`), so the Gear screen tells the person the counts
        first. An item no plan uses counts zero.

        Args:
            person_id: The person whose plans are counted.
            item_id: The catalog item about to be archived.

        Returns:
            The number of plans that list the item as owned, and of shots
            (removed ones not counted) that list it.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.count_owned_gear_usage",
            parameters={"_person_id": person_id, "_item_id": item_id},
            row_model=OwnedGearUsage,
        )

    def propose_gear_cards(
        self, *, person_id: UUID, session_id: UUID, gear_mentions: GearMentions
    ) -> GearCardsOffer:
        """Review the gear of one message and store a card for every item that is complete.

        The items that still miss a fact get no card. Their issues come back
        so Claude can ask the person, and the next `save_gear` call adds
        their cards.

        Args:
            person_id: The person whose gear the cards are for.
            session_id: The session the cards appear in.
            gear_mentions: The items of the person's latest message.

        Returns:
            The stored cards and the facts still missing.
        """
        owned_gear = self._load_owned_gear(person_id=person_id)
        gear_review = self._gear_review_service.review(
            gear_mentions=gear_mentions, owned_gear=owned_gear
        )
        created_at = self._clock()
        gear_proposals: list[GearProposal] = []
        for card_candidate in gear_review.card_candidates:
            gear_proposal = self._insert_gear_proposal(
                session_id=session_id,
                gear_type=card_candidate.gear_type,
                item_id=card_candidate.item_id,
                gear_details=card_candidate.gear_details,
                card_state=card_candidate.card_state,
                quantity=card_candidate.quantity,
                created_at=created_at,
            )
            gear_proposals.append(gear_proposal)
        return GearCardsOffer(gear_proposals=gear_proposals, issues=gear_review.issues)

    def list_gear_proposals(self, *, session_id: UUID) -> list[GearProposal]:
        """Return every gear card of one session, oldest first, by calling `planner.list_gear_proposals`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_gear_proposals",
            parameters={"_session_id": session_id},
            row_model=GearProposal,
        )

    def save_gear_proposal(
        self,
        *,
        person_id: UUID,
        session_id: UUID,
        gear_proposal_id: UUID,
        quantity: int,
    ) -> GearProposal:
        """Add the item of a Save card to the person's gear with the count they chose.

        A card for a product the catalog does not have adds the product to
        the catalog first, as a `user_submitted` row. The card is then marked
        `saved`.

        Save never brings back an archived item, because the person should
        see that they are restoring an item they already have. When they own
        the item archived, which happens when a card was made before they
        archived it, or when a new product turns out to be one they archived,
        nothing is saved and the card switches to an Unarchive card.

        Args:
            person_id: The person who pressed Save.
            session_id: The session the card is in.
            gear_proposal_id: The card that was pressed.
            quantity: The count the person chose, at least 1.

        Returns:
            The card after the save, or the card now offering Unarchive.

        Raises:
            GearProposalNotFound: The session has no card with this id.
            GearCardActionRejected: The card does not offer Save now.
        """
        gear_proposal = self._get_gear_proposal(
            session_id=session_id, gear_proposal_id=gear_proposal_id
        )
        if gear_proposal.card_state != "save_offered":
            raise GearCardActionRejected(
                detail=f"this card cannot be saved, it is {gear_proposal.card_state}"
            )
        item_id = gear_proposal.item_id
        if item_id is None:
            item_id = self._insert_catalog_item_from_card(
                gear_type=gear_proposal.gear_type,
                gear_details=gear_proposal.gear_details,
            )
        owned_copy = self._find_person_gear(person_id=person_id, item_id=item_id)
        item_is_archived_in_their_gear = owned_copy is not None and owned_copy.is_archived
        if item_is_archived_in_their_gear:
            return self._switch_gear_proposal_to_unarchive(
                gear_proposal_id=gear_proposal_id,
                item_id=item_id,
                archived_quantity=owned_copy.quantity,
            )
        self._upsert_person_gear(person_id=person_id, item_id=item_id, quantity=quantity)
        return self._resolve_gear_proposal(
            gear_proposal_id=gear_proposal_id,
            card_state="saved",
            item_id=item_id,
            quantity=quantity,
        )

    def unarchive_gear_proposal(
        self, *, person_id: UUID, session_id: UUID, gear_proposal_id: UUID
    ) -> GearProposal:
        """Bring back the archived item of an Unarchive card, and mark the card `unarchived`.

        The item comes back with the count stored before it was archived, and
        it is not the default, because archiving cleared that.

        Args:
            person_id: The person who pressed Unarchive.
            session_id: The session the card is in.
            gear_proposal_id: The card that was pressed.

        Returns:
            The card after the unarchive.

        Raises:
            GearProposalNotFound: The session has no card with this id.
            GearCardActionRejected: The card does not offer Unarchive now, or
                the person no longer owns the item.
        """
        gear_proposal = self._get_gear_proposal(
            session_id=session_id, gear_proposal_id=gear_proposal_id
        )
        if gear_proposal.card_state != "unarchive_offered" or gear_proposal.item_id is None:
            raise GearCardActionRejected(
                detail=f"this card cannot be unarchived, it is {gear_proposal.card_state}"
            )
        unarchived_person_gear = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_person_gear_archived",
            parameters={
                "_person_id": person_id,
                "_item_id": gear_proposal.item_id,
                "_is_archived": False,
            },
            row_model=PersonGear,
        )
        if unarchived_person_gear is None:
            raise GearCardActionRejected(detail="this item is no longer in your gear")
        return self._resolve_gear_proposal(
            gear_proposal_id=gear_proposal_id,
            card_state="unarchived",
            item_id=gear_proposal.item_id,
            quantity=unarchived_person_gear.quantity,
        )

    def _find_person_gear(self, *, person_id: UUID, item_id: UUID) -> PersonGear | None:
        """Return the row that says the person owns the item, or None, by calling `planner.get_person_gear`."""
        return self._db_service.call_sp_one_or_none(
            sp_name="planner.get_person_gear",
            parameters={"_person_id": person_id, "_item_id": item_id},
            row_model=PersonGear,
        )

    def _get_gear_proposal(self, *, session_id: UUID, gear_proposal_id: UUID) -> GearProposal:
        """Return one card of one session by calling `planner.get_gear_proposal`.

        Raises:
            GearProposalNotFound: The session has no card with this id.
        """
        gear_proposal = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_gear_proposal",
            parameters={"_session_id": session_id, "_gear_proposal_id": gear_proposal_id},
            row_model=GearProposal,
        )
        if gear_proposal is None:
            raise GearProposalNotFound
        return gear_proposal

    def _insert_gear_proposal(
        self,
        *,
        session_id: UUID,
        gear_type: GearType,
        item_id: UUID | None,
        gear_details: GearCardDetails,
        card_state: GearCardState,
        quantity: int,
        created_at: datetime,
    ) -> GearProposal:
        """Store one card by calling `planner.insert_gear_proposal`, and return it."""
        return self._db_service.call_sp_one(
            sp_name="planner.insert_gear_proposal",
            parameters={
                "_session_id": session_id,
                "_gear_type": gear_type,
                "_item_id": item_id,
                "_gear_details": Jsonb(gear_details.model_dump(mode="json")),
                "_card_state": card_state,
                "_quantity": quantity,
                "_created_at": created_at,
            },
            row_model=GearProposal,
        )

    def _switch_gear_proposal_to_unarchive(
        self, *, gear_proposal_id: UUID, item_id: UUID, archived_quantity: int
    ) -> GearProposal:
        """Turn a Save card into an Unarchive card by calling `planner.switch_gear_proposal_to_unarchive`.

        Raises:
            GearCardActionRejected: The card no longer offers Save.
        """
        unarchive_card = self._db_service.call_sp_one_or_none(
            sp_name="planner.switch_gear_proposal_to_unarchive",
            parameters={
                "_gear_proposal_id": gear_proposal_id,
                "_item_id": item_id,
                "_quantity": archived_quantity,
            },
            row_model=GearProposal,
        )
        if unarchive_card is None:
            raise GearCardActionRejected(detail="this card was already used")
        return unarchive_card

    def _resolve_gear_proposal(
        self,
        *,
        gear_proposal_id: UUID,
        card_state: GearCardState,
        item_id: UUID,
        quantity: int,
    ) -> GearProposal:
        """Mark a card `saved` or `unarchived` by calling `planner.resolve_gear_proposal`.

        The stored function only changes a card that still offers the
        button, so a second press of the same button is refused here even
        when two requests arrive together.

        Raises:
            GearCardActionRejected: The card no longer offers the button.
        """
        resolved_gear_proposal = self._db_service.call_sp_one_or_none(
            sp_name="planner.resolve_gear_proposal",
            parameters={
                "_gear_proposal_id": gear_proposal_id,
                "_card_state": card_state,
                "_item_id": item_id,
                "_quantity": quantity,
                "_resolved_at": self._clock(),
            },
            row_model=GearProposal,
        )
        if resolved_gear_proposal is None:
            raise GearCardActionRejected(detail="this card was already used")
        return resolved_gear_proposal

    def _insert_catalog_item_from_card(
        self, *, gear_type: GearType, gear_details: GearCardDetails
    ) -> UUID:
        """Add the product of a card to the catalog as a `user_submitted` row, and return its item id.

        The insert functions are find-or-create, so a product another person
        already added is reused instead of stored twice.

        Raises:
            GearCardDetailsIncomplete: A fact the catalog row needs is null.
        """
        if gear_type == "camera":
            return self._insert_camera_from_card(gear_details=gear_details)
        if gear_type == "lens":
            return self._insert_lens_from_card(gear_details=gear_details)
        return self._insert_mount_adapter_from_card(gear_details=gear_details)

    def _insert_camera_from_card(self, *, gear_details: GearCardDetails) -> UUID:
        """Store a camera from a card by calling `gear.insert_camera`, and return its item id."""
        if (
            gear_details.maker is None
            or gear_details.model is None
            or gear_details.mount_name is None
            or gear_details.crop_factor is None
        ):
            raise GearCardDetailsIncomplete(gear_details.display_name)
        camera = self._db_service.call_sp_one(
            sp_name="gear.insert_camera",
            parameters={
                "_maker": gear_details.maker,
                "_model": gear_details.model,
                "_model_aliases": [],
                "_mount_name": gear_details.mount_name,
                "_crop_factor": to_numeric_parameter(number=gear_details.crop_factor),
                "_record_source": USER_SUBMITTED_SOURCE,
            },
            row_model=Camera,
        )
        return camera.item_id

    def _insert_lens_from_card(self, *, gear_details: GearCardDetails) -> UUID:
        """Store a lens in one mount from a card by calling `gear.insert_lens`, and return its item id."""
        if (
            gear_details.maker is None
            or gear_details.model is None
            or gear_details.mount_name is None
            or gear_details.focal_length_min_mm is None
            or gear_details.focal_length_max_mm is None
            or gear_details.max_aperture is None
        ):
            raise GearCardDetailsIncomplete(gear_details.display_name)
        lens = self._db_service.call_sp_one(
            sp_name="gear.insert_lens",
            parameters={
                "_maker": gear_details.maker,
                "_model": gear_details.model,
                "_model_aliases": [],
                "_mount_name": gear_details.mount_name,
                "_crop_factor": to_numeric_parameter(number=gear_details.crop_factor),
                "_focal_length_min_mm": to_numeric_parameter(number=gear_details.focal_length_min_mm),
                "_focal_length_max_mm": to_numeric_parameter(number=gear_details.focal_length_max_mm),
                "_max_aperture": to_numeric_parameter(number=gear_details.max_aperture),
                "_record_source": USER_SUBMITTED_SOURCE,
            },
            row_model=Lens,
        )
        return lens.item_id

    def _insert_mount_adapter_from_card(self, *, gear_details: GearCardDetails) -> UUID:
        """Store an adapter between two mounts from a card by calling `gear.insert_mount_adapter`, and return its item id."""
        if gear_details.mount_name is None or gear_details.to_mount_name is None:
            raise GearCardDetailsIncomplete(gear_details.display_name)
        mount_adapter = self._db_service.call_sp_one(
            sp_name="gear.insert_mount_adapter",
            parameters={
                "_maker": gear_details.maker,
                "_model": gear_details.model,
                "_from_mount_name": gear_details.mount_name,
                "_to_mount_name": gear_details.to_mount_name,
                "_focal_multiplier": to_numeric_parameter(number=gear_details.focal_multiplier or 1.0),
                "_keeps_autofocus": gear_details.keeps_autofocus,
                "_record_source": USER_SUBMITTED_SOURCE,
            },
            row_model=MountAdapter,
        )
        return mount_adapter.item_id

    def _upsert_person_gear(self, *, person_id: UUID, item_id: UUID, quantity: int) -> None:
        """Store how many copies of one item a person owns, by calling `planner.upsert_person_gear`.

        The stored count replaces the old one. The archive flag is left as it is.
        """
        self._db_service.call_sp_one(
            sp_name="planner.upsert_person_gear",
            parameters={
                "_person_id": person_id,
                "_item_id": item_id,
                "_quantity": quantity,
            },
            row_model=PersonGear,
        )

    def _load_owned_gear(self, *, person_id: UUID) -> OwnedGear:
        """Read every camera, lens, and adapter a person owns, archived items included."""
        return OwnedGear(
            cameras=self._list_person_cameras(person_id=person_id),
            lenses=self._list_person_lenses(person_id=person_id),
            mount_adapters=self._list_person_mount_adapters(person_id=person_id),
        )

    def _list_person_cameras(self, *, person_id: UUID) -> list[OwnedCamera]:
        """Return the camera bodies a person owns, by calling `planner.list_person_cameras`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_person_cameras",
            parameters={"_person_id": person_id},
            row_model=OwnedCamera,
        )

    def _list_person_lenses(self, *, person_id: UUID) -> list[OwnedLens]:
        """Return the lenses a person owns, by calling `planner.list_person_lenses`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_person_lenses",
            parameters={"_person_id": person_id},
            row_model=OwnedLens,
        )

    def _list_person_mount_adapters(self, *, person_id: UUID) -> list[OwnedMountAdapter]:
        """Return the mount adapters a person owns, by calling `planner.list_person_mount_adapters`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_person_mount_adapters",
            parameters={"_person_id": person_id},
            row_model=OwnedMountAdapter,
        )
