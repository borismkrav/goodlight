"""Checks the Moodboard tab's routes through FastAPI: the list, adding an upload, editing a caption or tags, deleting, managing folders, saving a drag, and loading a picture.

A fake `PlanReferenceService` stands in for the real one and a fake plan service
approves the plan, so the tests run the real routes, request validation, size
limits, and error mapping with no database. A wrong rule here would read a 12 MB upload whole, answer 500 for a text file,
or demand a header that an `<img>` tag cannot send.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_reference_router import (
    plan_reference_router,
    plan_reference_service_from_app,
)
from backend.bin.uploaded_image import UnreadableImage
from backend.plan.plan_reference_service import (
    PlanReferenceFolderNotFound,
    PlanReferenceNotFound,
    PlanReferenceRejected,
    PlanReferenceService,
)
from backend.plan.plan_service import PlanService
from backend.schemas.plan_reference_models import (
    PlanReference,
    PlanReferenceFolder,
    PlanReferenceImage,
    ReferenceArrangement,
)
from tests.unit.plan_service_fake import OwnedPlanService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
MISSING_REFERENCE_ID = UUID(int=0)
NOW = datetime(year=2026, month=10, day=19, tzinfo=UTC)


def _reference(
    *,
    caption: str = "",
    tags: list[str] | None = None,
    original_file_name: str = "",
    source_url: str = "",
) -> PlanReference:
    """Return one stored reference with the given caption, tags, and file name."""
    return PlanReference(
        plan_reference_id=uuid4(),
        plan_id=PLAN_ID,
        plan_reference_folder_id=None,
        caption=caption,
        tags=[] if tags is None else tags,
        original_file_name=original_file_name,
        source_url=source_url,
        image_width_px=1200,
        image_height_px=800,
        sort_position=1,
        image_stored_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


def _folder(*, folder_name: str = "Light") -> PlanReferenceFolder:
    """Return one stored folder with the given name."""
    return PlanReferenceFolder(
        plan_reference_folder_id=uuid4(),
        plan_id=PLAN_ID,
        folder_name=folder_name,
        sort_position=1,
        created_at=NOW,
        updated_at=NOW,
    )


class FakePlanReferenceRouteService:
    """Returns one reference and raises the errors the real service raises."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.uploaded_files: list[tuple[bytes, str]] = []
        self.uploaded_file_names: list[str] = []
        self.replaced_pictures: list[tuple[UUID, bytes, str]] = []
        self.upload_folder_ids: list[UUID | None] = []
        self.uploaded_source_urls: list[str] = []
        self.caption_changes: list[str] = []
        self.tag_changes: list[list[str]] = []
        self.added_folder_names: list[str] = []
        self.renamed_folder_names: list[str] = []
        self.deleted_folder_ids: list[UUID] = []
        self.received_arrangements: list[ReferenceArrangement] = []
        self.deleted_reference_ids: list[UUID] = []

    def list_references(self, *, plan_id: UUID) -> list[PlanReference]:
        """Return one reference."""
        return [_reference(caption="soft light")]

    def add_uploaded_reference(
        self,
        *,
        plan_id: UUID,
        uploaded_image_bytes: bytes,
        caption: str,
        original_file_name: str,
        plan_reference_folder_id: UUID | None = None,
        source_url: str = "",
    ) -> PlanReference:
        """Record the file, or raise the error for bytes that are not an image."""
        if uploaded_image_bytes == b"garbage":
            raise UnreadableImage
        self.uploaded_files.append((uploaded_image_bytes, caption))
        self.uploaded_file_names.append(original_file_name)
        self.upload_folder_ids.append(plan_reference_folder_id)
        self.uploaded_source_urls.append(source_url)
        return _reference(
            caption=caption, original_file_name=original_file_name, source_url=source_url
        )

    def replace_reference_image(
        self,
        *,
        plan_id: UUID,
        plan_reference_id: UUID,
        uploaded_image_bytes: bytes,
        original_file_name: str,
    ) -> PlanReference:
        """Record the replacement, or raise for bytes that are not an image or a missing reference."""
        if plan_reference_id == MISSING_REFERENCE_ID:
            raise PlanReferenceNotFound
        if uploaded_image_bytes == b"garbage":
            raise UnreadableImage
        self.replaced_pictures.append(
            (plan_reference_id, uploaded_image_bytes, original_file_name)
        )
        return _reference(original_file_name=original_file_name)

    def update_caption(
        self, *, plan_id: UUID, plan_reference_id: UUID, caption: str
    ) -> PlanReference:
        """Record the caption, or raise for the id of a missing reference."""
        if plan_reference_id == MISSING_REFERENCE_ID:
            raise PlanReferenceNotFound
        self.caption_changes.append(caption)
        return _reference(caption=caption)

    def update_tags(
        self, *, plan_id: UUID, plan_reference_id: UUID, tags: list[str]
    ) -> PlanReference:
        """Record the tags, or raise for the id of a missing reference."""
        if plan_reference_id == MISSING_REFERENCE_ID:
            raise PlanReferenceNotFound
        self.tag_changes.append(tags)
        return _reference(tags=tags)

    def list_folders(self, *, plan_id: UUID) -> list[PlanReferenceFolder]:
        """Return one folder."""
        return [_folder()]

    def add_folder(self, *, plan_id: UUID, folder_name: str) -> PlanReferenceFolder:
        """Record the name and return the folder."""
        self.added_folder_names.append(folder_name)
        return _folder(folder_name=folder_name)

    def rename_folder(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID, folder_name: str
    ) -> PlanReferenceFolder:
        """Record the name, or raise for the id of a missing folder."""
        if plan_reference_folder_id == MISSING_REFERENCE_ID:
            raise PlanReferenceFolderNotFound
        self.renamed_folder_names.append(folder_name)
        return _folder(folder_name=folder_name)

    def delete_folder(self, *, plan_id: UUID, plan_reference_folder_id: UUID) -> None:
        """Record the id, or raise for the id of a missing folder."""
        if plan_reference_folder_id == MISSING_REFERENCE_ID:
            raise PlanReferenceFolderNotFound
        self.deleted_folder_ids.append(plan_reference_folder_id)

    def arrange_board(
        self, *, plan_id: UUID, reference_arrangement: ReferenceArrangement
    ) -> list[PlanReference]:
        """Record the arrangement, or raise for the arrangement of an old board."""
        if reference_arrangement.folder_ids and reference_arrangement.folder_ids[0] == MISSING_REFERENCE_ID:
            raise PlanReferenceRejected(detail="The mood board changed since it was loaded.")
        self.received_arrangements.append(reference_arrangement)
        return [_reference(caption="moved")]

    def delete_reference(self, *, plan_id: UUID, plan_reference_id: UUID) -> None:
        """Record the id, or raise for the id of a missing reference."""
        if plan_reference_id == MISSING_REFERENCE_ID:
            raise PlanReferenceNotFound
        self.deleted_reference_ids.append(plan_reference_id)

    def get_reference_image(
        self, *, plan_id: UUID, plan_reference_id: UUID
    ) -> PlanReferenceImage:
        """Return a tiny JPEG, or raise for the id of a missing reference."""
        if plan_reference_id == MISSING_REFERENCE_ID:
            raise PlanReferenceNotFound
        return PlanReferenceImage(
            plan_reference_id=plan_reference_id, image_bytes=b"\xff\xd8\xff\xd9", updated_at=NOW
        )


