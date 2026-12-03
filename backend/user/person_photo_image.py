"""Turn an uploaded profile photo into the small square JPEG the app stores.

A person's profile photo (`planner.person_photo`) and a contact's avatar
(`planner.participant.photo_bytes`) are stored the same way, so both services
call this module.

`crop_to_centered_square_jpeg` is the one place that decides what a stored
photo looks like: square, `PERSON_PHOTO_SIDE_PX` pixels on a side, and JPEG.
Every avatar is round, so a square crop shows the same picture in every
place, and a phone photo of several megabytes becomes a file of tens of
kilobytes before it reaches `planner.person_photo`. The read route serves
the stored bytes with `PERSON_PHOTO_MEDIA_TYPE`, so the format is named here
and nowhere else.
"""

from PIL import Image, ImageOps

from backend.bin.uploaded_image import (
    flatten_onto_white_as_jpeg,
    open_upright_rgba_image,
)

PERSON_PHOTO_SIDE_PX = 512
PERSON_PHOTO_JPEG_QUALITY = 85
PERSON_PHOTO_MEDIA_TYPE = "image/jpeg"


def crop_to_centered_square_jpeg(*, uploaded_image_bytes: bytes) -> bytes:
    """Cut the largest centered square from a photo and save it as a small JPEG.

    The steps, in order:

    1. Open the file and turn it upright with `open_upright_rgba_image`. A
       phone stores a portrait photo sideways; without this step the avatar
       would lie on its side.
    2. Cut the largest square around the center and resize it to
       `PERSON_PHOTO_SIDE_PX`. A smaller photo is scaled up so every stored
       photo has the same size.
    3. Lay the square over a white background and save it as a JPEG.

    Args:
        uploaded_image_bytes: The file the browser uploaded, in any format
            Pillow reads (JPEG, PNG, WebP, and others).

    Returns:
        The square photo as JPEG file bytes.

    Raises:
        UnreadableImage: The bytes are not an image Pillow can open.
        ImageHasTooManyPixels: The picture has more pixels than the upload
            limit.
    """
    upright_image = open_upright_rgba_image(
        uploaded_image_bytes=uploaded_image_bytes,
        smallest_side_needed_px=PERSON_PHOTO_SIDE_PX,
    )
    square_image = ImageOps.fit(
        image=upright_image,
        size=(PERSON_PHOTO_SIDE_PX, PERSON_PHOTO_SIDE_PX),
        method=Image.Resampling.LANCZOS,
    )
    return flatten_onto_white_as_jpeg(
        rgba_image=square_image, jpeg_quality=PERSON_PHOTO_JPEG_QUALITY
    )
