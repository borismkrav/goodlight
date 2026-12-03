"""Checks that `PinterestService` turns library results into pins and downloads pictures safely.

The library's search and the HTTP client are replaced, so no test touches the
network. A wrong rule here would show video pins the mood board cannot store,
follow a redirect off Pinterest's host, or read a file of any size into memory.
"""

from collections.abc import Callable, Iterator

import httpx
import pytest
from pinterest_dl.domain.media import PinterestMedia

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.pinterest.pinterest_service import (
    MAXIMUM_OPEN_SEARCHES,
    PinterestService,
    PinterestUnavailable,
    build_thumbnail_url,
)

ORIGINAL_URL = "https://i.pinimg.com/originals/dc/5c/45/dc5c4524de2d43e8d52ee9c6c02d64b2.webp"


def _media(*, media_id: int = 1, has_video: bool = False) -> PinterestMedia:
    """Return one library search result, optionally a video pin."""
    pin = PinterestMedia(
        id=media_id,
        src=ORIGINAL_URL,
        alt="a woman in a field",
        origin=f"https://www.pinterest.com/pin/{media_id}/",
        resolution=(471, 836),
    )
    if has_video:
        pin.video_stream = object()  # type: ignore[assignment]
    return pin


class FakeSearch:
    """Stands in for the library: a list of pins it hands out one at a time.

    Attributes:
        started_queries: The words of every iterator the service started.
        pins_read_count: How many pins the service has read from all iterators, which
            shows whether it continued a search or started over.
        failure: Raised the next time a pin is read, when a test sets it.
    """

    def __init__(self, *, pins: list[PinterestMedia]) -> None:
        """Remember the pins every started search will return."""
        self._pins = pins
        self.started_queries: list[str] = []
        self.pins_read_count = 0
        self.failure: Exception | None = None

    def __call__(self, *, query: str) -> Iterator[PinterestMedia]:
        """Start a search and return an iterator over its pins."""
        self.started_queries.append(query)
        return self._read_pins()

    def _read_pins(self) -> Iterator[PinterestMedia]:
        """Yield the pins one at a time, raising the failure a test set."""
        for pin in self._pins:
            if self.failure is not None:
                raise self.failure
            self.pins_read_count += 1
            yield pin


def _build_service(
    *,
    fake_search: FakeSearch | None = None,
    download_handler: Callable[[httpx.Request], httpx.Response] | None = None,
) -> PinterestService:
    """Build a service whose search and download are replaced by the given fakes."""

    def answer_with_picture(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, content=b"picture bytes")

    return PinterestService(
        http_client=httpx.Client(
            transport=httpx.MockTransport(handler=download_handler or answer_with_picture)
        ),
        iterate_media=fake_search or FakeSearch(pins=[]),
    )


def _numbered_pins(*, count: int) -> list[PinterestMedia]:
    """Return `count` picture pins with ids 1 to `count`."""
    return [_media(media_id=media_id) for media_id in range(1, count + 1)]


def test_the_thumbnail_address_is_the_474_pixel_jpeg_of_the_same_picture() -> None:
    """The grid loads a small JPEG, not the multi-megabyte original."""
    assert (
        build_thumbnail_url(image_url=ORIGINAL_URL)
        == "https://i.pinimg.com/474x/dc/5c/45/dc5c4524de2d43e8d52ee9c6c02d64b2.jpg"
    )


def test_an_address_that_is_not_an_original_is_used_as_it_is() -> None:
    """With no smaller copy to ask for, the grid shows the address it was given."""
    other_url = "https://i.pinimg.com/736x/dc/5c/a.jpg"

    assert build_thumbnail_url(image_url=other_url) == other_url


def test_pins_carry_both_addresses_the_caption_and_the_size() -> None:
    """The panel reads everything it needs from one pin."""
    service = _build_service(fake_search=FakeSearch(pins=[_media(media_id=7)]))

    page = service.search_pins(query="portrait", offset=0, pin_count=24)

    assert len(page.pins) == 1
    assert page.pins[0].pin_id == "7"
    assert page.pins[0].image_url == ORIGINAL_URL
    assert page.pins[0].pin_url == "https://www.pinterest.com/pin/7/"
    assert page.pins[0].alt_text == "a woman in a field"
    assert (page.pins[0].width_px, page.pins[0].height_px) == (471, 836)


def test_video_pins_are_left_out_and_do_not_count_toward_the_batch() -> None:
    """The mood board stores pictures only, and a video does not use up a place in the batch."""
    fake_search = FakeSearch(
        pins=[_media(media_id=1, has_video=True), _media(media_id=2), _media(media_id=3)]
    )

    page = _build_service(fake_search=fake_search).search_pins(query="x", offset=0, pin_count=2)

    assert [pin.pin_id for pin in page.pins] == ["2", "3"]


