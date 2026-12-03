"""Checks the Shots tab's routes through FastAPI: list, add, edit, status, capture status, setups (add, edit, duplicate, delete), drag, and pictures.

A fake `ShotService` stands in for the real one and a fake plan service
approves the plan, so the tests run the real routes, request validation, and
the 404 and 409 mapping with no database. A wrong rule here would show another
person's shots, accept a blank title, let a huge file reach the image decoder,
answer 500 where the screen needs a 404 or a 409 it can show, or let the
`/setups`, `/locations`, and `/arrangement` paths be read as a shot id.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.api.person_dependencies import person_id_from_header
from backend.api.pinterest_router import pinterest_service_from_app
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.shot_router import shot_router, shot_service_from_app
from backend.bin.uploaded_image import UnreadableImage
from backend.pinterest.pinterest_service import PinterestService
from backend.plan.plan_service import PlanService
from backend.plan.shot_service import (
    ShotLocationNotFound,
    ShotNotFound,
    ShotRejected,
    ShotService,
    ShotSetupNotFound,
)
from backend.schemas.shot_models import (
    NewShot,
    NewShotLocation,
    NewShotSetup,
    Shot,
    ShotArrangement,
    ShotCaptureStatus,
    ShotList,
    ShotLocation,
    ShotLocationUpdate,
    ShotReferenceImage,
    ShotSetup,
    ShotSetupUpdate,
    ShotStatus,
    ShotUpdate,
)
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.shot_service_fake import build_shot_row
from tests.unit.test_pinterest_routes import PIN_IMAGE_URL, FakePinterestService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
MISSING_ID = UUID(int=0)
NOW = datetime(year=2026, month=10, day=19, tzinfo=UTC)
NOT_AN_IMAGE_BYTES = b"not an image"
STORED_PICTURE_BYTES = b"\xff\xd8\xff stored jpeg"


def _location(*, location_name: str = "Rooftop") -> ShotLocation:
    """Return one stored location row."""
    return ShotLocation(
        shot_location_id=uuid4(),
        plan_id=PLAN_ID,
        sequence=1,
        location_name=location_name,
        created_at=NOW,
    )


def _setup(*, setup_name: str = "Natural light") -> ShotSetup:
    """Return one stored setup row."""
    return ShotSetup(
        shot_setup_id=uuid4(),
        plan_id=PLAN_ID,
        shot_location_id=None,
        sequence=1,
        setup_name=setup_name,
        created_at=NOW,
    )


class FakeShotRouteService:
    """Returns one row and raises the errors the real service raises."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.added_shots: list[NewShot] = []
        self.updates: list[ShotUpdate] = []
        self.added_setups: list[NewShotSetup] = []
        self.setup_updates: list[ShotSetupUpdate] = []
        self.deleted_setup_ids: list[UUID] = []
        self.duplicated_setup_ids: list[UUID] = []
        self.added_locations: list[NewShotLocation] = []
        self.location_updates: list[ShotLocationUpdate] = []
        self.deleted_location_ids: list[UUID] = []
        self.arrangements: list[ShotArrangement] = []
        self.uploaded_images: list[bytes] = []

    def list_shot_list(self, *, plan_id: UUID) -> ShotList:
        """Return one setup and one shot."""
        return ShotList(
            locations=[_location()],
            setups=[_setup()],
            shots=[build_shot_row(plan_id=PLAN_ID)],
        )

    def add_shot(self, *, plan_id: UUID, new_shot: NewShot) -> Shot:
        """Record the shot, or refuse one titled `Needs kit`."""
        if new_shot.title == "Needs kit":
            raise ShotRejected(detail="That kit item is not on this plan.")
        self.added_shots.append(new_shot)
        return build_shot_row(plan_id=PLAN_ID, title=new_shot.title)

    def update_shot(self, *, plan_id: UUID, shot_id: UUID, shot_update: ShotUpdate) -> Shot:
        """Record the edit, or raise for the id of a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        self.updates.append(shot_update)
        return build_shot_row(plan_id=PLAN_ID)

    def set_shot_status(self, *, plan_id: UUID, shot_id: UUID, shot_status: ShotStatus) -> Shot:
        """Return the row with the status, or raise for the id of a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        return build_shot_row(plan_id=PLAN_ID, shot_status=shot_status)

    def duplicate_shot(self, *, plan_id: UUID, shot_id: UUID) -> Shot:
        """Return a new row, or raise for the id of a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        return build_shot_row(plan_id=PLAN_ID)

    def set_capture_status(
        self, *, plan_id: UUID, shot_id: UUID, capture_status: ShotCaptureStatus
    ) -> Shot:
        """Return the row with the capture status set."""
        return build_shot_row(plan_id=PLAN_ID, capture_status=capture_status)

    def add_shot_location(
        self, *, plan_id: UUID, new_shot_location: NewShotLocation
    ) -> ShotLocation:
        """Record the location and return a row with its name."""
        self.added_locations.append(new_shot_location)
        return _location(location_name=new_shot_location.location_name)

    def update_shot_location(
        self,
        *,
        plan_id: UUID,
        shot_location_id: UUID,
        shot_location_update: ShotLocationUpdate,
    ) -> ShotLocation:
        """Record the rename, or raise for the id of a missing location."""
        if shot_location_id == MISSING_ID:
            raise ShotLocationNotFound
        self.location_updates.append(shot_location_update)
        return _location(location_name=shot_location_update.location_name)

    def delete_shot_location(self, *, plan_id: UUID, shot_location_id: UUID) -> None:
        """Record the deletion, or raise for the id of a missing location."""
        if shot_location_id == MISSING_ID:
            raise ShotLocationNotFound
        self.deleted_location_ids.append(shot_location_id)

    def add_shot_setup(self, *, plan_id: UUID, new_shot_setup: NewShotSetup) -> ShotSetup:
        """Record the setup and return a row with its name."""
        self.added_setups.append(new_shot_setup)
        return _setup(setup_name=new_shot_setup.setup_name)

    def update_shot_setup(
        self, *, plan_id: UUID, shot_setup_id: UUID, shot_setup_update: ShotSetupUpdate
    ) -> ShotSetup:
        """Record the edit, or raise for the id of a missing setup."""
        if shot_setup_id == MISSING_ID:
            raise ShotSetupNotFound
        self.setup_updates.append(shot_setup_update)
        return _setup()

    def duplicate_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> ShotSetup:
        """Record the copy and return a row, or raise for the id of a missing setup."""
        if shot_setup_id == MISSING_ID:
            raise ShotSetupNotFound
        self.duplicated_setup_ids.append(shot_setup_id)
        return _setup()

    def delete_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> None:
        """Record the deletion, or raise for the id of a missing setup."""
        if shot_setup_id == MISSING_ID:
            raise ShotSetupNotFound
        self.deleted_setup_ids.append(shot_setup_id)

    def arrange_shots(self, *, plan_id: UUID, shot_arrangement: ShotArrangement) -> ShotList:
        """Record the arrangement, or refuse one with no groups as an out-of-date list."""
        if not shot_arrangement.shot_groups:
            raise ShotRejected(detail="The shot list changed. Reload it, then move the shot again.")
        self.arrangements.append(shot_arrangement)
        return ShotList(
            locations=[_location()],
            setups=[_setup()],
            shots=[build_shot_row(plan_id=PLAN_ID)],
        )

    def set_reference_image(
        self, *, plan_id: UUID, shot_id: UUID, uploaded_image_bytes: bytes
    ) -> Shot:
        """Record the file, or refuse the bytes `NOT_AN_IMAGE_BYTES` and a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        if uploaded_image_bytes == NOT_AN_IMAGE_BYTES:
            raise UnreadableImage
        self.uploaded_images.append(uploaded_image_bytes)
        return build_shot_row(plan_id=PLAN_ID, shot_id=shot_id, reference_image_updated_at=NOW)

    def remove_reference_image(self, *, plan_id: UUID, shot_id: UUID) -> Shot:
        """Return the shot with no picture, or raise for the id of a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        return build_shot_row(plan_id=PLAN_ID, shot_id=shot_id)

    def get_reference_image(self, *, plan_id: UUID, shot_id: UUID) -> ShotReferenceImage:
        """Return the stored picture, or raise for the id of a missing shot."""
        if shot_id == MISSING_ID:
            raise ShotNotFound
        return ShotReferenceImage(
            shot_id=shot_id, image_bytes=STORED_PICTURE_BYTES, updated_at=NOW
        )


@pytest.fixture(name="fake_shot_service")
def fake_shot_service_fixture() -> FakeShotRouteService:
    """Return the fake service the client's routes call."""
    return FakeShotRouteService()


