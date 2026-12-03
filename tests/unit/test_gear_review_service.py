"""Checks the Python rules that turn the gear Claude passed to `save_gear` into cards.

`GearReviewService` runs its real catalog matching. A fake database answers
the `gear.find_*` stored functions with fixed catalog rows, so no Postgres is
needed. A wrong rule here would offer to save gear the person already has,
hide a product they named, or show a card for an item the catalog cannot
store.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from backend.bin.db_service import DbService
from backend.schemas.gear_models import (
    CameraMatch,
    GearMentions,
    LensMatch,
    Mount,
    MountAdapter,
    MountAlias,
    OwnedCamera,
    OwnedGear,
)
from backend.user.gear_review_service import GearReviewService
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

RF_MOUNT_ID = uuid4()
EF_MOUNT_ID = uuid4()
E_MOUNT_ID = uuid4()
CATALOG_MOUNT_NAMES = ["Canon RF", "Canon EF", "Sony E", "Micro 4/3 System", "Leica M"]
CATALOG_MOUNT_ALIASES = [
    MountAlias(alias_name="MFT", mount_name="Micro 4/3 System"),
    MountAlias(alias_name="FE", mount_name="Sony E"),
    MountAlias(alias_name="Canon RF-S", mount_name="Canon RF"),
]


def _camera(*, model: str, mount_name: str, score: float) -> CameraMatch:
    """Build a catalog camera search result."""
    return CameraMatch(
        item_id=uuid4(),
        maker="Canon",
        model=model,
        mount_id=RF_MOUNT_ID,
        mount_name=mount_name,
        crop_factor=1,
        record_status="accepted",
        record_source="lensfun",
        match_score=score,
    )


def _lens(
    *, mount_name: str, score: float, mount_id: UUID, model: str = "35mm f/1.4 DG HSM | A"
) -> LensMatch:
    """Build a catalog lens search result for one Sigma lens in one mount."""
    return LensMatch(
        item_id=uuid4(),
        maker="Sigma",
        model=model,
        mount_id=mount_id,
        mount_name=mount_name,
        focal_length_min_mm=35,
        focal_length_max_mm=35,
        max_aperture=1.4,
        record_status="accepted",
        record_source="lensfun",
        match_score=score,
    )


def _owned_copy(*, catalog_camera: CameraMatch, quantity: int, is_archived: bool) -> OwnedCamera:
    """Build the person's owned copy of a catalog camera."""
    return OwnedCamera(
        **catalog_camera.model_dump(exclude={"match_score"}),
        quantity=quantity,
        is_default=False,
        is_archived=is_archived,
    )


class FakeGearDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that returns the catalog rows a test sets.

    The search text is ignored, so each test controls the matches directly.
    """

    def __init__(self) -> None:
        """Start with an empty catalog."""
        self.cameras: list[CameraMatch] = []
        self.lenses: list[LensMatch] = []
        self.adapters: list[MountAdapter] = []

    def list_mounts(self) -> list[Mount]:
        """Return the catalog mounts the tests name."""
        return [
            Mount(
                mount_id=uuid4(),
                mount_name=mount_name,
                record_status="accepted",
                record_source="lensfun",
                created_at=datetime(year=2026, month=10, day=1, tzinfo=UTC),
            )
            for mount_name in CATALOG_MOUNT_NAMES
        ]

    def list_mount_aliases(self) -> list[MountAlias]:
        """Return the aliases the tests name."""
        return CATALOG_MOUNT_ALIASES

    def find_cameras_by_name(
        self, *, search_text: str, minimum_similarity: float
    ) -> list[CameraMatch]:
        """Return the configured cameras."""
        return self.cameras

    def find_lenses_by_name(
        self, *, search_text: str, minimum_similarity: float
    ) -> list[LensMatch]:
        """Return the configured lenses."""
        return self.lenses

    def find_mount_adapters(
        self, *, from_mount_name: str, to_mount_name: str
    ) -> list[MountAdapter]:
        """Return the configured adapters."""
        return self.adapters


def _review_service(*, fake_db: FakeGearDb) -> GearReviewService:
    """Build the review service on top of the fake database."""
    return GearReviewService(db_service=cast(DbService, fake_db))


def test_unknown_camera_asks_for_every_missing_catalog_fact_and_gets_no_card() -> None:
    """A body the catalog lacks needs its mount and crop factor before Save can store it."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Acme", "model": "X1"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []
    assert [issue.issue_kind for issue in review.issues] == ["missing_details"]
    assert "mount_name" in review.issues[0].detail
    assert "crop_factor" in review.issues[0].detail