def test_the_next_batch_continues_the_search_without_reading_earlier_pins_again() -> None:
    """Scrolling asks Pinterest only for new pins, so it does not get slower with every batch."""
    fake_search = FakeSearch(pins=_numbered_pins(count=10))
    service = _build_service(fake_search=fake_search)

    first_page = service.search_pins(query="x", offset=0, pin_count=4)
    second_page = service.search_pins(query="x", offset=4, pin_count=4)

    assert [pin.pin_id for pin in first_page.pins] == ["1", "2", "3", "4"]
    assert [pin.pin_id for pin in second_page.pins] == ["5", "6", "7", "8"]
    assert fake_search.started_queries == ["x"]
    assert fake_search.pins_read_count == 8


def test_a_search_that_is_no_longer_open_is_started_again_and_skips_the_pins_already_shown() -> None:
    """After a restart the batch is still the pins after the offset, never a repeat."""
    fake_search = FakeSearch(pins=_numbered_pins(count=10))
    service = _build_service(fake_search=fake_search)

    page = service.search_pins(query="x", offset=4, pin_count=3)

    assert [pin.pin_id for pin in page.pins] == ["5", "6", "7"]
    assert fake_search.pins_read_count == 7


def test_the_same_words_with_offset_zero_start_over() -> None:
    """A new search for words that are already open begins at the top."""
    fake_search = FakeSearch(pins=_numbered_pins(count=10))
    service = _build_service(fake_search=fake_search)
    service.search_pins(query="x", offset=0, pin_count=4)

    page = service.search_pins(query="x", offset=0, pin_count=2)

    assert [pin.pin_id for pin in page.pins] == ["1", "2"]
    assert fake_search.started_queries == ["x", "x"]


def test_a_batch_that_runs_out_of_results_says_there_is_no_more() -> None:
    """The panel stops asking when Pinterest has nothing further."""
    service = _build_service(fake_search=FakeSearch(pins=_numbered_pins(count=5)))

    full_page = service.search_pins(query="x", offset=0, pin_count=3)
    last_page = service.search_pins(query="x", offset=3, pin_count=3)

    assert full_page.has_more is True
    assert [pin.pin_id for pin in last_page.pins] == ["4", "5"]
    assert last_page.has_more is False


def test_only_the_most_recent_searches_stay_open() -> None:
    """Each open search holds Pinterest's place, so the number kept is limited."""
    fake_search = FakeSearch(pins=_numbered_pins(count=10))
    service = _build_service(fake_search=fake_search)
    for search_number in range(MAXIMUM_OPEN_SEARCHES + 1):
        service.search_pins(query=f"words {search_number}", offset=0, pin_count=2)

    service.search_pins(query="words 0", offset=2, pin_count=2)

    assert fake_search.started_queries.count("words 0") == 2


def test_a_failed_search_becomes_pinterest_unavailable_and_the_next_try_starts_clean() -> None:
    """Any error from the library is one sentence, and a broken iterator is not reused."""
    fake_search = FakeSearch(pins=_numbered_pins(count=10))
    service = _build_service(fake_search=fake_search)
    service.search_pins(query="x", offset=0, pin_count=2)
    fake_search.failure = RuntimeError("blocked")

    with pytest.raises(PinterestUnavailable):
        service.search_pins(query="x", offset=2, pin_count=2)

    fake_search.failure = None
    page = service.search_pins(query="x", offset=2, pin_count=2)
    assert [pin.pin_id for pin in page.pins] == ["3", "4"]


def test_a_download_returns_the_bytes() -> None:
    """A 200 answer is the picture."""
    assert _build_service().download_pin_image(image_url=ORIGINAL_URL) == b"picture bytes"


def test_a_redirect_is_not_followed() -> None:
    """A 302 would send the server to a host nobody checked, so it is a failure."""

    def redirect_elsewhere(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=302, headers={"location": "https://internal.example/"})

    with pytest.raises(PinterestUnavailable):
        _build_service(download_handler=redirect_elsewhere).download_pin_image(image_url=ORIGINAL_URL)


def test_a_missing_picture_is_pinterest_unavailable() -> None:
    """A 404 from Pinterest is reported, not stored."""

    def answer_not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=404)

    with pytest.raises(PinterestUnavailable):
        _build_service(download_handler=answer_not_found).download_pin_image(image_url=ORIGINAL_URL)


def test_a_picture_over_the_upload_limit_is_refused() -> None:
    """The download stops at the same size limit as an upload from the computer."""

    def answer_with_huge_file(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, content=b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1))

    with pytest.raises(PinterestUnavailable, match="too large"):
        _build_service(download_handler=answer_with_huge_file).download_pin_image(image_url=ORIGINAL_URL)


def test_a_network_failure_is_pinterest_unavailable() -> None:
    """A connection error is one sentence, not a 500."""

    def fail_to_connect(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route")

    with pytest.raises(PinterestUnavailable):
        _build_service(download_handler=fail_to_connect).download_pin_image(image_url=ORIGINAL_URL)