@pytest.fixture(name="fake_pinterest_service")
def fake_pinterest_service_fixture() -> FakePinterestService:
    """Return the fake Pinterest service the pin-picture route downloads from."""
    return FakePinterestService()


@pytest.fixture(name="client")
def client_fixture(
    fake_shot_service: FakeShotRouteService, fake_pinterest_service: FakePinterestService
) -> TestClient:
    """Return a client for an app with only the shot router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=shot_router, prefix="/api")
    app.dependency_overrides[shot_service_from_app] = lambda: cast(ShotService, fake_shot_service)
    app.dependency_overrides[pinterest_service_from_app] = lambda: cast(
        PinterestService, fake_pinterest_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_the_shot_list_is_returned_with_its_setups(client: TestClient) -> None:
    """The tab reads the plan's setups and shots from one GET."""
    response = client.get(f"/api/plans/{PLAN_ID}/shots")

    assert response.status_code == 200
    assert [setup["setup_name"] for setup in response.json()["setups"]] == ["Natural light"]
    assert [shot["title"] for shot in response.json()["shots"]] == ["Skyline"]


def test_a_shot_without_a_picture_has_no_image_address_and_a_shot_with_one_does(
    client: TestClient,
) -> None:
    """The card shows the placeholder or loads the address, depending on this one field."""
    list_response = client.get(f"/api/plans/{PLAN_ID}/shots")
    shot_id = uuid4()
    upload_response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{shot_id}/reference-image",
        files={"image": ("pier.png", b"picture bytes", "image/png")},
    )

    assert list_response.json()["shots"][0]["reference_image_url"] is None
    assert upload_response.json()["reference_image_url"].startswith(
        f"/api/plans/{PLAN_ID}/shots/{shot_id}/reference-image?v="
    )


