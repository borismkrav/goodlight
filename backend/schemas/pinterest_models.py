"""Shared models for the Pinterest panel: a search result and the request that saves one.

These are pure Pydantic models with no I/O. `PinterestPin` is one picture the
search found, with the two addresses the panel needs: a small one for the grid
and the full-size one that is stored when the person saves the pin.
`PinterestPinPage` is one batch of them.
`SavePinterestPinBody` is what the panel sends to copy a pin onto a plan's mood
board, and `SetShotImageFromPinterestBody` is what it sends to use a pin as a
shot's reference picture. Their addresses come from the browser, so they are
checked here: the server downloads `image_url` itself, and a body that named any
other address would make the server fetch whatever it pointed at.
"""

from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field

# The only host the server downloads pictures from. Pinterest serves every pin
# picture from here, so a request naming another host is not a pin.
PINTEREST_IMAGE_HOST = "i.pinimg.com"

# The hosts a pin's own page lives on. The address is stored and shown as a
# link, so only an address on Pinterest itself is accepted.
PINTEREST_PAGE_HOSTS = ("www.pinterest.com", "pinterest.com")

# The most characters of a pin's description the request may carry. The reference
# caption keeps fewer, and the route cuts the text to that length.
PIN_ALT_TEXT_MAX_LENGTH = 2000

# The longest address the request may carry; the same limit as
# `ck_plan_reference_source_url_length`.
PIN_URL_MAX_LENGTH = 2048


def _require_https_url_on_hosts(*, url: str, allowed_hosts: tuple[str, ...]) -> str:
    """Return the address when it is an `https` address on one of the allowed hosts.

    The host is read with `urlsplit`, so an address such as
    `https://i.pinimg.com@evil.example/x.jpg` (whose real host is after the `@`)
    or one with a port is refused, which a plain "starts with" check would let
    through.

    Args:
        url: The address the request carried.
        allowed_hosts: The host names the address may have.

    Returns:
        The same address.

    Raises:
        ValueError: The address is not `https`, has a user name or a port, or
            is on another host.
    """
    parts = urlsplit(url=url)
    has_user_or_port = parts.username is not None or parts.port is not None
    if parts.scheme != "https" or has_user_or_port or parts.hostname not in allowed_hosts:
        raise ValueError(f"The address must be an https address on {allowed_hosts[0]}.")
    return url


def _require_pinterest_image_url(url: str) -> str:
    """Run the host check for a pin's picture address as a Pydantic validator."""
    return _require_https_url_on_hosts(url=url, allowed_hosts=(PINTEREST_IMAGE_HOST,))


def _require_pinterest_page_url(url: str) -> str:
    """Run the host check for a pin's page address as a Pydantic validator."""
    return _require_https_url_on_hosts(url=url, allowed_hosts=PINTEREST_PAGE_HOSTS)


PinterestImageUrl = Annotated[
    str,
    Field(max_length=PIN_URL_MAX_LENGTH),
    AfterValidator(_require_pinterest_image_url),
]

PinterestPageUrl = Annotated[
    str,
    Field(max_length=PIN_URL_MAX_LENGTH),
    AfterValidator(_require_pinterest_page_url),
]


class PinterestPin(BaseModel):
    """One picture found by a Pinterest search.

    Attributes:
        pin_id: Pinterest's id for the pin, used as the key of its tile.
        thumbnail_url: A smaller copy of the picture for the grid. It is derived
            from `image_url`, so the panel falls back to `image_url` when
            Pinterest has no copy at that size.
        image_url: The full-size picture, which is what gets stored on a save.
        pin_url: The pin's page on Pinterest.
        alt_text: Pinterest's description of the picture, empty when it has none.
        width_px: Width of the full-size picture, so the grid can reserve the
            tile's shape before the picture loads.
        height_px: Height of the full-size picture.
    """

    pin_id: str
    thumbnail_url: str
    image_url: str
    pin_url: str
    alt_text: str
    width_px: int
    height_px: int


class PinterestPinPage(BaseModel):
    """One batch of search results, in Pinterest's order.

    The panel asks for a first batch and then for more each time the person
    scrolls to the bottom, so each answer says whether another batch may exist.

    Attributes:
        pins: The picture pins of this batch.
        has_more: False once Pinterest has no further results for the search, so
            the panel stops asking. True means another batch may exist; the next
            request can still come back empty.
    """

    pins: list[PinterestPin]
    has_more: bool


class SavePinterestPinBody(BaseModel):
    """The body of the request that copies a pin onto a plan's mood board.

    Attributes:
        image_url: The pin's full-size picture. The server downloads it.
        pin_url: The pin's page, stored as the reference's source.
        alt_text: Pinterest's description, which becomes the caption.
        plan_reference_folder_id: The folder to file the picture in, or None
            to leave it unsorted.
    """

    image_url: PinterestImageUrl
    pin_url: PinterestPageUrl
    alt_text: str = Field(default="", max_length=PIN_ALT_TEXT_MAX_LENGTH)
    plan_reference_folder_id: UUID | None = None


class SetShotImageFromPinterestBody(BaseModel):
    """The body of the request that sets a pin's picture as a shot's reference image.

    Attributes:
        image_url: The pin's full-size picture. The server downloads it.
    """

    image_url: PinterestImageUrl
