"""Checks the hero picture routes through FastAPI: upload, remove, and load the picture.

Fake services stand in for the real ones, so the tests run the real routes,
request validation, size limit, and error mapping with no database. A wrong
rule here would read a 12 MB upload whole, answer 500 for a text file, return
a plan that does not carry the new `custom_image_url`, or demand a header that
an `<img>` tag cannot send.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_custom_image_router import (
    plan_custom_image_router,
    plan_custom_image_service_from_app,
)
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.bin.uploaded_image import UnreadableImage
from backend.plan.plan_custom_image_service import (
    PlanCustomImageNotFound,
    PlanCustomImageService,
)
from backend.plan.plan_service import PlanService
from backend.schemas.models import Plan
from backend.schemas.plan_custom_image_models import PlanCustomImage
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.plan_service_support import build_stored_plan

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
NOW = datetime(year=2026, month=10, day=23, hour=12, tzinfo=UTC)


class FakeCustomImageRouteService:
    """Records uploads and removals and raises the errors the real service raises.

    Attributes:
        uploaded_files: The bytes of every accepted upload.
        removed_plan_ids: Every plan id a removal was asked for.
        has_picture: Whether the plan currently has a picture.
    """

    def __init__(self) -> None:
        """Start with a plan that has no picture and no recorded calls."""
        self.uploaded_files: list[bytes] = []
        self.removed_plan_ids: list[UUID] = []
        self.has_picture = False

    def store_custom_image(self, *, plan_id: UUID, uploaded_image_bytes: bytes) -> None:
        """Record the file, or raise the error for bytes that are not an image."""
        if uploaded_image_bytes == b"garbage":
            raise UnreadableImage
        self.uploaded_files.append(uploaded_image_bytes)
        self.has_picture = True

    def remove_custom_image(self, *, plan_id: UUID) -> None:
        """Record the removal."""
        self.removed_plan_ids.append(plan_id)
        self.has_picture = False

    def get_custom_image(self, *, plan_id: UUID) -> PlanCustomImage:
        """Return a tiny JPEG, or raise when the plan has no picture."""
        if not self.has_picture:
            raise PlanCustomImageNotFound
        return PlanCustomImage(
            plan_id=plan_id, image_bytes=b"\xff\xd8\xff\xd9", updated_at=NOW
        )


class PlanReadingService(OwnedPlanService):
    """Owns one plan and returns it, with the picture it should show, from `get_plan`."""

    def __init__(self, *, owned_plan_id: UUID, fake_service: FakeCustomImageRouteService):
        """Remember the picture state the fake service changes."""
        super().__init__(owned_plan_id=owned_plan_id)
        self._fake_service = fake_service

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the plan as the stored functions would have left it."""
        if self._fake_service.has_picture:
            return build_stored_plan(
                photo_display_mode="custom", custom_image_updated_at=NOW
            )
        return build_stored_plan(photo_display_mode="city")


@pytest.fixture(name="fake_service")
def fake_service_fixture() -> FakeCustomImageRouteService:
    """Return the fake service the client's routes call."""
    return FakeCustomImageRouteService()


def _build_app(*, fake_service: FakeCustomImageRouteService) -> FastAPI:
    """Build an app with the custom image router, the real error handlers, and fakes."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plan_custom_image_router, prefix="/api")
    app.dependency_overrides[plan_custom_image_service_from_app] = lambda: cast(
        PlanCustomImageService, fake_service
    )
    return app


@pytest.fixture(name="client")
def client_fixture(fake_service: FakeCustomImageRouteService) -> TestClient:
    """Return a client whose plan is owned by the caller."""
    app = _build_app(fake_service=fake_service)
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService,
        PlanReadingService(owned_plan_id=PLAN_ID, fake_service=fake_service),
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


@pytest.fixture(name="image_client")
def image_client_fixture(fake_service: FakeCustomImageRouteService) -> TestClient:
    """Return a client with no person or plan overrides, like a browser `<img>` request."""
    return TestClient(_build_app(fake_service=fake_service))


def test_an_upload_sends_the_bytes_to_the_service_and_returns_the_plan_with_its_url(
    client: TestClient, fake_service: FakeCustomImageRouteService
) -> None:
    """The multipart field `image` is the file, and the reply shows the custom picture."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/custom-image",
        files={"image": ("hero.png", b"picture bytes", "image/png")},
    )

    assert response.status_code == 200
    assert fake_service.uploaded_files == [b"picture bytes"]
    assert response.json()["photo_display_mode"] == "custom"
    assert response.json()["custom_image_url"] == (
        f"/api/plans/{PLAN_ID}/custom-image?v={int(NOW.timestamp() * 1000)}"
    )


def test_a_file_that_is_not_an_image_is_a_422(
    client: TestClient, fake_service: FakeCustomImageRouteService
) -> None:
    """The screen shows the shared sentence and nothing is stored."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/custom-image",
        files={"image": ("hero.png", b"garbage", "image/png")},
    )

    assert response.status_code == 422
    assert fake_service.uploaded_files == []


def test_a_file_over_the_size_limit_is_a_413(
    client: TestClient, fake_service: FakeCustomImageRouteService
) -> None:
    """The route refuses a big file before the service shrinks it."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/custom-image",
        files={"image": ("hero.png", b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/png")},
    )

    assert response.status_code == 413
    assert fake_service.uploaded_files == []


def test_an_upload_to_a_plan_of_someone_else_is_a_404(client: TestClient) -> None:
    """A plan the caller does not own is reported as missing."""
    response = client.put(
        f"/api/plans/{uuid4()}/custom-image",
        files={"image": ("hero.png", b"picture bytes", "image/png")},
    )

    assert response.status_code == 404


def test_removing_the_picture_returns_the_plan_without_a_url(
    client: TestClient, fake_service: FakeCustomImageRouteService
) -> None:
    """After a removal the plan shows the city photo again."""
    fake_service.has_picture = True

    response = client.delete(f"/api/plans/{PLAN_ID}/custom-image")

    assert response.status_code == 200
    assert fake_service.removed_plan_ids == [PLAN_ID]
    assert response.json()["custom_image_url"] is None
    assert response.json()["photo_display_mode"] == "city"


def test_the_picture_loads_without_a_person_header_and_is_cached_for_a_year(
    image_client: TestClient, fake_service: FakeCustomImageRouteService
) -> None:
    """An `<img>` tag cannot send `X-Person-Id`, so the image route must not ask for it."""
    fake_service.has_picture = True

    response = image_client.get(f"/api/plans/{PLAN_ID}/custom-image")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "max-age=31536000, immutable"
    assert response.content == b"\xff\xd8\xff\xd9"


def test_a_plan_with_no_picture_is_a_404_on_the_image_route(
    image_client: TestClient,
) -> None:
    """The browser gets a 404, not an empty image."""
    response = image_client.get(f"/api/plans/{PLAN_ID}/custom-image")

    assert response.status_code == 404
