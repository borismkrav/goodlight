"""Turn an uploaded mood board picture into the JPEG the app stores.

`shrink_to_longest_side_jpeg` is the one place that decides what a stored
reference picture looks like: a JPEG whose longer side is at most
`REFERENCE_IMAGE_LONGEST_SIDE_PX` pixels, with the original aspect ratio. A
phone photo of several megabytes becomes a file the browser loads quickly,
and nothing is cropped, because a mood board shows the whole composition the
person wants to copy. The image route serves the stored bytes with
`REFERENCE_IMAGE_MEDIA_TYPE`, so the format is named here and nowhere else.
`read_image_size` reports the size of the stored picture, which the mood board
keeps beside each reference so the tab can lay tiles out before pictures load.
"""

import io
from typing import NamedTuple

from PIL import Image, ImageOps

from backend.bin.uploaded_image import (
    PILLOW_DECODE_ERRORS,
    UnreadableImage,
    flatten_onto_white_as_jpeg,
    open_upright_rgba_image,
)

REFERENCE_IMAGE_LONGEST_SIDE_PX = 2048
REFERENCE_IMAGE_JPEG_QUALITY = 85
REFERENCE_IMAGE_MEDIA_TYPE = "image/jpeg"

class ImageSize(NamedTuple):
    """The width and height of a picture, in pixels.

    Attributes:
        width_px: The picture's width.
        height_px: The picture's height.
    """

    width_px: int
    height_px: int


def shrink_to_longest_side_jpeg(*, uploaded_image_bytes: bytes) -> bytes:
    """Shrink a picture so its longer side is at most 2048 pixels and save it as a JPEG.

    The steps, in order:

    1. Open the file and turn it upright with `open_upright_rgba_image`, which
       also refuses a picture over the pixel limit and decodes a large JPEG at
       a reduced scale that still has at least 2048 pixels on each side.
    2. Scale it down so the longer side is `REFERENCE_IMAGE_LONGEST_SIDE_PX`
       and keep the aspect ratio. A picture that is already small enough is
       left at its size and not scaled up, because enlarging adds file size
       and no detail.
    3. Lay it over a white background and save it as a JPEG.

    Args:
        uploaded_image_bytes: The file the browser uploaded, in any format
            Pillow reads (JPEG, PNG, WebP, and others).

    Returns:
        The picture as JPEG file bytes.

    Raises:
        UnreadableImage: The bytes are not an image Pillow can open.
        ImageHasTooManyPixels: The picture has more pixels than the upload
            limit.
    """
    upright_image = open_upright_rgba_image(
        uploaded_image_bytes=uploaded_image_bytes,
        smallest_side_needed_px=REFERENCE_IMAGE_LONGEST_SIDE_PX,
    )
    longest_side_px = max(upright_image.size)
    needs_shrinking = longest_side_px > REFERENCE_IMAGE_LONGEST_SIDE_PX
    if needs_shrinking:
        shrunk_image = ImageOps.contain(
            image=upright_image,
            size=(REFERENCE_IMAGE_LONGEST_SIDE_PX, REFERENCE_IMAGE_LONGEST_SIDE_PX),
            method=Image.Resampling.LANCZOS,
        )
    else:
        shrunk_image = upright_image
    return flatten_onto_white_as_jpeg(
        rgba_image=shrunk_image, jpeg_quality=REFERENCE_IMAGE_JPEG_QUALITY
    )


def read_image_size(*, image_bytes: bytes) -> ImageSize:
    """Read the width and height of a stored picture without decoding its pixels.

    The mood board saves these two numbers next to each reference, so the
    Moodboard tab can reserve the right amount of space for a tile before the
    picture has loaded. Pillow reads the size from the file header, so this is
    cheap even for a 2048-pixel picture. It is called on the JPEG that
    `shrink_to_longest_side_jpeg` returned, so the numbers describe the picture
    the browser will actually receive, after the upright turn and the shrink.

    Args:
        image_bytes: The picture as file bytes.

    Returns:
        The size of the picture in pixels.

    Raises:
        UnreadableImage: The bytes are not an image Pillow can open.
    """
    try:
        with Image.open(fp=io.BytesIO(image_bytes)) as stored_image:
            width_px, height_px = stored_image.size
    except PILLOW_DECODE_ERRORS as error:
        raise UnreadableImage from error
    return ImageSize(width_px=width_px, height_px=height_px)
