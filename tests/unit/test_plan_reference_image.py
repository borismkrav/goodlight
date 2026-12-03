"""Checks that `shrink_to_longest_side_jpeg` stores a mood board picture whole, upright, and at most 2048 pixels on its longer side, and that `read_image_size` reports the stored size.

The pictures are drawn in the test, so no image files are needed. A wrong rule
here would crop the composition the person wants to copy, enlarge a small
picture into a large file, store a sideways phone photo, or let a tiny file
that expands to a huge image use all of the server's memory.
"""

import io

import pytest
from PIL import Image

from backend.bin import uploaded_image
from backend.bin.uploaded_image import ImageHasTooManyPixels, UnreadableImage
from backend.plan.plan_reference_image import (
    read_image_size,
    shrink_to_longest_side_jpeg,
)

EXIF_ORIENTATION_TAG = 0x0112
ORIENTATION_ROTATED_90_CLOCKWISE = 6


def _png_bytes(*, size: tuple[int, int], color: tuple[int, ...] = (200, 40, 40), mode: str = "RGB") -> bytes:
    """Draw a one-color picture of the given size and return it as PNG file bytes."""
    drawn_image = Image.new(mode=mode, size=size, color=color)
    png_buffer = io.BytesIO()
    drawn_image.save(fp=png_buffer, format="PNG")
    return png_buffer.getvalue()


def _stored_image(*, jpeg_bytes: bytes) -> Image.Image:
    """Open the JPEG the function returned so a test can read its size and pixels."""
    return Image.open(fp=io.BytesIO(jpeg_bytes))


def test_a_wide_picture_is_scaled_so_its_width_is_2048_and_the_aspect_ratio_stays() -> None:
    """A 4000 by 1000 landscape becomes 2048 by 512, not a crop."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(4000, 1000))
    )

    assert _stored_image(jpeg_bytes=stored_jpeg).size == (2048, 512)


def test_a_tall_picture_is_scaled_so_its_height_is_2048_and_the_aspect_ratio_stays() -> None:
    """A 1000 by 5000 portrait becomes 410 by 2048."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(1000, 5000))
    )

    assert _stored_image(jpeg_bytes=stored_jpeg).size == (410, 2048)


def test_a_picture_that_is_already_small_is_never_scaled_up() -> None:
    """Enlarging a 100 by 50 picture would add file size and no detail."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(100, 50))
    )

    assert _stored_image(jpeg_bytes=stored_jpeg).size == (100, 50)


def test_a_picture_exactly_2048_on_its_longer_side_keeps_its_size() -> None:
    """The limit is inclusive: 2048 is allowed."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(2048, 1024))
    )

    assert _stored_image(jpeg_bytes=stored_jpeg).size == (2048, 1024)


def test_the_result_is_a_jpeg() -> None:
    """Every stored picture has the one format the image route serves."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(300, 200))
    )

    assert _stored_image(jpeg_bytes=stored_jpeg).format == "JPEG"


def test_a_phone_photo_stored_sideways_is_turned_upright() -> None:
    """A 300 by 100 file marked "rotate 90 degrees" is stored as a 100 by 300 portrait."""
    sideways_photo = Image.new(mode="RGB", size=(300, 100), color=(10, 120, 200))
    exif_data = Image.Exif()
    exif_data[EXIF_ORIENTATION_TAG] = ORIENTATION_ROTATED_90_CLOCKWISE
    jpeg_buffer = io.BytesIO()
    sideways_photo.save(fp=jpeg_buffer, format="JPEG", exif=exif_data)

    stored_jpeg = shrink_to_longest_side_jpeg(uploaded_image_bytes=jpeg_buffer.getvalue())

    assert _stored_image(jpeg_bytes=stored_jpeg).size == (100, 300)


def test_a_transparent_png_is_flattened_on_white_not_black() -> None:
    """JPEG has no transparency, so a fully transparent pixel must come out white."""
    transparent_png = _png_bytes(size=(50, 50), color=(0, 0, 0, 0), mode="RGBA")

    stored_jpeg = shrink_to_longest_side_jpeg(uploaded_image_bytes=transparent_png)

    red, green, blue = _stored_image(jpeg_bytes=stored_jpeg).convert("RGB").getpixel((25, 25))
    assert min(red, green, blue) >= 250


def test_bytes_that_are_not_an_image_raise_unreadable_reference_image() -> None:
    """A text file renamed to .jpg ends in the error the route answers 422 for."""
    with pytest.raises(UnreadableImage):
        shrink_to_longest_side_jpeg(uploaded_image_bytes=b"this is not an image")


def test_an_image_with_more_pixels_than_the_limit_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Above twice the limit Pillow raises, and the function turns that into `ImageHasTooManyPixels`, not "not an image"."""
    monkeypatch.setattr(uploaded_image, "MAXIMUM_DECODED_PIXELS", 100)

    with pytest.raises(ImageHasTooManyPixels):
        shrink_to_longest_side_jpeg(uploaded_image_bytes=_png_bytes(size=(30, 30)))


def test_an_image_between_the_limit_and_twice_the_limit_is_refused_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Between the limit and twice the limit Pillow only warns, so the function turns the warning into an error."""
    monkeypatch.setattr(uploaded_image, "MAXIMUM_DECODED_PIXELS", 100)

    with pytest.raises(ImageHasTooManyPixels):
        shrink_to_longest_side_jpeg(uploaded_image_bytes=_png_bytes(size=(12, 12)))


def test_the_pixel_limit_is_put_back_after_a_refused_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The limit is process-wide in Pillow, so one refusal must not change it for other code."""
    pixel_limit_before = Image.MAX_IMAGE_PIXELS
    monkeypatch.setattr(uploaded_image, "MAXIMUM_DECODED_PIXELS", 100)

    with pytest.raises(ImageHasTooManyPixels):
        shrink_to_longest_side_jpeg(uploaded_image_bytes=_png_bytes(size=(30, 30)))

    assert Image.MAX_IMAGE_PIXELS == pixel_limit_before


def test_the_size_read_from_a_stored_picture_is_the_size_after_the_shrink() -> None:
    """The mood board keeps this size beside the reference, so it must be the JPEG's size and not the upload's."""
    stored_jpeg = shrink_to_longest_side_jpeg(
        uploaded_image_bytes=_png_bytes(size=(4000, 1000))
    )

    image_size = read_image_size(image_bytes=stored_jpeg)

    assert (image_size.width_px, image_size.height_px) == (2048, 512)


def test_the_size_of_a_phone_photo_stored_sideways_is_the_upright_size() -> None:
    """A 300 by 100 file marked "rotate 90 degrees" is stored upright, so the tile must reserve a portrait."""
    sideways_photo = Image.new(mode="RGB", size=(300, 100), color=(10, 120, 200))
    exif_data = Image.Exif()
    exif_data[EXIF_ORIENTATION_TAG] = ORIENTATION_ROTATED_90_CLOCKWISE
    jpeg_buffer = io.BytesIO()
    sideways_photo.save(fp=jpeg_buffer, format="JPEG", exif=exif_data)
    stored_jpeg = shrink_to_longest_side_jpeg(uploaded_image_bytes=jpeg_buffer.getvalue())

    image_size = read_image_size(image_bytes=stored_jpeg)

    assert (image_size.width_px, image_size.height_px) == (100, 300)


def test_the_size_of_bytes_that_are_not_an_image_raises_unreadable_reference_image() -> None:
    """The same error the upload route turns into a 422."""
    with pytest.raises(UnreadableImage):
        read_image_size(image_bytes=b"this is not an image")
