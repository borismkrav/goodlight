"""Checks the Pinterest routes through FastAPI: the search and saving a pin onto a plan's mood board.

Fake services stand in for Pinterest and the database, so the tests run the
real routes, request validation, and error mapping with no network. A wrong
rule here would let a body name any host for the server to download from, answer
500 when Pinterest is down, or store a pin without its page as the source.
"""

from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.pinterest_router import pinterest_router, pinterest_service_from_app
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_reference_router import (
    plan_reference_router,
    plan_reference_service_from_app,
)
from backend.pinterest.pinterest_service import PinterestService, PinterestUnavailable
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import PlanService
from backend.schemas.pinterest_models import PinterestPin, PinterestPinPage
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.test_plan_reference_routes import (
    PERSON_ID,
    PLAN_ID,
    FakePlanReferenceRouteService,
)

PIN_IMAGE_URL = "https://i.pinimg.com/originals/dc/5c/45/dc5c4524de2d43e8d52ee9c6c02d64b2.jpg"
PIN_PAGE_URL = "https://www.pinterest.com/pin/123/"


class FakePinterestService:
    """Returns one pin, a fixed picture, or the failure a test asks for."""

    def __init__(self) -> None:
        """Start working, with no recorded calls."""
        self.is_unavailable = False
        self.searches: list[tuple[str, int, int]] = []
        self.downloaded_image_urls: list[str] = []

    def search_pins(self, *, query: str, offset: int, pin_count: int) -> PinterestPinPage:
        """Record the search and return one pin, or raise when Pinterest is down."""
        if self.is_unavailable:
            raise PinterestUnavailable(detail="Pinterest could not be searched right now.")
        self.searches.append((query, offset, pin_count))
        pin = (
            PinterestPin(
                pin_id="1",
                thumbnail_url="https://i.pinimg.com/474x/a.jpg",
                image_url=PIN_IMAGE_URL,
                pin_url=PIN_PAGE_URL,
                alt_text="a woman in a field",
                width_px=471,
                height_px=836,
            )
        )
        return PinterestPinPage(pins=[pin], has_more=True)

    def download_pin_image(self, *, image_url: str) -> bytes:
        """Record the address and return fixed bytes, or raise when Pinterest is down."""
        if self.is_unavailable:
            raise PinterestUnavailable(detail="The picture could not be downloaded.")
        self.downloaded_image_urls.append(image_url)
        return b"picture bytes"


@pytest.fixture(name="fake_pinterest_service")
def fake_pinterest_service_fixture() -> FakePinterestService:
    """Return the fake Pinterest service the routes call."""
    return FakePinterestService()


@pytest.fixture(name="fake_reference_service")
def fake_reference_service_fixture() -> FakePlanReferenceRouteService:
    """Return the fake mood board service the save route calls."""
    return FakePlanReferenceRouteService()