@pytest.fixture(name="fake_reference_service")
def fake_reference_service_fixture() -> FakePlanReferenceRouteService:
    """Return the fake service the client's routes call."""
    return FakePlanReferenceRouteService()


def _build_app(*, fake_reference_service: FakePlanReferenceRouteService) -> FastAPI:
    """Build an app with the reference router, the real error handlers, and the fake service."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plan_reference_router, prefix="/api")
    app.dependency_overrides[plan_reference_service_from_app] = lambda: cast(
        PlanReferenceService, fake_reference_service
    )
    return app


@pytest.fixture(name="client")
def client_fixture(fake_reference_service: FakePlanReferenceRouteService) -> TestClient:
    """Return a client whose plan is owned by the caller."""
    app = _build_app(fake_reference_service=fake_reference_service)
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


@pytest.fixture(name="image_client")
def image_client_fixture(fake_reference_service: FakePlanReferenceRouteService) -> TestClient:
    """Return a client with no person or plan overrides, like a browser `<img>` request."""
    return TestClient(_build_app(fake_reference_service=fake_reference_service))


def test_the_board_is_listed_with_the_image_url(client: TestClient) -> None:
    """The tab reads every tile's picture address from the list."""
    response = client.get(f"/api/plans/{PLAN_ID}/references")

    assert response.status_code == 200
    listed_reference = response.json()[0]
    assert listed_reference["caption"] == "soft light"
    assert listed_reference["image_width_px"] == 1200
    assert listed_reference["image_height_px"] == 800
    assert listed_reference["tags"] == []
    assert listed_reference["plan_reference_folder_id"] is None
    assert listed_reference["image_url"].startswith(f"/api/plans/{PLAN_ID}/references/")
    assert "reference_url" not in listed_reference
    assert "kind" not in listed_reference


