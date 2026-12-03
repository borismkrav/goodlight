"""Turn the gear Claude passed to `save_gear` into the cards a session shows.

`GearReviewService.review` is the Python-owned rule set for adding gear. It
matches each mentioned item against the catalog and the gear the person
already owns, and returns two lists: the cards to show, and the facts that
are still missing. A card is one item with a button. A catalog item the
person does not own gets a Save card, an item they archived gets an
Unarchive card, and an item they already have gets a card that says so.
When the name matches more than one catalog product, every match gets its
own Save card, because the person may own both. A catalog product is never
offered in place of a different one: a row whose model numbers, generation,
focal length or aperture contradict what the person stated is not a match
(`_catalog_row_contradicts_the_mention`), even when its name is similar. "EF
600mm f/4L IS III" once matched "EF 500mm f/4L IS II USM" by spelling alone. A product the catalog does
not have gets a Save card once the person has given the facts its catalog
row needs. Whether a lens fits one of the person's bodies is not checked: a
person may save any gear they own.

Before any of that, every mount the person named is replaced by the
catalog's name for it, so "Sony E-mount" and "MFT" become `Sony E` and
`Micro 4/3 System`. Two spellings match when they share a
`normalize_mount_name_key`, and names that do not, such as "MFT", come from
`gear.mount_alias`. A mount that matches no catalog mount is not guessed and
never added: the item gets no card, and Claude is told the closest catalog
mounts to ask the person about. That keeps every mount on a card one the
catalog already has, so a lens and a body that share a mount always compare
equal.

The rules live here and not in the prompt because a prompt rule is followed
differently from one call to the next, while this code gives the same
answer for the same input. The catalog search calls `gear.list_mounts`,
`gear.list_mount_aliases`, `gear.find_cameras_by_name`,
`gear.find_lenses_by_name`, and `gear.find_mount_adapters`. Only this service
uses them, so their wrapper methods live here.
"""

import difflib
import re
from collections.abc import Sequence
from typing import Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

from backend.bin.db_service import DbService
from backend.schemas.gear_models import (
    Camera,
    CameraMatch,
    CameraMention,
    GearCardDetails,
    GearMentions,
    GearType,
    Lens,
    LensMatch,
    LensMention,
    Mount,
    MountAdapter,
    MountAdapterMention,
    MountAlias,
    OwnedCamera,
    OwnedGear,
    OwnedLens,
    OwnedMountAdapter,
    normalize_mount_name_key,
)
from backend.schemas.text_comparison import (
    is_same_name,
    list_items_with_same_name,
    normalize_text_for_comparison,
)

SEARCH_MINIMUM_SIMILARITY = 0.3
ACCEPT_MINIMUM_SCORE = 0.55
AMBIGUITY_SCORE_MARGIN = 0.05
# Two apertures or focal lengths closer than this are the same number written
# two ways, such as 2.8 and 2.80.
STATED_NUMBER_TOLERANCE = 0.05
# The generation marks of a model name, as numbers: "EOS 5D Mark IV" and
# "5D Mk4" are both generation 4. "x" is left out because it is a letter in
# names such as Fujifilm "X-T5", and "i" because it is a word in names.
# A generation written after "Mark" or "Mk", such as "Mark IV", "Mk4" or "MkII".
MARKED_GENERATION_PATTERN = r"\b(?:mark|mk)\s*([ivx]+|\d+)\b"
ROMAN_GENERATION_NUMBERS = {
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
    "viii": 8,
    "ix": 9,
}
DEFAULT_CARD_QUANTITY = 1
MOUNT_SUGGESTION_COUNT = 5
MOUNT_SUGGESTION_MINIMUM_SIMILARITY = 0.5

ScoredCatalogRowT = TypeVar("ScoredCatalogRowT", CameraMatch, LensMatch)
OwnedItem = OwnedCamera | OwnedLens | OwnedMountAdapter

GearIssueKind = Literal[
    "no_gear_mentioned",
    "missing_details",
    "lens_mount_unknown",
    "unknown_mount",
]
OfferedCardState = Literal["save_offered", "unarchive_offered", "already_owned"]


class GearIssue(BaseModel):
    """One thing Claude still has to ask the person before a card can be shown.

    Attributes:
        issue_kind: Which rule found the problem.
        subject: The item the problem is about, or an empty string.
        detail: The facts Claude should ask about, in plain words.
    """

    issue_kind: GearIssueKind
    subject: str = ""
    detail: str

    def describe(self) -> str:
        """Return the one-line text sent to Claude in the tool result."""
        if self.subject:
            return f"{self.subject}: {self.detail}"
        return self.detail


class GearCardCandidate(BaseModel):
    """One card `GearService` should store and show.

    Attributes:
        gear_type: `camera`, `lens`, or `mount_adapter`.
        item_id: The catalog item, or null for a product the catalog does not have.
        gear_details: What the card shows.
        card_state: `save_offered`, `unarchive_offered`, or `already_owned`.
        quantity: The count the card starts at: the count the person said, or
            1 when they did not say, or the count already stored for an item
            they own.
    """

    gear_type: GearType
    item_id: UUID | None = None
    gear_details: GearCardDetails
    card_state: OfferedCardState
    quantity: int