def test_unknown_camera_with_every_fact_gets_a_save_card_with_no_catalog_item() -> None:
    """Save adds the product to the catalog later, so the card has no item id yet."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [
                    {
                        "maker": "Acme",
                        "model": "X1",
                        "mount_name": "Sony E",
                        "crop_factor": 1.5,
                    }
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.issues == []
    card_candidate = review.card_candidates[0]
    assert card_candidate.card_state == "save_offered"
    assert card_candidate.item_id is None
    assert card_candidate.gear_details.mount_name == "Sony E"


def test_a_card_starts_at_one_unless_the_person_gave_a_count() -> None:
    """The person adjusts the count on the card, so a missing count is not asked about."""
    fake_db = FakeGearDb()
    fake_db.cameras = [_camera(model="EOS R5", mount_name="Canon RF", score=0.95)]
    service = _review_service(fake_db=fake_db)

    review_without_count = service.review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "EOS R5"}]}
        ),
        owned_gear=OwnedGear(),
    )
    review_with_count = service.review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "EOS R5", "quantity": 2}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review_without_count.issues == []
    assert review_without_count.card_candidates[0].quantity == 1
    assert review_with_count.card_candidates[0].quantity == 2


def test_two_products_that_match_equally_each_get_a_save_card() -> None:
    """The person may own both, so neither product is hidden behind a question."""
    fake_db = FakeGearDb()
    fake_db.cameras = [
        _camera(model="EOS R5", mount_name="Canon RF", score=0.9),
        _camera(model="EOS R5 Mark II", mount_name="Canon RF", score=0.88),
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "EOS R5"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review.issues == []
    assert [card.gear_details.model for card in review.card_candidates] == [
        "EOS R5",
        "EOS R5 Mark II",
    ]
    assert {card.card_state for card in review.card_candidates} == {"save_offered"}


def test_one_lens_sold_in_two_mounts_asks_which_mount() -> None:
    """With no body to decide, the person is asked which mount their Sigma has."""
    fake_db = FakeGearDb()
    fake_db.lenses = [
        _lens(mount_name="Canon EF", score=0.9, mount_id=EF_MOUNT_ID),
        _lens(mount_name="Sony E", score=0.9, mount_id=E_MOUNT_ID),
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"lenses": [{"maker": "Sigma", "model": "35mm f/1.4"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []
    assert [issue.issue_kind for issue in review.issues] == ["lens_mount_unknown"]
    assert "Canon EF" in review.issues[0].detail and "Sony E" in review.issues[0].detail


def test_lens_mount_is_chosen_from_the_body_the_person_named() -> None:
    """A Sony E body picks the Sony E row of the Sigma, so nothing is asked."""
    fake_db = FakeGearDb()
    fake_db.cameras = [_camera(model="A7 IV", mount_name="Sony E", score=0.95)]
    fake_db.lenses = [
        _lens(mount_name="Canon EF", score=0.9, mount_id=EF_MOUNT_ID),
        _lens(mount_name="Sony E", score=0.9, mount_id=E_MOUNT_ID),
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [{"maker": "Sony", "model": "A7 IV"}],
                "lenses": [{"maker": "Sigma", "model": "35mm f/1.4"}],
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.issues == []
    lens_cards = [card for card in review.card_candidates if card.gear_type == "lens"]
    assert [card.gear_details.mount_name for card in lens_cards] == ["Sony E"]


def test_lens_that_fits_no_body_still_gets_a_save_card() -> None:
    """An EF lens with only an RF body is offered: a person may own gear that does not fit."""
    fake_db = FakeGearDb()
    fake_db.cameras = [_camera(model="EOS R5", mount_name="Canon RF", score=0.95)]
    fake_db.lenses = [_lens(mount_name="Canon EF", score=0.95, mount_id=EF_MOUNT_ID)]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [{"maker": "Canon", "model": "EOS R5"}],
                "lenses": [
                    {"maker": "Sigma", "model": "35mm f/1.4", "mount_name": "Canon EF"}
                ],
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.issues == []
    assert [card.gear_type for card in review.card_candidates] == ["camera", "lens"]


def test_owned_item_says_so_and_archived_item_offers_unarchive() -> None:
    """An owned body has no button; an archived one gets Unarchive with its stored count."""
    fake_db = FakeGearDb()
    owned_body = _camera(model="EOS R5", mount_name="Canon RF", score=0.95)
    archived_body = _camera(model="EOS R6", mount_name="Canon RF", score=0.95)
    owned_gear = OwnedGear(
        cameras=[
            _owned_copy(catalog_camera=owned_body, quantity=1, is_archived=False),
            _owned_copy(catalog_camera=archived_body, quantity=3, is_archived=True),
        ]
    )
    service = _review_service(fake_db=fake_db)

    fake_db.cameras = [owned_body]
    owned_review = service.review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "EOS R5"}]}
        ),
        owned_gear=owned_gear,
    )
    fake_db.cameras = [archived_body]
    archived_review = service.review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "EOS R6"}]}
        ),
        owned_gear=owned_gear,
    )

    assert owned_review.card_candidates[0].card_state == "already_owned"
    assert archived_review.card_candidates[0].card_state == "unarchive_offered"
    assert archived_review.card_candidates[0].quantity == 3


def test_two_mentions_of_one_catalog_item_get_one_card() -> None:
    """"My R5" and "the Canon body" in one message must not offer the R5 twice."""
    fake_db = FakeGearDb()
    fake_db.cameras = [_camera(model="EOS R5", mount_name="Canon RF", score=0.95)]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [
                    {"maker": "Canon", "model": "EOS R5"},
                    {"maker": "Canon", "model": "R5"},
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert len(review.card_candidates) == 1


def test_nothing_mentioned_asks_which_gear_to_add() -> None:
    """An empty call shows no card and tells Claude to ask."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions(), owned_gear=OwnedGear()
    )

    assert review.card_candidates == []
    assert [issue.issue_kind for issue in review.issues] == ["no_gear_mentioned"]


