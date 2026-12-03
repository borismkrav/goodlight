"""Search Pinterest's public pins and download a pin's picture.

`PinterestService` is the one place that talks to Pinterest. Searching uses the
`pinterest-dl` library, which reads Pinterest's public web API (no login) and
returns pins with the address of each full-size picture. A search is read in
batches: the panel shows a first batch and asks for the next one when the person
scrolls to the bottom, and the service keeps the place in the results between
those requests (`SearchCursor`) so Pinterest is not asked for the same pins again. Downloading uses the
shared `httpx` client directly, and not the library's own downloader, because
the library writes files to disk and has no size limit.

Pinterest has no official API for this and can change its web API without
notice, so every failure on the Pinterest side becomes `PinterestUnavailable`,
which the route answers with 502 and a sentence the panel shows.
"""

import itertools
import logging
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterator
from urllib.parse import urlsplit

import httpx
from pinterest_dl import PinterestDL
from pinterest_dl.domain.media import PinterestMedia

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.schemas.pinterest_models import PinterestPin, PinterestPinPage

PINTEREST_SEARCH_TIMEOUT_SECONDS = 10
PINTEREST_IMAGE_TIMEOUT_SECONDS = 15.0

# Pinterest keeps the same picture at several widths under one path prefix. The
# search returns the `originals` copy, which can be several megabytes, so the
# grid asks for the 474-pixel-wide copy instead.
ORIGINAL_IMAGE_PATH_PREFIX = "/originals/"
THUMBNAIL_IMAGE_PATH_PREFIX = "/474x/"

# How many searches the service keeps open at once. Each one holds Pinterest's place in
# its results (see `SearchCursor`), so a person scrolling can ask for the next batch
# without Pinterest being asked for the earlier ones again. The oldest one is closed
# when another search needs the room. The panel can stack up to 10 "similar pictures"
# panels, and each one is a search of its own, so 12 leaves room for those and the
# person's own search.
MAXIMUM_OPEN_SEARCHES = 12

logger = logging.getLogger(name=__name__)


class PinterestUnavailable(Exception):
    """Raised when Pinterest could not be searched or a pin's picture could not be downloaded.

    The route returns this as HTTP 502, because the fault is on the far side of
    the server's own request.

    Attributes:
        detail: What went wrong, written for the screen.
    """

    def __init__(self, detail: str) -> None:
        """Keep the sentence the panel shows.

        Args:
            detail: What went wrong.
        """
        self.detail = detail
        super().__init__(detail)


def iterate_media_with_pinterest_dl(*, query: str) -> Iterator[PinterestMedia]:
    """Ask the `pinterest-dl` library for Pinterest's public search results, one pin at a time.

    The library asks Pinterest for the next batch of results only when the caller
    reads past the end of the previous one, so the caller can stop and continue later.
    This is the only call into the library. `PinterestService` receives it in its
    constructor, so a test replaces it and runs with no network.

    Args:
        query: The words to search for.

    Returns:
        An iterator over the pins, including video pins, in Pinterest's order. It
        ends when Pinterest has no more results.
    """
    return PinterestDL.with_api(timeout=PINTEREST_SEARCH_TIMEOUT_SECONDS).iter_search(
        query=query,
        min_resolution=(0, 0),
        delay=0.2,
    )


def build_thumbnail_url(*, image_url: str) -> str:
    """Turn a pin's `originals` picture address into the address of its 474-pixel copy.

    The copy is always a JPEG, so the file ending changes too. An address that
    is not under `/originals/` is returned as it is, so the grid still shows
    the picture, only at full size.

    Args:
        image_url: The full-size picture address from the search.

    Returns:
        The address of the smaller copy, or `image_url` when there is none.
    """
    parts = urlsplit(url=image_url)
    if not parts.path.startswith(ORIGINAL_IMAGE_PATH_PREFIX):
        return image_url
    path_without_ending = parts.path.rsplit(".", maxsplit=1)[0]
    thumbnail_path = path_without_ending.replace(
        ORIGINAL_IMAGE_PATH_PREFIX, THUMBNAIL_IMAGE_PATH_PREFIX, 1
    )
    return f"{parts.scheme}://{parts.netloc}{thumbnail_path}.jpg"