class GearReview(BaseModel):
    """The result of `GearReviewService.review`.

    Attributes:
        card_candidates: The cards to show, cameras first, then lenses, then
            adapters.
        issues: The facts still missing. An item with an issue has no card
            yet; Claude asks and calls `save_gear` again for it.
    """

    card_candidates: list[GearCardCandidate] = Field(default_factory=list)
    issues: list[GearIssue] = Field(default_factory=list)


class MountNameMatch(BaseModel):
    """The catalog mount one mentioned mount name was matched to, or why it was not.

    Attributes:
        catalog_mount_name: The catalog's name for the mount, or null when
            the person named no mount or the name matched nothing.
        issue: Why the name could not be matched, or null.
    """

    catalog_mount_name: str | None = None
    issue: GearIssue | None = None


class GearReviewService:
    """Match mentioned gear against the catalog and the person's gear, and list the cards.

    The database is passed in so a test can replace the catalog search with
    fixed rows.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the database used for the catalog search."""
        self._db_service = db_service

    def review(self, *, gear_mentions: GearMentions, owned_gear: OwnedGear) -> GearReview:
        """Match every mention, then return the cards to show and the facts still missing.

        Every mentioned mount is first replaced by its catalog name. Cameras
        and adapters are matched next, because the lens match uses their
        mounts to choose between rows of a lens sold in several mounts. A
        catalog item that two mentions both match gets one card.

        Args:
            gear_mentions: The items of the person's latest message.
            owned_gear: Everything the person owns, archived items included.

        Returns:
            The cards and the issues. Both can be non-empty: the items that are
            complete get cards while Claude asks about the rest.
        """
        mention_count = (
            len(gear_mentions.cameras)
            + len(gear_mentions.lenses)
            + len(gear_mentions.mount_adapters)
        )
        if mention_count == 0:
            no_gear_issue = GearIssue(
                issue_kind="no_gear_mentioned",
                detail=(
                    "No camera, lens, or mount adapter was passed. "
                    "Ask which gear the person wants to add."
                ),
            )
            return GearReview(issues=[no_gear_issue])
        catalog_mount_names_by_key = self._load_catalog_mount_names_by_key()
        unknown_mount_issues, gear_mentions = self._replace_mount_names_with_catalog_names(
            gear_mentions=gear_mentions,
            catalog_mount_names_by_key=catalog_mount_names_by_key,
        )
        camera_reviews = [
            self._review_camera_mention(mention=mention, owned_gear=owned_gear)
            for mention in gear_mentions.cameras
        ]
        mount_adapter_reviews = [
            self._review_mount_adapter_mention(mention=mention, owned_gear=owned_gear)
            for mention in gear_mentions.mount_adapters
        ]
        known_body_mount_names = _list_known_body_mount_names(
            gear_mentions=gear_mentions,
            body_and_adapter_reviews=camera_reviews + mount_adapter_reviews,
            owned_gear=owned_gear,
        )
        lens_reviews = [
            self._review_lens_mention(
                mention=mention,
                owned_gear=owned_gear,
                known_body_mount_names=known_body_mount_names,
            )
            for mention in gear_mentions.lenses
        ]
        all_reviews = camera_reviews + lens_reviews + mount_adapter_reviews
        card_candidates: list[GearCardCandidate] = []
        issues = list(unknown_mount_issues)
        for mention_review in all_reviews:
            card_candidates.extend(mention_review.card_candidates)
            issues.extend(mention_review.issues)
        return GearReview(
            card_candidates=_keep_first_card_per_catalog_item(
                card_candidates=card_candidates
            ),
            issues=issues,
        )

    def _load_catalog_mount_names_by_key(self) -> dict[str, list[str]]:
        """Map each `normalize_mount_name_key` to the catalog mount names it stands for.

        Every catalog mount adds its own name under its key, and every alias
        adds the mount it means under the alias's key. A key normally has one
        name. A key with several names is a spelling that could mean more
        than one mount, and `_match_catalog_mount_name` asks about it.
        """
        catalog_mount_names_by_key: dict[str, list[str]] = {}
        spellings_with_catalog_mount_names: list[tuple[str, str]] = [
            (mount.mount_name, mount.mount_name) for mount in self._list_mounts()
        ]
        spellings_with_catalog_mount_names += [
            (mount_alias.alias_name, mount_alias.mount_name)
            for mount_alias in self._list_mount_aliases()
        ]
        for spelling, catalog_mount_name in spellings_with_catalog_mount_names:
            mount_name_key = normalize_mount_name_key(mount_name=spelling)
            catalog_mount_names = catalog_mount_names_by_key.setdefault(mount_name_key, [])
            if catalog_mount_name not in catalog_mount_names:
                catalog_mount_names.append(catalog_mount_name)
        return catalog_mount_names_by_key

    def _replace_mount_names_with_catalog_names(
        self,
        *,
        gear_mentions: GearMentions,
        catalog_mount_names_by_key: dict[str, list[str]],
    ) -> tuple[list[GearIssue], GearMentions]:
        """Return the mentions with every mount spelled the catalog's way, and an issue for each that matched nothing.

        A mention whose mount matched nothing is left out of the returned
        mentions, so it gets no card until Claude asks the person and calls
        `save_gear` again with a catalog mount.

        Args:
            gear_mentions: The items of the person's latest message.
            catalog_mount_names_by_key: From `_load_catalog_mount_names_by_key`.

        Returns:
            The issues for unmatched mounts, and the mentions that remain.
        """
        unknown_mount_issues: list[GearIssue] = []
        matched_cameras: list[CameraMention] = []
        for camera_mention in gear_mentions.cameras:
            mount_name_match = _match_catalog_mount_name(
                subject=camera_mention.display_name,
                mentioned_mount_name=camera_mention.mount_name,
                catalog_mount_names_by_key=catalog_mount_names_by_key,
            )
            if mount_name_match.issue is not None:
                unknown_mount_issues.append(mount_name_match.issue)
                continue
            matched_cameras.append(
                camera_mention.model_copy(
                    update={"mount_name": mount_name_match.catalog_mount_name}
                )
            )
        matched_lenses: list[LensMention] = []
        for lens_mention in gear_mentions.lenses:
            mount_name_match = _match_catalog_mount_name(
                subject=lens_mention.display_name,
                mentioned_mount_name=lens_mention.mount_name,
                catalog_mount_names_by_key=catalog_mount_names_by_key,
            )
            if mount_name_match.issue is not None:
                unknown_mount_issues.append(mount_name_match.issue)
                continue
            matched_lenses.append(
                lens_mention.model_copy(
                    update={"mount_name": mount_name_match.catalog_mount_name}
                )
            )
        matched_mount_adapters: list[MountAdapterMention] = []
        for mount_adapter_mention in gear_mentions.mount_adapters:
            lens_side_match = _match_catalog_mount_name(
                subject=mount_adapter_mention.display_name,
                mentioned_mount_name=mount_adapter_mention.from_mount_name,
                catalog_mount_names_by_key=catalog_mount_names_by_key,
            )
            body_side_match = _match_catalog_mount_name(
                subject=mount_adapter_mention.display_name,
                mentioned_mount_name=mount_adapter_mention.to_mount_name,
                catalog_mount_names_by_key=catalog_mount_names_by_key,
            )
            adapter_issues = [
                mount_name_match.issue
                for mount_name_match in (lens_side_match, body_side_match)
                if mount_name_match.issue is not None
            ]
            if adapter_issues:
                unknown_mount_issues.extend(adapter_issues)
                continue
            matched_mount_adapters.append(
                mount_adapter_mention.model_copy(
                    update={
                        "from_mount_name": lens_side_match.catalog_mount_name,
                        "to_mount_name": body_side_match.catalog_mount_name,
                    }
                )
            )
        matched_gear_mentions = GearMentions(
            cameras=matched_cameras,
            lenses=matched_lenses,
            mount_adapters=matched_mount_adapters,
        )
        return unknown_mount_issues, matched_gear_mentions

    def _review_camera_mention(
        self, *, mention: CameraMention, owned_gear: OwnedGear
    ) -> GearReview:
        """Return the cards for one camera mention, or the facts it still needs.

        Args:
            mention: The camera as Claude passed it.
            owned_gear: Everything the person owns.
        """
        quantity = mention.quantity or DEFAULT_CARD_QUANTITY
        matching_cameras = self._find_closest_cameras(mention=mention)
        if matching_cameras:
            card_candidates = [
                _build_card_for_catalog_item(
                    gear_type="camera",
                    item_id=camera.item_id,
                    gear_details=_build_camera_card_details(camera=camera),
                    owned_items=owned_gear.cameras,
                    quantity=quantity,
                )
                for camera in matching_cameras
            ]
            return GearReview(card_candidates=card_candidates)
        return _review_product_not_in_catalog(
            gear_type="camera",
            missing_fields=mention.missing_catalog_fields(),
            gear_details=GearCardDetails(
                display_name=mention.display_name,
                maker=mention.maker,
                model=mention.model,
                mount_name=mention.mount_name,
                crop_factor=mention.crop_factor,
            ),
            quantity=quantity,
        )

    def _review_lens_mention(
        self,
        *,
        mention: LensMention,
        owned_gear: OwnedGear,
        known_body_mount_names: list[str],
    ) -> GearReview:
        """Return the cards for one lens mention, or the facts it still needs.

        One lens model is stored once per mount. When every match is the same
        product in a different mount, a Save card per mount would leave the
        person to work out which card is theirs, so Claude asks which mount
        their copy has instead. Matches that are different products each get
        a card.

        Args:
            mention: The lens as Claude passed it.
            owned_gear: Everything the person owns.
            known_body_mount_names: Mounts of the person's bodies and
                adapters, which pick between mounts of one lens model.
        """
        quantity = mention.quantity or DEFAULT_CARD_QUANTITY
        matching_lenses = self._find_closest_lenses(
            mention=mention, known_body_mount_names=known_body_mount_names
        )
        if not matching_lenses:
            return _review_product_not_in_catalog(
                gear_type="lens",
                missing_fields=mention.missing_catalog_fields(),
                gear_details=GearCardDetails(
                    display_name=mention.display_name,
                    maker=mention.maker,
                    model=mention.model,
                    mount_name=mention.mount_name,
                    crop_factor=mention.crop_factor,
                    focal_length_min_mm=mention.focal_length_min_mm,
                    focal_length_max_mm=mention.focal_length_max_mm,
                    max_aperture=mention.max_aperture,
                ),
                quantity=quantity,
            )
        distinct_products = {
            (lens.maker.lower(), lens.model.lower()) for lens in matching_lenses
        }
        is_one_product_in_several_mounts = (
            len(matching_lenses) > 1 and len(distinct_products) == 1
        )
        if is_one_product_in_several_mounts:
            mount_names = ", ".join(lens.mount_name for lens in matching_lenses)
            mount_question = GearIssue(
                issue_kind="lens_mount_unknown",
                subject=matching_lenses[0].display_name,
                detail=(
                    f"this lens is sold for several mounts ({mount_names}). "
                    "Ask which mount the person's copy has, then call save_gear "
                    "again with mount_name set."
                ),
            )
            return GearReview(issues=[mount_question])
        card_candidates = [
            _build_card_for_catalog_item(
                gear_type="lens",
                item_id=lens.item_id,
                gear_details=_build_lens_card_details(lens=lens),
                owned_items=owned_gear.lenses,
                quantity=quantity,
            )
            for lens in matching_lenses
        ]
        return GearReview(card_candidates=card_candidates)

    def _review_mount_adapter_mention(
        self, *, mention: MountAdapterMention, owned_gear: OwnedGear
    ) -> GearReview:
        """Return the card for one adapter mention, or the facts it still needs.

        Args:
            mention: The adapter as Claude passed it.
            owned_gear: Everything the person owns.
        """
        quantity = mention.quantity or DEFAULT_CARD_QUANTITY
        matching_mount_adapter = self._find_matching_mount_adapter(mention=mention)
        if matching_mount_adapter is not None:
            card_candidate = _build_card_for_catalog_item(
                gear_type="mount_adapter",
                item_id=matching_mount_adapter.item_id,
                gear_details=_build_mount_adapter_card_details(
                    mount_adapter=matching_mount_adapter
                ),
                owned_items=owned_gear.mount_adapters,
                quantity=quantity,
            )
            return GearReview(card_candidates=[card_candidate])
        return _review_product_not_in_catalog(
            gear_type="mount_adapter",
            missing_fields=mention.missing_catalog_fields(),
            gear_details=GearCardDetails(
                display_name=mention.display_name,
                maker=mention.maker,
                model=mention.model,
                mount_name=mention.from_mount_name,
                to_mount_name=mention.to_mount_name,
                focal_multiplier=mention.focal_multiplier,
                keeps_autofocus=mention.keeps_autofocus,
            ),
            quantity=quantity,
        )

    def _find_closest_cameras(self, *, mention: CameraMention) -> list[CameraMatch]:
        """Return the catalog cameras the person may have meant, or an empty list when none.

        A mention with no maker and no model cannot be searched. A row whose
        model numbers or generation contradict the stated model is dropped
        (`_catalog_row_contradicts_the_mention`), so a similar body is never
        offered in place of the one named. When the
        person named a mount, rows in other mounts are dropped. A best score
        below `ACCEPT_MINIMUM_SCORE` means the body is not in the catalog.
        Rows within `AMBIGUITY_SCORE_MARGIN` of the best are all returned,
        because a score that close does not tell two products apart.
        """
        if not mention.search_text:
            return []
        found_cameras = self._find_cameras_by_name(search_text=mention.search_text)
        found_cameras = [
            camera
            for camera in found_cameras
            if not _catalog_row_contradicts_the_mention(
                catalog_row=camera, stated_model=mention.model
            )
        ]
        if mention.mount_name is not None:
            found_cameras = _keep_rows_in_mount(
                catalog_rows=found_cameras, mount_name=mention.mount_name
            )
        return _closest_rows(catalog_rows=found_cameras)

    def _find_closest_lenses(
        self, *, mention: LensMention, known_body_mount_names: list[str]
    ) -> list[LensMatch]:
        """Return the catalog lenses, each in one mount, the person may have meant.

        A row whose model numbers, generation, focal length or aperture
        contradict what the person stated is dropped first, so a similar lens
        is never offered in place of the one named. A mount the person named wins. Otherwise, when several rows tie,
        `_keep_lenses_on_known_mounts` keeps the rows whose mount matches one
        of the person's bodies or adapters.

        Args:
            mention: The lens as Claude passed it.
            known_body_mount_names: Mounts of the person's bodies and the
                lens side of their adapters.
        """
        if not mention.search_text:
            return []
        found_lenses = self._find_lenses_by_name(search_text=mention.search_text)
        found_lenses = [
            lens
            for lens in found_lenses
            if not _catalog_row_contradicts_the_mention(
                catalog_row=lens, stated_model=mention.model
            )
            and not _lens_contradicts_the_stated_optics(lens=lens, mention=mention)
        ]
        if mention.mount_name is not None:
            found_lenses = _keep_rows_in_mount(
                catalog_rows=found_lenses, mount_name=mention.mount_name
            )
        closest_lenses = _closest_rows(catalog_rows=found_lenses)
        if len(closest_lenses) <= 1:
            return closest_lenses
        return _keep_lenses_on_known_mounts(
            lenses=closest_lenses, known_body_mount_names=known_body_mount_names
        )

    def _find_matching_mount_adapter(
        self, *, mention: MountAdapterMention
    ) -> MountAdapter | None:
        """Return the catalog adapter the person meant, or None when there is no single match.

        Adapters are found by the two mounts they join, because people
        rarely name the product. A named maker or model picks between
        adapters for the same pair. With no name, the catalog row is reused
        only when it is the only adapter for that pair.
        """
        if mention.from_mount_name is None or mention.to_mount_name is None:
            return None
        found_mount_adapters = self._find_mount_adapters(
            from_mount_name=mention.from_mount_name,
            to_mount_name=mention.to_mount_name,
        )
        person_named_the_product = mention.maker is not None or mention.model is not None
        if not person_named_the_product:
            if len(found_mount_adapters) == 1:
                return found_mount_adapters[0]
            return None
        named_mount_adapters = [
            mount_adapter
            for mount_adapter in found_mount_adapters
            if _adapter_has_name(mount_adapter=mount_adapter, mention=mention)
        ]
        if len(named_mount_adapters) == 1:
            return named_mount_adapters[0]
        return None

    def _list_mounts(self) -> list[Mount]:
        """Return every catalog mount, by calling `gear.list_mounts`."""
        return self._db_service.call_sp_many(
            sp_name="gear.list_mounts",
            parameters={},
            row_model=Mount,
        )

    def _list_mount_aliases(self) -> list[MountAlias]:
        """Return every other name of a catalog mount, by calling `gear.list_mount_aliases`."""
        return self._db_service.call_sp_many(
            sp_name="gear.list_mount_aliases",
            parameters={},
            row_model=MountAlias,
        )

    def _find_cameras_by_name(self, *, search_text: str) -> list[CameraMatch]:
        """Return catalog cameras whose name resembles the text, by calling `gear.find_cameras_by_name`."""
        return self._db_service.call_sp_many(
            sp_name="gear.find_cameras_by_name",
            parameters={
                "_search_text": search_text,
                "_minimum_similarity": SEARCH_MINIMUM_SIMILARITY,
            },
            row_model=CameraMatch,
        )

    def _find_lenses_by_name(self, *, search_text: str) -> list[LensMatch]:
        """Return catalog lenses, one row per mount, by calling `gear.find_lenses_by_name`."""
        return self._db_service.call_sp_many(
            sp_name="gear.find_lenses_by_name",
            parameters={
                "_search_text": search_text,
                "_minimum_similarity": SEARCH_MINIMUM_SIMILARITY,
            },
            row_model=LensMatch,
        )

    def _find_mount_adapters(
        self, *, from_mount_name: str, to_mount_name: str
    ) -> list[MountAdapter]:
        """Return catalog adapters that join the two mounts, by calling `gear.find_mount_adapters`."""
        return self._db_service.call_sp_many(
            sp_name="gear.find_mount_adapters",
            parameters={
                "_from_mount_name": from_mount_name,
                "_to_mount_name": to_mount_name,
            },
            row_model=MountAdapter,
        )