def test_a_mount_spelled_another_way_is_stored_with_the_catalog_name() -> None:
    """"Sony E-mount" and the alias "MFT" become the catalog's `Sony E` and `Micro 4/3 System`."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [
                    {
                        "maker": "Acme",
                        "model": "X1",
                        "mount_name": "Sony E-mount",
                        "crop_factor": 1,
                    },
                    {
                        "maker": "Acme",
                        "model": "X2",
                        "mount_name": "MFT",
                        "crop_factor": 2,
                    },
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.issues == []
    assert [card.gear_details.mount_name for card in review.card_candidates] == [
        "Sony E",
        "Micro 4/3 System",
    ]


def test_a_mount_the_catalog_lacks_gets_no_card_and_names_the_closest_mounts() -> None:
    """An unknown mount is never added: Claude is told which catalog mounts to ask about."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions.model_validate(
            {
                "lenses": [
                    {
                        "maker": "Acme",
                        "model": "50mm f/1.8",
                        "mount_name": "Leica MM",
                        "focal_length_min_mm": 50,
                        "focal_length_max_mm": 50,
                        "max_aperture": 1.8,
                    }
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []
    assert [issue.issue_kind for issue in review.issues] == ["unknown_mount"]
    assert "Leica M" in review.issues[0].detail


def test_a_mount_suggested_through_an_alias_is_listed_once() -> None:
    """"Cannon RF" is close to `Canon RF` and to its alias "Canon RF-S", and `Canon RF` is named once."""
    review = _review_service(fake_db=FakeGearDb()).review(
        gear_mentions=GearMentions.model_validate(
            {
                "cameras": [
                    {"maker": "Acme", "model": "X1", "mount_name": "Cannon RF", "crop_factor": 1}
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    text_after_suggestion_label = review.issues[0].detail.split("closest catalog mounts are: ")[1]
    suggestion_list_text = text_after_suggestion_label.split(".")[0]
    suggested_mount_names = suggestion_list_text.split("; ")
    assert suggested_mount_names.count("Canon RF") == 1


def _canon_super_telephoto(*, model: str, focal_length_mm: float, score: float) -> LensMatch:
    """Build a catalog search result for one Canon EF super-telephoto prime."""
    return LensMatch(
        item_id=uuid4(),
        maker="Canon",
        model=model,
        mount_id=EF_MOUNT_ID,
        mount_name="Canon EF",
        focal_length_min_mm=focal_length_mm,
        focal_length_max_mm=focal_length_mm,
        max_aperture=4,
        record_status="accepted",
        record_source="lensfun",
        match_score=score,
    )


def test_a_lens_with_other_numbers_is_never_offered_in_place_of_the_one_named() -> None:
    """"EF 600mm f/4L IS III" is not the catalog's "EF 500mm f/4L IS II USM".

    The catalog search scored the 500mm at 0.667 for that name, above the
    acceptance score, so the person was offered a Save card for a lens they do
    not own. The 600mm is not in the catalog, so its missing facts are asked.
    """
    fake_db = FakeGearDb()
    fake_db.lenses = [
        _canon_super_telephoto(model="EF 500mm f/4L IS II USM", focal_length_mm=500, score=0.667)
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"lenses": [{"maker": "Canon", "model": "EF 600mm f/4L IS III"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []
    assert [issue.issue_kind for issue in review.issues] == ["missing_details"]
    assert "not in the catalog" in review.issues[0].detail


def test_a_lens_of_another_generation_is_never_offered_in_place_of_the_one_named() -> None:
    """A stated "III" rules out the catalog's "II" of the same lens, even with the same optics."""
    fake_db = FakeGearDb()
    fake_db.lenses = [
        _canon_super_telephoto(model="EF 500mm f/4L IS II USM", focal_length_mm=500, score=0.9)
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"lenses": [{"maker": "Canon", "model": "EF 500mm f/4L IS III"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []


def test_a_lens_whose_stated_focal_length_differs_is_never_offered() -> None:
    """A focal length passed as a fact rules out a catalog lens with another one."""
    fake_db = FakeGearDb()
    fake_db.lenses = [
        _canon_super_telephoto(model="EF 500mm f/4L IS II USM", focal_length_mm=500, score=0.9)
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {
                "lenses": [
                    {
                        "maker": "Canon",
                        "model": "super telephoto",
                        "focal_length_min_mm": 600,
                        "focal_length_max_mm": 600,
                    }
                ]
            }
        ),
        owned_gear=OwnedGear(),
    )

    assert review.card_candidates == []


def test_a_lens_named_with_fewer_details_still_matches_its_catalog_row() -> None:
    """Leaving out "IS II USM" is not a contradiction, so the catalog lens is offered."""
    fake_db = FakeGearDb()
    fake_db.lenses = [
        _canon_super_telephoto(model="EF 500mm f/4L IS II USM", focal_length_mm=500, score=0.8)
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"lenses": [{"maker": "Canon", "model": "EF 500mm f/4"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert [card.gear_details.model for card in review.card_candidates] == [
        "EF 500mm f/4L IS II USM"
    ]


def test_a_body_of_another_generation_is_never_offered_in_place_of_the_one_named() -> None:
    """"EOS 5D Mark IV" is not the catalog's "EOS 5D Mark III", and "Mk4" is the same as "Mark IV"."""
    fake_db = FakeGearDb()
    fake_db.cameras = [
        _camera(model="EOS 5D Mark III", mount_name="Canon EF", score=0.9),
        _camera(model="EOS 5D Mark IV", mount_name="Canon EF", score=0.88),
    ]

    review = _review_service(fake_db=fake_db).review(
        gear_mentions=GearMentions.model_validate(
            {"cameras": [{"maker": "Canon", "model": "5D Mk4"}]}
        ),
        owned_gear=OwnedGear(),
    )

    assert [card.gear_details.model for card in review.card_candidates] == ["EOS 5D Mark IV"]