def test_the_board_of_a_plan_of_someone_else_is_a_404(client: TestClient) -> None:
    """A plan the caller does not own is reported as missing."""
    response = client.get(f"/api/plans/{uuid4()}/references")

    assert response.status_code == 404


def test_an_upload_sends_the_bytes_and_the_caption_to_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The multipart field `image` is the file and `caption` is the text."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("look.png", b"picture bytes", "image/png")},
        data={"caption": "  blue hour  "},
    )

    assert response.status_code == 200
    assert fake_reference_service.uploaded_files == [(b"picture bytes", "blue hour")]


def test_an_upload_stores_only_the_file_name_without_a_folder_path(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The name is compared with later picks, so a path some browsers send is cut off."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("Shoot day/IMG_4021.jpg", b"picture bytes", "image/jpeg")},
    )

    assert response.status_code == 200
    assert response.json()["original_file_name"] == "IMG_4021.jpg"
    assert fake_reference_service.uploaded_file_names == ["IMG_4021.jpg"]


def test_a_replacement_sends_the_bytes_and_the_file_name_to_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The multipart field `image` is the new picture, and the reference is named in the path."""
    reference_id = uuid4()

    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{reference_id}/image",
        files={"image": ("IMG_4021.jpg", b"new picture bytes", "image/jpeg")},
    )

    assert response.status_code == 200
    assert fake_reference_service.replaced_pictures == [
        (reference_id, b"new picture bytes", "IMG_4021.jpg")
    ]


def test_a_replacement_of_a_missing_reference_is_a_404(client: TestClient) -> None:
    """The screen is told the picture it meant to replace is gone."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{MISSING_REFERENCE_ID}/image",
        files={"image": ("look.png", b"picture bytes", "image/png")},
    )

    assert response.status_code == 404


def test_a_replacement_that_is_not_an_image_is_a_422(client: TestClient) -> None:
    """A text file renamed to .png is refused with the same status as a first upload."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}/image",
        files={"image": ("look.png", b"garbage", "image/png")},
    )

    assert response.status_code == 422


def test_a_replacement_over_the_size_limit_is_a_413_and_never_reaches_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The size limit is checked before the file is read whole."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}/image",
        files={"image": ("look.png", b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/png")},
    )

    assert response.status_code == 413
    assert fake_reference_service.replaced_pictures == []


def test_an_upload_passes_the_folder_field_to_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The multipart field `plan_reference_folder_id` is the folder the picture was dropped on."""
    folder_id = UUID("00000000-0000-0000-0000-0000000000f1")
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("look.png", b"picture bytes", "image/png")},
        data={"plan_reference_folder_id": str(folder_id)},
    )

    assert response.status_code == 200
    assert fake_reference_service.upload_folder_ids == [folder_id]