def _match_catalog_mount_name(
    *,
    subject: str,
    mentioned_mount_name: str | None,
    catalog_mount_names_by_key: dict[str, list[str]],
) -> MountNameMatch:
    """Return the catalog name of one mentioned mount, or the issue to ask about.

    A name matches when its `normalize_mount_name_key` is the key of
    exactly one catalog mount. A key with no mount, or with several,
    becomes an `unknown_mount` issue. Its detail lists the catalog mounts
    whose keys are closest, by `difflib`'s similarity ratio, so Claude can
    offer the person real choices instead of guessing.

    Args:
        subject: The item the mount belongs to, named in the issue.
        mentioned_mount_name: The mount as Claude passed it, or None.
        catalog_mount_names_by_key: From `_load_catalog_mount_names_by_key`.
    """
    if mentioned_mount_name is None:
        return MountNameMatch()
    mount_name_key = normalize_mount_name_key(mount_name=mentioned_mount_name)
    catalog_mount_names = catalog_mount_names_by_key.get(mount_name_key, [])
    if len(catalog_mount_names) == 1:
        return MountNameMatch(catalog_mount_name=catalog_mount_names[0])
    if catalog_mount_names:
        candidate_mount_names = catalog_mount_names
    else:
        candidate_mount_names = _list_catalog_mounts_with_closest_keys(
            mount_name_key=mount_name_key,
            catalog_mount_names_by_key=catalog_mount_names_by_key,
        )
    detail = f'the mount "{mentioned_mount_name}" is not a catalog mount.'
    if candidate_mount_names:
        detail += " The closest catalog mounts are: " + "; ".join(candidate_mount_names) + "."
    detail += (
        " Ask the person which mount it is, then call save_gear again with "
        "that catalog name."
    )
    return MountNameMatch(
        issue=GearIssue(issue_kind="unknown_mount", subject=subject, detail=detail)
    )


