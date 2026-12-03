"""Checks that `crop_to_centered_square_jpeg` stores every upload as the same small square JPEG.

Each test builds an image in memory with Pillow, so no file on disk is read.
"""

import io

import pytest
from PIL import Image

from backend.bin.uploaded_image import UnreadableImage
from backend.user.person_photo_image import (
    PERSON_PHOTO_SIDE_PX,
    crop_to_centered_square_jpeg,
)

RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)


def encode_image(*, image: Image.Image, image_format: str) -> bytes:
    """Return the image as the bytes of a file in the given format."""
    image_buffer = io.BytesIO()
    image.save(fp=image_buffer, format=image_format)
    return image_buffer.getvalue()


def build_three_stripe_png() -> bytes:
    """Build a 300×100 PNG with a red left third, green middle, and blue right third."""
    striped_image = Image.new(mode="RGB", size=(300, 100), color=GREEN)
    striped_image.paste(im=Image.new(mode="RGB", size=(100, 100), color=RED), box=(0, 0))
    striped_image.paste(im=Image.new(mode="RGB", size=(100, 100), color=BLUE), box=(200, 0))
    return encode_image(image=striped_image, image_format="PNG")


def assert_color_is_close(*, actual_color: tuple[int, ...], expected_color: tuple[int, int, int]) -> None:
    """Allow the small color shifts JPEG compression adds."""
    for actual_channel, expected_channel in zip(actual_color, expected_color, strict=True):
        assert abs(actual_channel - expected_channel) <= 12


def test_a_wide_photo_becomes_a_square_jpeg_of_the_stored_size() -> None:
    """Every stored photo has the same shape and format, whatever was uploaded."""
    square_jpeg_bytes = crop_to_centered_square_jpeg(uploaded_image_bytes=build_three_stripe_png())

    stored_image = Image.open(fp=io.BytesIO(square_jpeg_bytes))
    assert stored_image.format == "JPEG"
    assert stored_image.size == (PERSON_PHOTO_SIDE_PX, PERSON_PHOTO_SIDE_PX)


def test_the_crop_keeps_the_center_and_cuts_the_sides() -> None:
    """A 300×100 photo keeps its middle 100×100, so only the green stripe is left."""
    square_jpeg_bytes = crop_to_centered_square_jpeg(uploaded_image_bytes=build_three_stripe_png())

    stored_image = Image.open(fp=io.BytesIO(square_jpeg_bytes)).convert(mode="RGB")
    assert_color_is_close(actual_color=stored_image.getpixel(xy=(5, 256)), expected_color=GREEN)
    assert_color_is_close(actual_color=stored_image.getpixel(xy=(506, 256)), expected_color=GREEN)


def test_a_transparent_png_is_laid_on_white() -> None:
    """JPEG has no transparency, so clear pixels become white instead of black."""
    transparent_image = Image.new(mode="RGBA", size=(64, 64), color=(0, 0, 0, 0))
    transparent_png_bytes = encode_image(image=transparent_image, image_format="PNG")

    square_jpeg_bytes = crop_to_centered_square_jpeg(uploaded_image_bytes=transparent_png_bytes)

    stored_image = Image.open(fp=io.BytesIO(square_jpeg_bytes)).convert(mode="RGB")
    assert_color_is_close(actual_color=stored_image.getpixel(xy=(256, 256)), expected_color=(255, 255, 255))


@pytest.mark.parametrize(
    "uploaded_bytes",
    [
        b"this is a text file, not a photo",
        build_three_stripe_png()[:60],
    ],
)
def test_bytes_that_are_not_a_whole_image_raise_unreadable_photo(uploaded_bytes: bytes) -> None:
    """A renamed text file and a cut-off PNG are refused with one error the route can map to 422."""
    with pytest.raises(UnreadableImage):
        crop_to_centered_square_jpeg(uploaded_image_bytes=uploaded_bytes)
