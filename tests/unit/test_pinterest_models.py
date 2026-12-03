"""Checks that the Pinterest save request accepts only Pinterest addresses.

The server downloads `image_url` itself, so a body that named another host
would make the server fetch whatever that address pointed at. A wrong rule here
would let `https://i.pinimg.com@internal.example/x.jpg` through, because that
text starts with the right host but its real host is the part after the `@`.
"""

import pytest
from pydantic import ValidationError

from backend.schemas.pinterest_models import SavePinterestPinBody

PIN_IMAGE_URL = "https://i.pinimg.com/originals/dc/5c/45/dc5c4524de2d43e8d52ee9c6c02d64b2.jpg"
PIN_PAGE_URL = "https://www.pinterest.com/pin/123/"


def test_a_pin_on_pinterests_hosts_is_accepted() -> None:
    """The picture host and the page host are the two the panel sends."""
    body = SavePinterestPinBody(image_url=PIN_IMAGE_URL, pin_url=PIN_PAGE_URL)

    assert body.image_url == PIN_IMAGE_URL
    assert body.plan_reference_folder_id is None


@pytest.mark.parametrize(
    "image_url",
    [
        "http://i.pinimg.com/originals/a.jpg",
        "https://example.com/a.jpg",
        "https://i.pinimg.com@internal.example/a.jpg",
        "https://i.pinimg.com:8443/a.jpg",
        "https://i.pinimg.com.example.com/a.jpg",
        "file:///etc/passwd",
    ],
)
def test_a_picture_address_off_pinterests_host_is_refused(image_url: str) -> None:
    """Every address whose real host is not `i.pinimg.com` over https is refused."""
    with pytest.raises(ValidationError):
        SavePinterestPinBody(image_url=image_url, pin_url=PIN_PAGE_URL)


@pytest.mark.parametrize(
    "pin_url",
    ["https://example.com/pin/1/", "http://www.pinterest.com/pin/1/", "javascript:alert(1)"],
)
def test_a_page_address_off_pinterest_is_refused(pin_url: str) -> None:
    """The page address is shown as a link, so only Pinterest's own pages are stored."""
    with pytest.raises(ValidationError):
        SavePinterestPinBody(image_url=PIN_IMAGE_URL, pin_url=pin_url)
