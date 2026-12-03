"""Shared rules for routes that accept an uploaded picture and serve it back.

Five features store a picture a person uploads: the profile photo
(`person_router.py`), a contact's avatar (`participant_router.py`), a mood
board reference (`plan_reference_router.py`), a shot's reference image
(`shot_router.py`), and a plan's hero picture
(`plan_custom_image_router.py`). They all need the same size
limit, the same way of reading the file without loading a huge one into
memory, the same sentences for a file that is not an image and for a picture
with too many pixels (sent by the `UnreadableImage` and
`ImageHasTooManyPixels` handlers in `plan_error_handlers.py`), and the same cache
header on the image they send back (`build_immutable_image_response`). Keeping those here means a change to the
limit is made once, and the five routes and the browser's check in
`frontend/src/api/imageUploadLimits.ts` stay in step.
"""

from fastapi import HTTPException, Response, UploadFile

from backend.bin.uploaded_image import MAXIMUM_DECODED_MEGAPIXELS

# The largest upload a route accepts. A full-size phone photo is 3 to 8 MB and
# a high-resolution camera file can be 20 MB or more; anything bigger than
# this is refused before Pillow decodes it.
MAX_IMAGE_UPLOAD_BYTES = 25 * 1024 * 1024

# The sentence a route sends with a 422 when Pillow cannot open the file.
UNREADABLE_IMAGE_MESSAGE = "That file is not an image the app can read."

# The sentence a route sends with a 422 when the picture is real but has more
# pixels than the server decodes. It names the limit, so the person knows how
# far to resize.
TOO_MANY_PIXELS_MESSAGE = (
    f"This picture is larger than {MAXIMUM_DECODED_MEGAPIXELS} megapixels. "
    "Save a smaller copy and try again."
)

# Every image URL ends in a version value that changes when the picture
# changes (a creation or update time), so the bytes behind one URL never
# change and the browser may keep them for a year without asking again.
IMMUTABLE_IMAGE_CACHE_CONTROL = "max-age=31536000, immutable"


def read_image_upload_within_limit(*, uploaded_file: UploadFile, file_noun: str) -> bytes:
    """Read an uploaded file, refusing it with HTTP 413 when it is over the size limit.

    The function reads at most one byte more than `MAX_IMAGE_UPLOAD_BYTES`.
    That is enough to tell that the file is too big, and it means a huge file
    is never read whole into memory.

    Args:
        uploaded_file: The file FastAPI received in the multipart form.
        file_noun: The word the sentence uses for the file, such as `photo` or
            `picture`, so the message matches the screen the person is on.

    Returns:
        The file's bytes, at most `MAX_IMAGE_UPLOAD_BYTES` long.

    Raises:
        HTTPException: 413 when the file is over the size limit.
    """
    uploaded_image_bytes = uploaded_file.file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    is_over_size_limit = len(uploaded_image_bytes) > MAX_IMAGE_UPLOAD_BYTES
    if is_over_size_limit:
        limit_megabytes = MAX_IMAGE_UPLOAD_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"The {file_noun} is larger than {limit_megabytes} MB.",
        )
    return uploaded_image_bytes


def build_immutable_image_response(*, image_bytes: bytes, media_type: str) -> Response:
    """Send stored picture bytes with the header that lets the browser keep them for a year.

    Every image URL carries a version value, so the bytes behind one URL never
    change, and `IMMUTABLE_IMAGE_CACHE_CONTROL` tells the browser it need not
    ask again. The response is the image file itself, not JSON, so an `<img>`
    tag can show it.

    Args:
        image_bytes: The stored picture.
        media_type: The picture's content type, such as `image/jpeg`.

    Returns:
        The response that carries the picture.
    """
    return Response(
        content=image_bytes,
        media_type=media_type,
        headers={"Cache-Control": IMMUTABLE_IMAGE_CACHE_CONTROL},
    )