def _review_product_not_in_catalog(
    *,
    gear_type: GearType,
    missing_fields: list[str],
    gear_details: GearCardDetails,
    quantity: int,
) -> GearReview:
    """Return a Save card for a product the catalog lacks, or the facts its catalog row still needs.

    Save adds the product to the catalog, so every column the catalog row
    requires must be known first.

    Args:
        gear_type: `camera`, `lens`, or `mount_adapter`.
        missing_fields: The facts the catalog row needs that are still null.
        gear_details: What the person gave, which the card shows.
        quantity: The count the card starts at.
    """
    if missing_fields:
        missing_details_issue = GearIssue(
            issue_kind="missing_details",
            subject=gear_details.display_name,
            detail="not in the catalog, so it still needs: "
            + ", ".join(missing_fields),
        )
        return GearReview(issues=[missing_details_issue])
    new_product_card = GearCardCandidate(
        gear_type=gear_type,
        gear_details=gear_details,
        card_state="save_offered",
        quantity=quantity,
    )
    return GearReview(card_candidates=[new_product_card])


def _build_card_for_catalog_item(
    *,
    gear_type: GearType,
    item_id: UUID,
    gear_details: GearCardDetails,
    owned_items: Sequence[OwnedItem],
    quantity: int,
) -> GearCardCandidate:
    """Return the card for one catalog item, with the button its ownership calls for.

    An item the person does not own gets a Save button. An item they
    archived gets an Unarchive button, because archived gear is kept and
    only hidden. An item they own and use gets no button, because there is
    nothing to add. A card for an owned item starts at the stored count.

    Args:
        gear_type: `camera`, `lens`, or `mount_adapter`.
        item_id: The catalog item that matched.
        gear_details: What the card shows.
        owned_items: The person's items of the same gear type.
        quantity: The count to start a Save card at.
    """
    owned_copies = [
        owned_item for owned_item in owned_items if owned_item.item_id == item_id
    ]
    if not owned_copies:
        return GearCardCandidate(
            gear_type=gear_type,
            item_id=item_id,
            gear_details=gear_details,
            card_state="save_offered",
            quantity=quantity,
        )
    owned_copy = owned_copies[0]
    card_state: OfferedCardState = (
        "unarchive_offered" if owned_copy.is_archived else "already_owned"
    )
    return GearCardCandidate(
        gear_type=gear_type,
        item_id=item_id,
        gear_details=gear_details,
        card_state=card_state,
        quantity=owned_copy.quantity,
    )