def test_a_plan_of_someone_else_is_a_404(client: TestClient) -> None:
    """The shots of a plan the caller does not own are reported as missing."""
    response = client.get(f"/api/plans/{uuid4()}/shots")

    assert response.status_code == 404


def test_adding_a_shot_sends_the_title_setup_type_and_creative_fields_to_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The body's fields reach the service as a `NewShot`, with notes but no clock time or length."""
    shot_setup_id = uuid4()

    response = client.post(
        f"/api/plans/{PLAN_ID}/shots",
        json={
            "title": "  Skyline from the pier  ",
            "pose": "  Hands in pockets  ",
            "lighting": "Backlit",
            "shot_type": "wide",
            "shot_setup_id": str(shot_setup_id),
        },
    )

    assert response.status_code == 200
    added_shot = fake_shot_service.added_shots[0]
    assert added_shot.title == "Skyline from the pier"
    assert added_shot.pose == "Hands in pockets"
    assert added_shot.lighting == "Backlit"
    assert added_shot.shot_type == "wide"
    assert added_shot.shot_setup_id == shot_setup_id


def test_a_blank_title_is_a_422(client: TestClient) -> None:
    """The model rejects it before the service runs."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots", json={"title": "   "})

    assert response.status_code == 422


def test_a_blank_pose_is_a_422(client: TestClient) -> None:
    """A blank note never reaches the database check."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots", json={"title": "Skyline", "pose": "   "}
    )

    assert response.status_code == 422


def test_a_shot_comes_back_with_its_creative_fields_and_no_scheduled_time(
    client: TestClient,
) -> None:
    """The Shots tab reads the pose, lighting, and capture time, and no start, end, or length."""
    response = client.get(f"/api/plans/{PLAN_ID}/shots")

    shot_json = response.json()["shots"][0]
    assert "estimated_duration_minutes" not in shot_json
    assert "pose" in shot_json
    assert "lighting" in shot_json
    assert "captured_at" in shot_json
    assert "shot_time" not in shot_json