@pytest.fixture(name="client")
def client_fixture(
    fake_pinterest_service: FakePinterestService,
    fake_reference_service: FakePlanReferenceRouteService,
) -> TestClient:
    """Return a client whose plan is owned by the caller."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=pinterest_router, prefix="/api")
    app.include_router(router=plan_reference_router, prefix="/api")
    app.dependency_overrides[pinterest_service_from_app] = lambda: cast(
        PinterestService, fake_pinterest_service
    )
    app.dependency_overrides[plan_reference_service_from_app] = lambda: cast(
        PlanReferenceService, fake_reference_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_a_search_asks_for_the_first_batch_by_default(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """With only the words given, the route asks for the first 48 pins."""
    response = client.get("/api/pinterest/pins", params={"query": "  golden hour  "})

    assert response.status_code == 200
    assert fake_pinterest_service.searches == [("golden hour", 0, 48)]
    assert response.json()["pins"][0]["image_url"] == PIN_IMAGE_URL
    assert response.json()["has_more"] is True


def test_the_next_batch_passes_the_offset_to_the_service(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """Scrolling to the bottom asks for the pins after the ones already shown."""
    client.get("/api/pinterest/pins", params={"query": "x", "offset": 96, "pin_count": 48})

    assert fake_pinterest_service.searches == [("x", 96, 48)]


def test_an_empty_search_is_a_422(client: TestClient) -> None:
    """A search with no words is refused before Pinterest is asked."""
    assert client.get("/api/pinterest/pins", params={"query": ""}).status_code == 422


def test_a_search_for_more_than_the_limit_is_a_422(client: TestClient) -> None:
    """The count is capped so one request cannot ask Pinterest for hundreds of pins."""
    response = client.get("/api/pinterest/pins", params={"query": "x", "pin_count": 500})

    assert response.status_code == 422


def test_an_offset_beyond_the_limit_is_a_422(client: TestClient) -> None:
    """The offset is capped so a request cannot make the server read thousands of results to skip them."""
    assert client.get("/api/pinterest/pins", params={"query": "x", "offset": 100000}).status_code == 422


def test_pinterest_being_down_is_a_502_with_the_reason(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """The panel shows the sentence instead of a generic error."""
    fake_pinterest_service.is_unavailable = True

    response = client.get("/api/pinterest/pins", params={"query": "x"})

    assert response.status_code == 502
    assert response.json() == {"detail": "Pinterest could not be searched right now."}


def test_saving_a_pin_stores_the_picture_with_its_caption_and_source(
    client: TestClient,
    fake_pinterest_service: FakePinterestService,
    fake_reference_service: FakePlanReferenceRouteService,
) -> None:
    """The server downloads the picture and stores it with the pin's words and page."""
    folder_id = UUID(int=5)

    response = client.post(
        f"/api/plans/{PLAN_ID}/references/pinterest",
        json={
            "image_url": PIN_IMAGE_URL,
            "pin_url": PIN_PAGE_URL,
            "alt_text": "a woman in a field",
            "plan_reference_folder_id": str(folder_id),
        },
    )

    assert response.status_code == 200
    assert fake_pinterest_service.downloaded_image_urls == [PIN_IMAGE_URL]
    assert fake_reference_service.uploaded_files == [(b"picture bytes", "a woman in a field")]
    assert fake_reference_service.uploaded_file_names == ["dc5c4524de2d43e8d52ee9c6c02d64b2.jpg"]
    assert fake_reference_service.upload_folder_ids == [folder_id]
    assert fake_reference_service.uploaded_source_urls == [PIN_PAGE_URL]
    assert response.json()["source_url"] == PIN_PAGE_URL


def test_a_long_description_is_cut_to_the_caption_limit(
    client: TestClient, fake_reference_service: FakePlanReferenceRouteService
) -> None:
    """Pinterest descriptions can be long, and a caption is at most 300 characters."""
    client.post(
        f"/api/plans/{PLAN_ID}/references/pinterest",
        json={"image_url": PIN_IMAGE_URL, "pin_url": PIN_PAGE_URL, "alt_text": "a" * 900},
    )

    assert len(fake_reference_service.uploaded_files[0][1]) == 300


def test_saving_a_picture_from_another_host_is_a_422_and_downloads_nothing(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """The server never downloads from an address the browser made up."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/references/pinterest",
        json={"image_url": "https://example.com/a.jpg", "pin_url": PIN_PAGE_URL},
    )

    assert response.status_code == 422
    assert fake_pinterest_service.downloaded_image_urls == []


def test_a_failed_download_is_a_502_and_stores_nothing(
    client: TestClient,
    fake_pinterest_service: FakePinterestService,
    fake_reference_service: FakePlanReferenceRouteService,
) -> None:
    """When Pinterest does not send the picture, the board is unchanged."""
    fake_pinterest_service.is_unavailable = True

    response = client.post(
        f"/api/plans/{PLAN_ID}/references/pinterest",
        json={"image_url": PIN_IMAGE_URL, "pin_url": PIN_PAGE_URL},
    )

    assert response.status_code == 502
    assert fake_reference_service.uploaded_files == []


def test_the_image_route_sends_the_picture_as_a_download(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """The picture comes back as an attachment named after Pinterest's file, so the browser saves it."""
    response = client.get("/api/pinterest/image", params={"image_url": PIN_IMAGE_URL})

    assert response.status_code == 200
    assert response.content == b"picture bytes"
    assert response.headers["content-type"] == "image/jpeg"
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="dc5c4524de2d43e8d52ee9c6c02d64b2.jpg"'
    )
    assert fake_pinterest_service.downloaded_image_urls == [PIN_IMAGE_URL]


def test_the_image_route_refuses_an_address_off_pinterests_picture_host(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """Another host is a 422 and nothing is downloaded, so the route cannot fetch any site."""
    response = client.get("/api/pinterest/image", params={"image_url": "https://example.com/a.jpg"})

    assert response.status_code == 422
    assert fake_pinterest_service.downloaded_image_urls == []


def test_the_image_route_answers_502_when_the_download_fails(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """A failed download is the sentence the panel shows, with status 502."""
    fake_pinterest_service.is_unavailable = True

    response = client.get("/api/pinterest/image", params={"image_url": PIN_IMAGE_URL})

    assert response.status_code == 502
    assert response.json() == {"detail": "The picture could not be downloaded."}