def _list_known_body_mount_names(
    *,
    gear_mentions: GearMentions,
    body_and_adapter_reviews: list[GearReview],
    owned_gear: OwnedGear,
) -> list[str]:
    """List the mounts of every body and the lens side of every adapter.

    These are the person's owned bodies and adapters that are not
    archived, the catalog bodies and adapters matched in this message,
    and the mounts the person named for bodies and adapters in this
    message, which covers the ones the catalog does not have.

    Args:
        gear_mentions: The items of the person's latest message.
        body_and_adapter_reviews: The reviews of this message's cameras
            and adapters.
        owned_gear: Everything the person owns.
    """
    mount_names = [
        owned_camera.mount_name
        for owned_camera in owned_gear.cameras
        if not owned_camera.is_archived
    ]
    mount_names += [
        owned_mount_adapter.from_mount_name
        for owned_mount_adapter in owned_gear.mount_adapters
        if not owned_mount_adapter.is_archived
    ]
    for mention_review in body_and_adapter_reviews:
        for card_candidate in mention_review.card_candidates:
            if card_candidate.gear_details.mount_name is not None:
                mount_names.append(card_candidate.gear_details.mount_name)
    for camera_mention in gear_mentions.cameras:
        if camera_mention.mount_name is not None:
            mount_names.append(camera_mention.mount_name)
    for mount_adapter_mention in gear_mentions.mount_adapters:
        if mount_adapter_mention.from_mount_name is not None:
            mount_names.append(mount_adapter_mention.from_mount_name)
    return mount_names