def test_an_unknown_shot_type_is_a_422(client: TestClient) -> None:
    """Only the six preset framings are accepted."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots", json={"title": "Skyline", "shot_type": "panorama"}
    )

    assert response.status_code == 422


def test_a_kit_item_of_another_plan_is_a_409_with_the_reason(client: TestClient) -> None:
    """The screen shows the service's sentence."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots", json={"title": "Needs kit"})

    assert response.status_code == 409
    assert response.json() == {"detail": "That kit item is not on this plan."}


def test_an_edit_that_sends_null_reaches_the_service_as_a_set_field(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """A null pose means "no pose", and the service can tell it from "not sent"."""
    response = client.patch(f"/api/plans/{PLAN_ID}/shots/{uuid4()}", json={"pose": None})

    assert response.status_code == 200
    assert fake_shot_service.updates[0].model_fields_set == {"pose"}


def test_an_edit_of_a_missing_shot_is_a_404(client: TestClient) -> None:
    """`ShotNotFound` becomes a 404."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shots/{MISSING_ID}", json={"title": "New"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "shot not found"}


def test_a_status_change_returns_the_row(client: TestClient) -> None:
    """Accept and Remove both post a status and get the changed row back."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/status", json={"shot_status": "removed"}
    )

    assert response.status_code == 200
    assert response.json()["shot_status"] == "removed"


def test_a_capture_status_change_returns_the_row_with_the_status_set(client: TestClient) -> None:
    """The status chip posts the new value and redraws from the reply."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/capture-status",
        json={"capture_status": "captured"},
    )

    assert response.status_code == 200
    assert response.json()["capture_status"] == "captured"


def test_duplicating_a_shot_returns_the_copy(client: TestClient) -> None:
    """The menu's Duplicate posts with no body and gets the new row back."""
    original_shot_id = uuid4()

    response = client.post(f"/api/plans/{PLAN_ID}/shots/{original_shot_id}/duplicate")

    assert response.status_code == 200
    assert response.json()["shot_id"] != str(original_shot_id)


def test_duplicating_a_missing_shot_is_a_404(client: TestClient) -> None:
    """A suggestion, a removed shot, or a shot of another plan is not copied."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots/{MISSING_ID}/duplicate")

    assert response.status_code == 404


def test_an_unknown_capture_status_is_a_422(client: TestClient) -> None:
    """Only planned, captured, and skipped are accepted."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/capture-status", json={"capture_status": "done"}
    )

    assert response.status_code == 422


def test_adding_a_setup_sends_the_name_and_location_to_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The setups path is not read as a shot id, and the body reaches the service."""
    shot_location_id = uuid4()

    response = client.post(
        f"/api/plans/{PLAN_ID}/shots/setups",
        json={"setup_name": " Backlit sunset ", "shot_location_id": str(shot_location_id)},
    )

    assert response.status_code == 200
    assert fake_shot_service.added_setups[0].setup_name == "Backlit sunset"
    assert fake_shot_service.added_setups[0].shot_location_id == shot_location_id


def test_a_blank_setup_name_is_a_422(client: TestClient) -> None:
    """The model rejects it before the service runs."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots/setups", json={"setup_name": "  "})

    assert response.status_code == 422


def test_a_setup_edit_that_sends_a_null_location_reaches_the_service_as_a_set_field(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """Null takes the setup out of its location, and the service can tell it from "not sent"."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shots/setups/{uuid4()}", json={"shot_location_id": None}
    )

    assert response.status_code == 200
    assert fake_shot_service.setup_updates[0].model_fields_set == {"shot_location_id"}


def test_adding_a_location_sends_the_name_to_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The locations path is not read as a shot id, and the name is trimmed."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/shots/locations", json={"location_name": " Harbor steps "}
    )

    assert response.status_code == 200
    assert fake_shot_service.added_locations[0].location_name == "Harbor steps"
    assert response.json()["location_name"] == "Harbor steps"


def test_a_blank_location_name_is_a_422(client: TestClient) -> None:
    """The model rejects it before the service runs."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots/locations", json={"location_name": "  "})

    assert response.status_code == 422