def test_an_upload_over_10_mb_is_a_413_and_never_reaches_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The route refuses a huge file without handing it to Pillow."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("big.png", b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/png")},
    )

    assert response.status_code == 413
    assert fake_reference_service.uploaded_files == []


def test_an_upload_that_is_not_an_image_is_a_422(client: TestClient) -> None:
    """A text file renamed to .png answers with a sentence, not a 500."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("fake.png", b"garbage", "image/png")},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "That file is not an image the app can read."}


def test_an_upload_with_a_caption_over_300_characters_is_a_422(client: TestClient) -> None:
    """The form field has the same limit as the JSON body."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/upload",
        files={"image": ("look.png", b"picture bytes", "image/png")},
        data={"caption": "x" * 301},
    )

    assert response.status_code == 422


def test_a_caption_is_changed_and_returned(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The tile edits its caption with one PATCH."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}", json={"caption": "hard flash"}
    )

    assert response.status_code == 200
    assert response.json()["caption"] == "hard flash"
    assert fake_reference_service.caption_changes == ["hard flash"]


def test_a_caption_change_of_a_missing_reference_is_a_404(client: TestClient) -> None:
    """`PlanReferenceNotFound` becomes a 404."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/references/{MISSING_REFERENCE_ID}", json={"caption": "x"}
    )

    assert response.status_code == 404


def test_a_reference_is_deleted_with_an_empty_204(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The response has no body, and the service got the id."""
    reference_id = uuid4()

    response = client.delete(f"/api/plans/{PLAN_ID}/references/{reference_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert fake_reference_service.deleted_reference_ids == [reference_id]


def test_deleting_a_missing_reference_is_a_404(client: TestClient) -> None:
    """`PlanReferenceNotFound` becomes a 404."""
    response = client.delete(f"/api/plans/{PLAN_ID}/references/{MISSING_REFERENCE_ID}")

    assert response.status_code == 404


def test_the_picture_is_served_as_a_cached_jpeg_without_any_person_header(
    image_client: TestClient,
) -> None:
    """An `<img>` tag cannot send `X-Person-Id`, so this route must not ask for it."""
    response = image_client.get(f"/api/plans/{PLAN_ID}/references/{uuid4()}/image")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "max-age=31536000, immutable"
    assert response.content == b"\xff\xd8\xff\xd9"


def test_the_picture_of_a_missing_reference_is_a_404(image_client: TestClient) -> None:
    """A reference that does not exist, or one of another plan, has no picture to send."""
    response = image_client.get(
        f"/api/plans/{PLAN_ID}/references/{MISSING_REFERENCE_ID}/image"
    )

    assert response.status_code == 404


def test_the_image_link_route_no_longer_exists(client: TestClient) -> None:
    """Only uploads are accepted, so posting an address answers 405 (the path now matches only `PATCH` and `DELETE`)."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/url",
        json={"reference_url": "https://example.com/a.jpg"},
    )

    assert response.status_code == 405


def test_tags_are_cleaned_before_they_reach_the_service(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The service stores the cleaned spelling, so "#Golden  Hour" and "golden hour" are one tag."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}/tags",
        json={"tags": ["#Golden  Hour", "pose", "golden hour", "  "]},
    )

    assert response.status_code == 200
    assert response.json()["tags"] == ["golden hour", "pose"]
    assert fake_reference_service.tag_changes == [["golden hour", "pose"]]


def test_a_tag_over_24_characters_is_a_422(client: TestClient) -> None:
    """A long tag would not fit its chip, so the body is refused."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}/tags", json={"tags": ["x" * 25]}
    )

    assert response.status_code == 422