def _keep_first_card_per_catalog_item(
    *, card_candidates: list[GearCardCandidate]
) -> list[GearCardCandidate]:
    """Keep the first card for each catalog item, and every card for a product not in the catalog.

    Two mentions in one message can match the same catalog item, for
    example "my A7 IV" and "the Sony body". Two cards for one item would
    offer to save it twice.

    Args:
        card_candidates: Every card in review order.
    """
    seen_item_ids: set[UUID] = set()
    kept_card_candidates: list[GearCardCandidate] = []
    for card_candidate in card_candidates:
        if card_candidate.item_id is not None:
            if card_candidate.item_id in seen_item_ids:
                continue
            seen_item_ids.add(card_candidate.item_id)
        kept_card_candidates.append(card_candidate)
    return kept_card_candidates


def _keep_lenses_on_known_mounts(
    *, lenses: list[LensMatch], known_body_mount_names: list[str]
) -> list[LensMatch]:
    """Keep the lens rows whose mount fits a body or adapter the person has.

    When none fit, every row is returned, so the person is shown or asked
    about every mount.
    """
    normalized_known_mounts = {
        normalize_text_for_comparison(text=mount_name) for mount_name in known_body_mount_names
    }
    lenses_on_known_mounts = [
        lens
        for lens in lenses
        if normalize_text_for_comparison(text=lens.mount_name) in normalized_known_mounts
    ]
    if not lenses_on_known_mounts:
        return lenses
    return lenses_on_known_mounts


