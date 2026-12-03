"""Open an uploaded picture safely and save a finished picture as a JPEG.

Two modules turn an upload into the file the app stores:
`backend/user/person_photo_image.py` (profile photos and contact avatars) and
`backend/plan/plan_reference_image.py` (mood board pictures, shot references,
and the plan's hero picture). They crop or shrink differently, but opening the
file and saving the result are the same steps, so those steps live here once.

Opening is where a bad upload fails. Pillow, the Python image library, raises
several kinds of errors for a broken file: `OSError` for a file it cannot
identify, `SyntaxError` or `ValueError` for a PNG or EXIF block (the camera's
notes inside the file) with broken data. Every one of them becomes
`UnreadableImage`, which the API answers with 422, so no broken upload turns
into a 500. A picture with more pixels than `MAXIMUM_DECODED_PIXELS` is a real
picture, not a broken file, so it becomes `ImageHasTooManyPixels` instead, and
the person is told to resize it rather than that it is "not an image".

A JPEG is decoded at a reduced scale close to the size the app stores
(`Image.draft`), because every stored picture is small (at most 2048 pixels on
a side). A 100-megapixel camera photo then never sits in memory at full size,
which is what lets the pixel limit be high enough for medium-format cameras.
"""

import io
import warnings

from PIL import Image, ImageOps

# Pillow warns above this many pixels and raises `DecompressionBombError` above
# twice this many. A file that is small on disk can still decode to a huge
# image, so a limit stops it from using all of the server's memory. 160 million
# pixels covers the largest medium-format cameras (150 megapixels, 14204 by
# 10652). The earlier limit of 90 million refused real 100-megapixel photos.
MAXIMUM_DECODED_PIXELS = 160_000_000
MAXIMUM_DECODED_MEGAPIXELS = MAXIMUM_DECODED_PIXELS // 1_000_000

# The errors Pillow raises for a file it cannot decode, rotate, or convert.
PILLOW_DECODE_ERRORS = (
    OSError,
    SyntaxError,
    ValueError,
)

# The errors Pillow raises for a picture over the pixel limit.
PILLOW_PIXEL_LIMIT_ERRORS = (
    Image.DecompressionBombError,
    Image.DecompressionBombWarning,
)


class UnreadableImage(Exception):
    """Raised when an uploaded file is not an image Pillow can open.

    A text file renamed to `.jpg`, a cut-off download, or a file with broken
    EXIF data all end here, so the route answers 422 instead of 500.
    """


class ImageHasTooManyPixels(Exception):
    """Raised when an uploaded picture has more pixels than `MAXIMUM_DECODED_PIXELS`.

    The file is a real picture, so the route answers 422 with a sentence that
    names the limit and asks for a smaller copy, not "not an image".
    """


def open_upright_rgba_image(
    *, uploaded_image_bytes: bytes, smallest_side_needed_px: int
) -> Image.Image:
    """Decode an uploaded picture, turn it upright, and return it in RGBA.

    The steps, in order:

    1. Open the file with a pixel limit, so a decompression bomb is refused.
       Pillow only warns between the limit and twice the limit, so the
       warning is turned into an error here.
    2. For a JPEG, ask the decoder for a reduced scale (a half, a quarter, or
       an eighth) that still leaves both sides at least
       `smallest_side_needed_px`. The caller shrinks the picture to about that
       size anyway, so no detail it keeps is lost, and a huge photo is never
       held in memory at full size. Other formats decode at full size.
    3. Turn the picture upright. A phone stores a portrait photo sideways and
       records the rotation in its EXIF data; without this step the picture
       would lie on its side.
    4. Convert it to RGBA (red, green, blue, and transparency), the one mode
       the cropping, shrinking, and flattening steps work in.

    All four steps are inside one `try`, because a broken EXIF block fails
    in step 3, not step 1.

    Args:
        uploaded_image_bytes: The file the browser uploaded, in any format
            Pillow reads (JPEG, PNG, WebP, and others).
        smallest_side_needed_px: The size, in pixels, both sides must keep
            after the reduced-scale decode: the side length the caller crops
            or shrinks to.

    Returns:
        The upright picture in RGBA mode.

    Raises:
        UnreadableImage: The bytes are not an image Pillow can open, rotate,
            and convert.
        ImageHasTooManyPixels: The picture has more pixels than
            `MAXIMUM_DECODED_PIXELS`.
    """
    previous_pixel_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAXIMUM_DECODED_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter(
                action="error", category=Image.DecompressionBombWarning
            )
            uploaded_image = Image.open(fp=io.BytesIO(uploaded_image_bytes))
            uploaded_image.draft(
                mode=None, size=(smallest_side_needed_px, smallest_side_needed_px)
            )
            uploaded_image.load()
            upright_image = ImageOps.exif_transpose(image=uploaded_image)
            return upright_image.convert(mode="RGBA")
    except PILLOW_PIXEL_LIMIT_ERRORS as error:
        raise ImageHasTooManyPixels from error
    except PILLOW_DECODE_ERRORS as error:
        raise UnreadableImage from error
    finally:
        Image.MAX_IMAGE_PIXELS = previous_pixel_limit


def flatten_onto_white_as_jpeg(*, rgba_image: Image.Image, jpeg_quality: int) -> bytes:
    """Lay a picture over a white background and save it as JPEG file bytes.

    JPEG has no transparency, so a transparent PNG saved as is would get
    black areas. Laying it over white first gives the transparent parts the
    page's background color instead.

    Args:
        rgba_image: The finished picture in RGBA mode.
        jpeg_quality: The JPEG quality, from 1 to 95.

    Returns:
        The picture as JPEG file bytes.
    """
    white_background = Image.new(
        mode="RGBA", size=rgba_image.size, color=(255, 255, 255, 255)
    )
    flattened_image = Image.alpha_composite(im1=white_background, im2=rgba_image)
    jpeg_buffer = io.BytesIO()
    flattened_image.convert(mode="RGB").save(
        fp=jpeg_buffer, format="JPEG", quality=jpeg_quality
    )
    return jpeg_buffer.getvalue()