class SearchCursor:
    """Pinterest's place in the results of one search, so the next batch continues from it.

    Pinterest returns results in batches and each batch carries a token (a bookmark)
    for the next one. The library keeps those tokens inside the iterator, so the
    iterator is what has to be kept to continue a search. Starting over instead would
    ask Pinterest for every earlier batch again, which gets slower with every batch
    the person scrolls through.

    Attributes:
        pin_iterator: The library's iterator over the search results.
        delivered_pin_count: How many picture pins have been taken from the iterator
            and given to callers. A request for "the pins after the first 96" continues
            this cursor only when this number is 96.
        is_exhausted: True once the iterator has no more results.
        lock: Held while the iterator is read. A person can have the same search
            open in two tabs, and an iterator must not be read by two threads at once.
    """

    def __init__(self, *, pin_iterator: Iterator[PinterestMedia]) -> None:
        """Start at the first result.

        Args:
            pin_iterator: The library's iterator over the search results.
        """
        self.pin_iterator = pin_iterator
        self.delivered_pin_count = 0
        self.is_exhausted = False
        self.lock = threading.Lock()

    def restart(self, *, pin_iterator: Iterator[PinterestMedia]) -> None:
        """Go back to the first result with a new iterator, keeping the same lock.

        Args:
            pin_iterator: A new iterator over the same search.
        """
        self.pin_iterator = pin_iterator
        self.delivered_pin_count = 0
        self.is_exhausted = False


