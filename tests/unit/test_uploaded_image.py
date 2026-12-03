"""Checks that `open_upright_rgba_image` turns every Pillow decode error into `UnreadableImage`.

A broken EXIF block (the camera's notes inside the file) fails while the
picture is turned upright, after the file itself opened. Before the whole
sequence was inside one `try`, that error escaped as a 500 instead of the 422
the upload routes promise.
"""

import io

import pytest
from PIL import Image, ImageOps

from backend.bin.uploaded_image import UnreadableImage, open_upright_rgba_image


def _png_bytes() -> bytes:
    """Draw a small one-color picture and return it as PNG file bytes."""
    drawn_image = Image.new(mode="RGB", size=(8, 8), color=(10, 20, 30))
    png_buffer = io.BytesIO()
    drawn_image.save(fp=png_buffer, format="PNG")
    return png_buffer.getvalue()


@pytest.mark.parametrize("raised_error", [SyntaxError("bad exif"), ValueError("bad exif")])
def test_an_error_while_turning_the_picture_upright_is_an_unreadable_image(
    monkeypatch: pytest.MonkeyPatch, raised_error: Exception
) -> None:
    """A Pillow error raised by the upright step becomes `UnreadableImage`."""

    def raise_while_turning_upright(*, image: Image.Image) -> Image.Image:
        raise raised_error

    monkeypatch.setattr(ImageOps, "exif_transpose", raise_while_turning_upright)

    with pytest.raises(UnreadableImage):
        open_upright_rgba_image(uploaded_image_bytes=_png_bytes(), smallest_side_needed_px=8)


def test_a_readable_picture_comes_back_in_rgba() -> None:
    """A good file opens, keeps its size, and is in the one mode the next steps use."""
    opened_image = open_upright_rgba_image(uploaded_image_bytes=_png_bytes(), smallest_side_needed_px=8)

    assert opened_image.mode == "RGBA"
    assert opened_image.size == (8, 8)


def test_a_large_jpeg_is_decoded_at_a_reduced_scale_that_keeps_the_needed_size() -> None:
    """A 100-megapixel-class photo is never held in memory at full size.

    The decoder picks the smallest of 1/2, 1/4, or 1/8 that still leaves both
    sides at least the size the caller keeps, so no stored detail is lost.
    """
    drawn_image = Image.new(mode="RGB", size=(12000, 9000), color=(10, 20, 30))
    jpeg_buffer = io.BytesIO()
    drawn_image.save(fp=jpeg_buffer, format="JPEG")

    opened_image = open_upright_rgba_image(
        uploaded_image_bytes=jpeg_buffer.getvalue(), smallest_side_needed_px=2048
    )

    assert opened_image.size == (3000, 2250)