def _adapter_has_name(
    *, mount_adapter: MountAdapter, mention: MountAdapterMention
) -> bool:
    """Return whether the adapter's maker and model match every name the person gave."""
    if mention.maker is not None:
        if not is_same_name(
            first_name=mount_adapter.maker or "", second_name=mention.maker
        ):
            return False
    if mention.model is not None:
        if not is_same_name(
            first_name=mount_adapter.model or "", second_name=mention.model
        ):
            return False
    return True


def _keep_rows_in_mount(
    *, catalog_rows: list[ScoredCatalogRowT], mount_name: str
) -> list[ScoredCatalogRowT]:
    """Keep the catalog rows whose mount is the one the person named."""
    return list_items_with_same_name(
        items=catalog_rows,
        name=mount_name,
        read_name=lambda catalog_row: catalog_row.mount_name,
    )


def _model_numbers_and_generations_of(*, model_name: str) -> tuple[set[float], set[int]]:
    """Return the numbers and the generation marks written in a model name.

    The numbers are what tell two products of one line apart: "EF 600mm
    f/4L" is not "EF 500mm f/4L", and "24-70mm f/2.8" holds 24, 70 and 2.8.
    A generation is written as "II", "Mark IV", "Mk4" or glued to a number,
    as in Nikon "Z 6II"; each becomes its number, and a "Mark" or "Mk" number
    is not also counted among the plain numbers.

    Args:
        model_name: A model name as the person or the catalog wrote it.

    Returns:
        The numbers, and the generation numbers.
    """
    generation_numbers: set[int] = set()
    lowercase_name = model_name.lower()
    marked_generation_texts = re.findall(pattern=MARKED_GENERATION_PATTERN, string=lowercase_name)
    for marked_generation_text in marked_generation_texts:
        if marked_generation_text.isdigit():
            generation_numbers.add(int(marked_generation_text))
        elif marked_generation_text in ROMAN_GENERATION_NUMBERS:
            generation_numbers.add(ROMAN_GENERATION_NUMBERS[marked_generation_text])
    name_without_marks = re.sub(pattern=MARKED_GENERATION_PATTERN, repl=" ", string=lowercase_name)
    name_with_split_generations = re.sub(
        pattern=r"(\d)(ii|iii|iv|vi|vii|viii)\b",
        repl=r"\1 \2",
        string=name_without_marks,
    )
    name_tokens = normalize_text_for_comparison(text=name_with_split_generations).split()
    for name_token in name_tokens:
        if name_token in ROMAN_GENERATION_NUMBERS:
            generation_numbers.add(ROMAN_GENERATION_NUMBERS[name_token])
    model_numbers = {
        float(number_text)
        for number_text in re.findall(pattern=r"\d+(?:\.\d+)?", string=name_with_split_generations)
    }
    return model_numbers, generation_numbers


def _catalog_row_contradicts_the_mention(
    *, catalog_row: CameraMatch | LensMatch, stated_model: str | None
) -> bool:
    """Say whether a catalog row is a different product from the model the person stated.

    The catalog search ranks rows by how alike the names are spelled, so a
    product of the same line with other numbers scores high. A row is a
    different product when the stated model has a number that none of the
    row's names has ("600" against "500"), or a generation that differs from
    the row's ("III" against "II"). A number or generation the person left
    out is not a contradiction: "EF 70-200mm f/4L" may still be the catalog's
    "EF 70-200mm f/4L IS USM", and the card shows the full catalog name. The
    row's own name and its aliases are each checked, and one that agrees is
    enough.

    Args:
        catalog_row: A camera or lens the catalog search returned.
        stated_model: The model the person named, without the maker, or None.

    Returns:
        True when the row cannot be the product the person stated.
    """
    if stated_model is None:
        return False
    stated_numbers, stated_generations = _model_numbers_and_generations_of(
        model_name=stated_model
    )
    catalog_names = [catalog_row.model, *catalog_row.model_aliases]
    for catalog_name in catalog_names:
        catalog_numbers, catalog_generations = _model_numbers_and_generations_of(
            model_name=catalog_name
        )
        every_stated_number_is_in_the_name = all(
            any(
                abs(stated_number - catalog_number) < STATED_NUMBER_TOLERANCE
                for catalog_number in catalog_numbers
            )
            for stated_number in stated_numbers
        )
        generations_agree = not stated_generations or stated_generations == catalog_generations
        if every_stated_number_is_in_the_name and generations_agree:
            return False
    return True


