"""Decide which of a person's lenses can mount on which of their camera bodies.

`find_camera_lens_fits` is the lens-fits-body rule. A lens fits a body when
the lens has the body's mount, or when an owned mount adapter joins the lens
mount to the body mount. `GearService.get_inventory` uses it so the Gear
screen can mark each lens as native, adapted, or incompatible for the body
the person selects, without the screen repeating the rule. It is a plain
function because it reads only its argument, so the caller imports it
instead of having it passed in.
"""

from backend.schemas.gear_models import (
    CameraLensFit,
    OwnedCamera,
    OwnedGear,
    OwnedLens,
    OwnedMountAdapter,
)


def find_camera_lens_fits(*, owned_gear: OwnedGear) -> list[CameraLensFit]:
    """Return one row for every owned body and owned lens that can be mounted together.

    Archived items are left out, because an archived item counts as not
    owned: an archived adapter does not make a lens fit, and an archived body
    has no lenses. Mounts are compared by `mount_id`, so two spellings of one
    mount cannot disagree.

    Args:
        owned_gear: Everything the person owns, archived items included.

    Returns:
        The fits, ordered by body and then by lens in the order `owned_gear`
        lists them.
    """
    active_cameras = [camera for camera in owned_gear.cameras if not camera.is_archived]
    active_lenses = [lens for lens in owned_gear.lenses if not lens.is_archived]
    active_mount_adapters = [
        mount_adapter
        for mount_adapter in owned_gear.mount_adapters
        if not mount_adapter.is_archived
    ]
    camera_lens_fits: list[CameraLensFit] = []
    for camera in active_cameras:
        for lens in active_lenses:
            camera_lens_fit = _find_fit_by_same_mount_or_joining_adapter(
                camera=camera,
                lens=lens,
                mount_adapters=active_mount_adapters,
            )
            if camera_lens_fit is not None:
                camera_lens_fits.append(camera_lens_fit)
    return camera_lens_fits


def _find_fit_by_same_mount_or_joining_adapter(
    *,
    camera: OwnedCamera,
    lens: OwnedLens,
    mount_adapters: list[OwnedMountAdapter],
) -> CameraLensFit | None:
    """Return how one lens fits one body, or None when it does not fit.

    A lens with the body's mount fits with no adapter, even when the person
    also owns an adapter that would work. Otherwise every adapter whose lens
    side is the lens mount and whose body side is the body mount is listed.
    An adapter only works in the direction it was built: an RF to EF adapter
    does not put an EF lens on an RF body.

    Args:
        camera: One body the person owns.
        lens: One lens the person owns.
        mount_adapters: The adapters the person owns that are not archived.
    """
    lens_has_camera_mount = lens.mount_id == camera.mount_id
    if lens_has_camera_mount:
        return CameraLensFit(camera_item_id=camera.item_id, lens_item_id=lens.item_id)
    joining_adapter_ids = [
        mount_adapter.item_id
        for mount_adapter in mount_adapters
        if mount_adapter.from_mount_id == lens.mount_id
        and mount_adapter.to_mount_id == camera.mount_id
    ]
    if not joining_adapter_ids:
        return None
    return CameraLensFit(
        camera_item_id=camera.item_id,
        lens_item_id=lens.item_id,
        mount_adapter_item_ids=joining_adapter_ids,
    )