def test_renaming_a_location_sends_the_new_name_to_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The rename body reaches the service."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shots/locations/{uuid4()}", json={"location_name": "Roof deck"}
    )

    assert response.status_code == 200
    assert fake_shot_service.location_updates[0].location_name == "Roof deck"


def test_a_rename_of_a_missing_location_is_a_404(client: TestClient) -> None:
    """`ShotLocationNotFound` becomes a 404 with its own sentence."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shots/locations/{MISSING_ID}", json={"location_name": "New"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "shot location not found"}


def test_deleting_a_location_answers_204_with_no_body(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The screen reloads the list, so the reply carries nothing."""
    shot_location_id = uuid4()

    response = client.delete(f"/api/plans/{PLAN_ID}/shots/locations/{shot_location_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert fake_shot_service.deleted_location_ids == [shot_location_id]


def test_deleting_a_missing_location_is_a_404(client: TestClient) -> None:
    """A location of another plan is reported as missing."""
    response = client.delete(f"/api/plans/{PLAN_ID}/shots/locations/{MISSING_ID}")

    assert response.status_code == 404


def test_an_edit_of_a_missing_setup_is_a_404(client: TestClient) -> None:
    """`ShotSetupNotFound` becomes a 404 with its own sentence."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shots/setups/{MISSING_ID}", json={"setup_name": "New"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "shot setup not found"}


def test_duplicating_a_setup_reaches_the_service_and_returns_the_copy(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The duplicate path under `/setups` is not read as a shot id, and the copy comes back."""
    shot_setup_id = uuid4()

    response = client.post(f"/api/plans/{PLAN_ID}/shots/setups/{shot_setup_id}/duplicate")

    assert response.status_code == 200
    assert response.json()["setup_name"] == "Natural light"
    assert fake_shot_service.duplicated_setup_ids == [shot_setup_id]


def test_duplicating_a_missing_setup_is_a_404(client: TestClient) -> None:
    """A setup of another plan, or one already deleted in another tab, is reported as missing."""
    response = client.post(f"/api/plans/{PLAN_ID}/shots/setups/{MISSING_ID}/duplicate")

    assert response.status_code == 404


def test_deleting_a_setup_answers_204_with_no_body(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The screen reloads the list, so the reply carries nothing."""
    shot_setup_id = uuid4()

    response = client.delete(f"/api/plans/{PLAN_ID}/shots/setups/{shot_setup_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert fake_shot_service.deleted_setup_ids == [shot_setup_id]


def test_deleting_a_missing_setup_is_a_404(client: TestClient) -> None:
    """A setup of another plan, or one already deleted in another tab, is reported as missing."""
    response = client.delete(f"/api/plans/{PLAN_ID}/shots/setups/{MISSING_ID}")

    assert response.status_code == 404


def test_the_arrangement_route_is_not_captured_by_the_shot_id_route(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """`PUT /arrangement` reaches `arrange_shots`, and the new list comes back."""
    setup_id = uuid4()
    shot_id = uuid4()

    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/arrangement",
        json={
            "location_groups": [{"shot_location_id": None, "setup_ids": [str(setup_id)]}],
            "shot_groups": [
                {"shot_setup_id": str(setup_id), "shot_ids": [str(shot_id)]},
                {"shot_setup_id": None, "shot_ids": []},
            ],
        },
    )

    assert response.status_code == 200
    arrangement = fake_shot_service.arrangements[0]
    assert arrangement.location_groups[0].setup_ids == [setup_id]
    assert [group.shot_setup_id for group in arrangement.shot_groups] == [setup_id, None]
    assert arrangement.shot_groups[0].shot_ids == [shot_id]
    assert [setup["setup_name"] for setup in response.json()["setups"]] == ["Natural light"]


def test_an_out_of_date_arrangement_is_a_409(client: TestClient) -> None:
    """The screen loads the list again when the service refuses its order."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/arrangement", json={"location_groups": [], "shot_groups": []}
    )

    assert response.status_code == 409


def test_a_picture_upload_reaches_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The `image` field of the form is read and handed over."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image",
        files={"image": ("pier.png", b"picture bytes", "image/png")},
    )

    assert response.status_code == 200
    assert fake_shot_service.uploaded_images == [b"picture bytes"]