class PinterestService:
    """Search Pinterest in batches and download pin pictures, with the network calls injected.

    The class is built once in `main.py`. The search function and the HTTP client are
    passed in so a test can replace them: one is the library's network search and the
    other sends the download request. It keeps the last `MAXIMUM_OPEN_SEARCHES` searches
    open (`SearchCursor`), by their words, so scrolling gets the next batch quickly.
    """

    def __init__(
        self,
        *,
        http_client: httpx.Client,
        iterate_media: Callable[..., Iterator[PinterestMedia]],
    ) -> None:
        """Keep the two collaborators the methods call and start with no open searches.

        Args:
            http_client: Sends the request that downloads a pin's picture.
            iterate_media: Starts a search. It takes `query` and returns an iterator over
                pins; `main.py` passes `iterate_media_with_pinterest_dl`.
        """
        self._http_client = http_client
        self._iterate_media = iterate_media
        self._open_searches: OrderedDict[str, SearchCursor] = OrderedDict()
        self._open_searches_lock = threading.Lock()

    def search_pins(self, *, query: str, offset: int, pin_count: int) -> PinterestPinPage:
        """Return the next batch of picture pins Pinterest finds for the words typed.

        `offset` is how many pins the caller already has. When the service still holds
        the search at exactly that place, it continues from there and Pinterest is asked
        only for the new batch. Otherwise (the first batch, a search closed to make room,
        or the server restarted) it starts the search again and skips the first `offset`
        pins, so the caller gets the same pins either way and never a repeat.

        Video pins are left out, because the mood board stores pictures only, and they
        do not count toward `pin_count`.

        Args:
            query: The words to search for.
            offset: How many picture pins the caller already has. 0 starts a new search.
            pin_count: How many picture pins to return, at most.

        Returns:
            The batch, and whether Pinterest may have more.

        Raises:
            PinterestUnavailable: Pinterest could not be reached or answered in a way
                the library could not read. The search is closed, so a retry starts clean.
        """
        search_cursor = self._find_or_open_search(query=query, offset=offset)
        with search_cursor.lock:
            try:
                if search_cursor.delivered_pin_count != offset:
                    has_read_pins = search_cursor.delivered_pin_count > 0
                    if has_read_pins:
                        search_cursor.restart(pin_iterator=self._iterate_media(query=query))
                    self._take_picture_pins(search_cursor=search_cursor, pin_count=offset)
                pins = self._take_picture_pins(search_cursor=search_cursor, pin_count=pin_count)
            except Exception as search_failure:
                # The library raises its own errors and the `requests` library's, and
                # either one means the same thing to the person: try again.
                logger.warning("Pinterest search for %r failed: %r", query, search_failure)
                self._close_search(query=query)
                raise PinterestUnavailable(
                    detail="Pinterest could not be searched right now. Try again in a moment."
                ) from search_failure
            return PinterestPinPage(pins=pins, has_more=not search_cursor.is_exhausted)

    def _find_or_open_search(self, *, query: str, offset: int) -> SearchCursor:
        """Return the open search for these words, or open a new one when asked to start over.

        A request with offset 0 is a new search and replaces any open one, so the same
        words searched again begin at the top. The newest search is kept last, and the
        oldest is closed when more than `MAXIMUM_OPEN_SEARCHES` are open.

        Args:
            query: The words to search for.
            offset: How many picture pins the caller already has.

        Returns:
            The search's cursor, either the one that was open or a new one.
        """
        with self._open_searches_lock:
            open_search = self._open_searches.get(query)
            if open_search is None or offset == 0:
                open_search = self._start_search(query=query)
                self._open_searches[query] = open_search
            self._open_searches.move_to_end(query)
            while len(self._open_searches) > MAXIMUM_OPEN_SEARCHES:
                self._open_searches.popitem(last=False)
            return open_search

    def _start_search(self, *, query: str) -> SearchCursor:
        """Start a search at its first result.

        Args:
            query: The words to search for.

        Returns:
            A cursor that has delivered no pins yet.
        """
        return SearchCursor(pin_iterator=self._iterate_media(query=query))

    def _close_search(self, *, query: str) -> None:
        """Forget the open search for these words, so the next request starts it again.

        Args:
            query: The words of the search to close. Nothing happens when none is open.
        """
        with self._open_searches_lock:
            self._open_searches.pop(query, None)

    def _take_picture_pins(
        self, *, search_cursor: SearchCursor, pin_count: int
    ) -> list[PinterestPin]:
        """Read the next `pin_count` picture pins from the search and move its place forward.

        Video pins are read and dropped without counting. The search is marked
        exhausted when the library's iterator ends before `pin_count` pins were found.

        Args:
            search_cursor: The search to read from. The caller holds its lock.
            pin_count: How many picture pins to read, at most.

        Returns:
            The pins read, fewer than `pin_count` when the results ran out.
        """
        picture_media = itertools.islice(
            (media for media in search_cursor.pin_iterator if media.video_stream is None),
            pin_count,
        )
        pins = [_build_pin(media=media) for media in picture_media]
        search_cursor.delivered_pin_count += len(pins)
        if len(pins) < pin_count:
            search_cursor.is_exhausted = True
        return pins

    def download_pin_image(self, *, image_url: str) -> bytes:
        """Download one pin picture, refusing a redirect or a file over the upload limit.

        A redirect is not followed. The address was checked to be on Pinterest's
        picture host, and following a redirect would let a response send the
        server to a host nobody checked. The body is read in pieces and stopped
        once it passes `MAX_IMAGE_UPLOAD_BYTES`, so a huge file is never held
        whole in memory.

        Args:
            image_url: A picture address on Pinterest's picture host. The
                caller has validated it (`SavePinterestPinBody`).

        Returns:
            The picture's bytes, in whatever format Pinterest served.

        Raises:
            PinterestUnavailable: The download failed, was answered with
                anything but 200, or was larger than the upload limit.
        """
        try:
            with self._http_client.stream(
                method="GET",
                url=image_url,
                follow_redirects=False,
                timeout=PINTEREST_IMAGE_TIMEOUT_SECONDS,
            ) as response:
                if response.status_code != 200:
                    raise PinterestUnavailable(
                        detail="Pinterest did not send that picture. Try another pin."
                    )
                downloaded_chunks: list[bytes] = []
                downloaded_byte_count = 0
                for chunk in response.iter_bytes():
                    downloaded_byte_count += len(chunk)
                    if downloaded_byte_count > MAX_IMAGE_UPLOAD_BYTES:
                        raise PinterestUnavailable(
                            detail="That picture is too large to save."
                        )
                    downloaded_chunks.append(chunk)
        except httpx.HTTPError as download_failure:
            logger.warning("Pinterest picture download failed: %r", download_failure)
            raise PinterestUnavailable(
                detail="The picture could not be downloaded. Try again in a moment."
            ) from download_failure
        return b"".join(downloaded_chunks)


def _build_pin(*, media: PinterestMedia) -> PinterestPin:
    """Convert one library result into the pin the panel shows.

    Args:
        media: One search result from the `pinterest-dl` library.

    Returns:
        The same pin with its smaller grid address and its size in pixels.
    """
    width_px, height_px = media.resolution
    return PinterestPin(
        pin_id=str(media.id),
        thumbnail_url=build_thumbnail_url(image_url=media.src),
        image_url=media.src,
        pin_url=media.origin or "",
        alt_text=media.alt or "",
        width_px=width_px,
        height_px=height_px,
    )