def _lens_contradicts_the_stated_optics(*, lens: LensMatch, mention: LensMention) -> bool:
    """Say whether a catalog lens has a focal length or aperture other than the one stated.

    Claude passes the focal lengths and the aperture as separate facts. A
    lens whose numbers differ is another product, whatever its name.

    Args:
        lens: A lens the catalog search returned.
        mention: The lens as Claude passed it.

    Returns:
        True when a stated focal length or aperture differs from the lens.
    """
    stated_and_catalog_values = [
        (mention.focal_length_min_mm, lens.focal_length_min_mm),
        (mention.focal_length_max_mm, lens.focal_length_max_mm),
        (mention.max_aperture, lens.max_aperture),
    ]
    for stated_value, catalog_value in stated_and_catalog_values:
        if stated_value is None or catalog_value is None:
            continue
        if abs(stated_value - catalog_value) >= STATED_NUMBER_TOLERANCE:
            return True
    return False


def _closest_rows(
    *, catalog_rows: list[ScoredCatalogRowT]
) -> list[ScoredCatalogRowT]:
    """Return the rows that tie for the best name score, or none when the best is too low.

    The search returns rows ordered by `match_score`, highest first.
    A row within `AMBIGUITY_SCORE_MARGIN` of the best counts as a tie,
    because a score that close does not tell two products apart.
    """
    if not catalog_rows:
        return []
    best_score = catalog_rows[0].match_score
    if best_score < ACCEPT_MINIMUM_SCORE:
        return []
    return [
        catalog_row
        for catalog_row in catalog_rows
        if best_score - catalog_row.match_score <= AMBIGUITY_SCORE_MARGIN
    ]


def _list_catalog_mounts_with_closest_keys(
    *, mount_name_key: str, catalog_mount_names_by_key: dict[str, list[str]]
) -> list[str]:
    """Return the catalog mounts whose keys are closest to a key that matched none.

    Closeness is `difflib`'s similarity ratio. A catalog mount and its
    aliases have different keys, so one mount can be close several times;
    each mount is listed once, so Claude offers the person distinct choices.

    Args:
        mount_name_key: The `normalize_mount_name_key` of the mentioned mount.
        catalog_mount_names_by_key: From `_load_catalog_mount_names_by_key`.
    """
    closest_keys = difflib.get_close_matches(
        word=mount_name_key,
        possibilities=list(catalog_mount_names_by_key),
        n=MOUNT_SUGGESTION_COUNT,
        cutoff=MOUNT_SUGGESTION_MINIMUM_SIMILARITY,
    )
    closest_mount_names: list[str] = []
    for closest_key in closest_keys:
        closest_mount_name = catalog_mount_names_by_key[closest_key][0]
        if closest_mount_name not in closest_mount_names:
            closest_mount_names.append(closest_mount_name)
    return closest_mount_names


def _build_camera_card_details(*, camera: Camera) -> GearCardDetails:
    """Copy the catalog facts of a camera body into the fields a card shows."""
    return GearCardDetails(
        display_name=camera.display_name,
        maker=camera.maker,
        model=camera.model,
        mount_name=camera.mount_name,
        crop_factor=camera.crop_factor,
    )


def _build_lens_card_details(*, lens: Lens) -> GearCardDetails:
    """Copy the catalog facts of a lens into the fields a card shows."""
    return GearCardDetails(
        display_name=lens.display_name,
        maker=lens.maker,
        model=lens.model,
        mount_name=lens.mount_name,
        crop_factor=lens.crop_factor,
        focal_length_min_mm=lens.focal_length_min_mm,
        focal_length_max_mm=lens.focal_length_max_mm,
        max_aperture=lens.max_aperture,
    )


def _build_mount_adapter_card_details(*, mount_adapter: MountAdapter) -> GearCardDetails:
    """Copy the catalog facts of a mount adapter into the fields a card shows."""
    return GearCardDetails(
        display_name=mount_adapter.display_name,
        maker=mount_adapter.maker,
        model=mount_adapter.model,
        mount_name=mount_adapter.from_mount_name,
        to_mount_name=mount_adapter.to_mount_name,
        focal_multiplier=mount_adapter.focal_multiplier,
        keeps_autofocus=mount_adapter.keeps_autofocus,
    )