def test_an_upload_over_the_size_limit_is_a_413_and_never_reaches_the_service(
    client: TestClient, fake_shot_service: FakeShotRouteService
) -> None:
    """The route refuses a huge file without handing it to Pillow."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image",
        files={"image": ("big.png", b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/png")},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "The picture is larger than 25 MB."}
    assert fake_shot_service.uploaded_images == []


def test_an_upload_that_is_not_an_image_is_a_422(client: TestClient) -> None:
    """A text file renamed to .png answers with a sentence, not a 500."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image",
        files={"image": ("notes.png", NOT_AN_IMAGE_BYTES, "image/png")},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "That file is not an image the app can read."}


def test_an_upload_for_a_missing_shot_is_a_404(client: TestClient) -> None:
    """`ShotNotFound` becomes a 404."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{MISSING_ID}/reference-image",
        files={"image": ("pier.png", b"picture bytes", "image/png")},
    )

    assert response.status_code == 404


def test_a_pin_picture_is_downloaded_and_stored_like_an_upload(
    client: TestClient,
    fake_shot_service: FakeShotRouteService,
    fake_pinterest_service: FakePinterestService,
) -> None:
    """The server downloads the pin's picture and hands the bytes to the shot."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image/pinterest",
        json={"image_url": PIN_IMAGE_URL},
    )

    assert response.status_code == 200
    assert fake_pinterest_service.downloaded_image_urls == [PIN_IMAGE_URL]
    assert fake_shot_service.uploaded_images == [b"picture bytes"]
    assert response.json()["reference_image_url"] is not None


def test_a_pin_picture_address_off_pinterests_host_is_a_422_and_downloads_nothing(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """A body that names another host is refused before the server fetches anything."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image/pinterest",
        json={"image_url": "https://example.com/picture.jpg"},
    )

    assert response.status_code == 422
    assert fake_pinterest_service.downloaded_image_urls == []


def test_a_pin_picture_that_cannot_be_downloaded_is_a_502(
    client: TestClient, fake_pinterest_service: FakePinterestService
) -> None:
    """Pinterest being down answers with the sentence the screen shows."""
    fake_pinterest_service.is_unavailable = True

    response = client.put(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image/pinterest",
        json={"image_url": PIN_IMAGE_URL},
    )

    assert response.status_code == 502


def test_removing_a_picture_returns_the_shot_without_an_image_address(client: TestClient) -> None:
    """The card goes back to the placeholder from the reply."""
    response = client.delete(f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image")

    assert response.status_code == 200
    assert response.json()["reference_image_url"] is None


def test_the_picture_is_sent_as_an_image_the_browser_may_cache(client: TestClient) -> None:
    """The `<img>` tag loads JPEG bytes, not JSON, and keeps them for a year."""
    response = client.get(f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "max-age=31536000, immutable"
    assert response.content == STORED_PICTURE_BYTES


def test_the_picture_route_needs_no_person_header(
    fake_shot_service: FakeShotRouteService,
) -> None:
    """An `<img>` tag cannot send `X-Person-Id`, so this one route is open to a plain request."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=shot_router, prefix="/api")
    app.dependency_overrides[shot_service_from_app] = lambda: cast(ShotService, fake_shot_service)
    client_without_person_header = TestClient(app)

    response = client_without_person_header.get(
        f"/api/plans/{PLAN_ID}/shots/{uuid4()}/reference-image"
    )

    assert response.status_code == 200


def test_the_picture_of_a_missing_shot_is_a_404(client: TestClient) -> None:
    """A shot of another plan, or one with no picture, shows the placeholder instead."""
    response = client.get(f"/api/plans/{PLAN_ID}/shots/{MISSING_ID}/reference-image")

    assert response.status_code == 404
