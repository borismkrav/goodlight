"""Checks the lens-fits-body rule in `find_camera_lens_fits`.

The Gear screen marks each lens as native, adapted, or incompatible for the
body the person selects, from these rows. A wrong answer would tell a person
a lens fits a body it cannot go on, or hide a lens they can shoot with.
"""

from uuid import UUID, uuid4

from backend.schemas.gear_models import (
    OwnedCamera,
    OwnedGear,
    OwnedLens,
    OwnedMountAdapter,
)
from backend.user.gear_compatibility import find_camera_lens_fits

SONY_E_MOUNT_ID = uuid4()
CANON_EF_MOUNT_ID = uuid4()
FUJIFILM_X_MOUNT_ID = uuid4()


def _camera(*, mount_id: UUID, is_archived: bool = False) -> OwnedCamera:
    """Build an owned camera body on one mount."""
    return OwnedCamera(
        item_id=uuid4(),
        maker="Sony",
        model="A7 IV",
        mount_id=mount_id,
        mount_name="Sony E",
        crop_factor=1,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=False,
        is_archived=is_archived,
    )


def _lens(*, mount_id: UUID, is_archived: bool = False) -> OwnedLens:
    """Build an owned 50mm f/1.4 lens on one mount."""
    return OwnedLens(
        item_id=uuid4(),
        maker="Sigma",
        model="50mm f/1.4",
        mount_id=mount_id,
        mount_name="Lens mount",
        focal_length_min_mm=50,
        focal_length_max_mm=50,
        max_aperture=1.4,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=False,
        is_archived=is_archived,
    )


def _adapter(
    *, from_mount_id: UUID, to_mount_id: UUID, is_archived: bool = False
) -> OwnedMountAdapter:
    """Build an owned adapter from a lens mount to a body mount."""
    return OwnedMountAdapter(
        item_id=uuid4(),
        maker="Sigma",
        model="MC-11",
        from_mount_id=from_mount_id,
        from_mount_name="Lens side",
        to_mount_id=to_mount_id,
        to_mount_name="Body side",
        record_status="pending",
        record_source="user_submitted",
        quantity=1,
        is_default=False,
        is_archived=is_archived,
    )


def test_lens_with_the_body_mount_fits_with_no_adapter() -> None:
    """A Sony E lens on a Sony E body fits directly, even when an adapter is also owned."""
    sony_body = _camera(mount_id=SONY_E_MOUNT_ID)
    sony_lens = _lens(mount_id=SONY_E_MOUNT_ID)
    unused_adapter = _adapter(from_mount_id=CANON_EF_MOUNT_ID, to_mount_id=SONY_E_MOUNT_ID)

    camera_lens_fits = find_camera_lens_fits(
        owned_gear=OwnedGear(
            cameras=[sony_body], lenses=[sony_lens], mount_adapters=[unused_adapter]
        )
    )

    assert len(camera_lens_fits) == 1
    assert camera_lens_fits[0].camera_item_id == sony_body.item_id
    assert camera_lens_fits[0].lens_item_id == sony_lens.item_id
    assert camera_lens_fits[0].mount_adapter_item_ids == []


def test_lens_fits_through_an_adapter_and_the_adapter_is_named() -> None:
    """A Canon EF lens fits a Sony E body through an EF to E adapter, so the screen can say "via MC-11"."""
    sony_body = _camera(mount_id=SONY_E_MOUNT_ID)
    canon_lens = _lens(mount_id=CANON_EF_MOUNT_ID)
    ef_to_e_adapter = _adapter(from_mount_id=CANON_EF_MOUNT_ID, to_mount_id=SONY_E_MOUNT_ID)

    camera_lens_fits = find_camera_lens_fits(
        owned_gear=OwnedGear(
            cameras=[sony_body], lenses=[canon_lens], mount_adapters=[ef_to_e_adapter]
        )
    )

    assert len(camera_lens_fits) == 1
    assert camera_lens_fits[0].mount_adapter_item_ids == [ef_to_e_adapter.item_id]


def test_adapter_does_not_work_in_reverse() -> None:
    """An E to EF adapter does not put a Canon EF lens on a Sony E body."""
    reversed_adapter = _adapter(from_mount_id=SONY_E_MOUNT_ID, to_mount_id=CANON_EF_MOUNT_ID)

    camera_lens_fits = find_camera_lens_fits(
        owned_gear=OwnedGear(
            cameras=[_camera(mount_id=SONY_E_MOUNT_ID)],
            lenses=[_lens(mount_id=CANON_EF_MOUNT_ID)],
            mount_adapters=[reversed_adapter],
        )
    )

    assert camera_lens_fits == []


def test_each_body_gets_only_the_lenses_that_fit_it() -> None:
    """A Fujifilm X lens fits the X body and not the Sony body."""
    sony_body = _camera(mount_id=SONY_E_MOUNT_ID)
    fujifilm_body = _camera(mount_id=FUJIFILM_X_MOUNT_ID)
    fujifilm_lens = _lens(mount_id=FUJIFILM_X_MOUNT_ID)

    camera_lens_fits = find_camera_lens_fits(
        owned_gear=OwnedGear(cameras=[sony_body, fujifilm_body], lenses=[fujifilm_lens])
    )

    assert [fit.camera_item_id for fit in camera_lens_fits] == [fujifilm_body.item_id]


def test_archived_gear_is_treated_as_not_owned() -> None:
    """An archived body has no fits, and an archived adapter makes no lens fit."""
    archived_body = _camera(mount_id=SONY_E_MOUNT_ID, is_archived=True)
    active_body = _camera(mount_id=SONY_E_MOUNT_ID)
    archived_lens = _lens(mount_id=SONY_E_MOUNT_ID, is_archived=True)
    canon_lens = _lens(mount_id=CANON_EF_MOUNT_ID)
    archived_adapter = _adapter(
        from_mount_id=CANON_EF_MOUNT_ID, to_mount_id=SONY_E_MOUNT_ID, is_archived=True
    )

    camera_lens_fits = find_camera_lens_fits(
        owned_gear=OwnedGear(
            cameras=[archived_body, active_body],
            lenses=[archived_lens, canon_lens],
            mount_adapters=[archived_adapter],
        )
    )

    assert camera_lens_fits == []