def test_more_than_8_tags_is_a_422(client: TestClient) -> None:
    """The database allows 8 tags, so the body is refused before it gets there."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{uuid4()}/tags",
        json={"tags": [f"tag {tag_number}" for tag_number in range(9)]},
    )

    assert response.status_code == 422


def test_a_tag_change_of_a_missing_reference_is_a_404(client: TestClient) -> None:
    """`PlanReferenceNotFound` becomes a 404."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/{MISSING_REFERENCE_ID}/tags", json={"tags": []}
    )

    assert response.status_code == 404


def test_the_folders_are_listed(client: TestClient) -> None:
    """The tab reads the folder order from this route, and it is not read as a reference id."""
    response = client.get(f"/api/plans/{PLAN_ID}/references/folders")

    assert response.status_code == 200
    assert response.json()[0]["folder_name"] == "Light"


def test_a_folder_is_created_with_a_trimmed_name(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The service receives the name without the spaces around it."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/folders", json={"folder_name": "  Poses  "}
    )

    assert response.status_code == 200
    assert response.json()["folder_name"] == "Poses"
    assert fake_reference_service.added_folder_names == ["Poses"]


def test_a_blank_folder_name_is_a_422(client: TestClient) -> None:
    """A folder with no name would be an empty heading."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/folders", json={"folder_name": "   "}
    )

    assert response.status_code == 422


def test_a_folder_is_renamed_and_returned(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The folder heading renames with one PATCH."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/references/folders/{uuid4()}",
        json={"folder_name": "Hard light"},
    )

    assert response.status_code == 200
    assert response.json()["folder_name"] == "Hard light"
    assert fake_reference_service.renamed_folder_names == ["Hard light"]


def test_renaming_a_missing_folder_is_a_404(client: TestClient) -> None:
    """`PlanReferenceFolderNotFound` becomes a 404."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/references/folders/{MISSING_REFERENCE_ID}",
        json={"folder_name": "x"},
    )

    assert response.status_code == 404


def test_a_folder_is_deleted_with_an_empty_204(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """The response has no body, and the service got the id."""
    folder_id = uuid4()

    response = client.delete(f"/api/plans/{PLAN_ID}/references/folders/{folder_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert fake_reference_service.deleted_folder_ids == [folder_id]


def test_deleting_a_missing_folder_is_a_404(client: TestClient) -> None:
    """`PlanReferenceFolderNotFound` becomes a 404."""
    response = client.delete(
        f"/api/plans/{PLAN_ID}/references/folders/{MISSING_REFERENCE_ID}"
    )

    assert response.status_code == 404


def test_an_arrangement_is_sent_to_the_service_and_the_new_board_returned(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """A drag is one PUT with the folder order and the pictures of each group."""
    folder_id = uuid4()
    picture_id = uuid4()

    response = client.put(
        f"/api/plans/{PLAN_ID}/references/arrangement",
        json={
            "folder_ids": [str(folder_id)],
            "reference_groups": [
                {"plan_reference_folder_id": None, "plan_reference_ids": []},
                {
                    "plan_reference_folder_id": str(folder_id),
                    "plan_reference_ids": [str(picture_id)],
                },
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()[0]["caption"] == "moved"
    received_arrangement = fake_reference_service.received_arrangements[0]
    assert received_arrangement.folder_ids == [folder_id]
    assert received_arrangement.reference_groups[1].plan_reference_ids == [picture_id]


def test_an_arrangement_of_an_old_board_is_a_409(client: TestClient) -> None:
    """`PlanReferenceRejected` becomes a 409, and the tab reloads the board."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/references/arrangement",
        json={"folder_ids": [str(MISSING_REFERENCE_ID)], "reference_groups": []},
    )

    assert response.status_code == 409
