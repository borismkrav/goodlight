"""HTTP route that searches Pinterest's public pins for the Pinterest panel.

`GET /api/pinterest/pins?query=golden hour&offset=0&pin_count=96` returns a batch of the
pictures that `PinterestService` finds, and the same request with a larger `offset`
returns the next batch. The panel shows them in a grid and asks for the next batch when
the person scrolls to the bottom. Its "Find similar" panels use the same route, with the
words of the chosen pin's description as the query. `GET /api/pinterest/image` sends a
pin's picture as a file download, for the menu's "Save image" item, which puts the
picture on the person's computer. Saving a pin on a plan's mood board is a route of
the mood board (`plan_reference_router.py`), because it changes the plan's references.
`main.py` stores one service on the app. The functions are plain `def`s so FastAPI
runs the blocking search and download on a worker thread.
"""

import mimetypes
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Query, Request, Response

from backend.pinterest.pinterest_service import PinterestService
from backend.schemas.pinterest_models import PinterestImageUrl, PinterestPinPage
from backend.schemas.plan_reference_models import clean_original_file_name

pinterest_router = APIRouter(prefix="/pinterest", tags=["Pinterest"])

DEFAULT_PIN_COUNT = 48
MAXIMUM_PIN_COUNT = 100
MAXIMUM_OFFSET = 2000
MAXIMUM_QUERY_LENGTH = 100


def pinterest_service_from_app(request: Request) -> PinterestService:
    """Return the `PinterestService` built when the process started.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide Pinterest service.
    """
    return request.app.state.pinterest_service


PinterestServiceDependency = Annotated[
    PinterestService, Depends(dependency=pinterest_service_from_app)
]


@pinterest_router.get(path="/pins", response_model=PinterestPinPage)
def search_pinterest_pins(
    *,
    query: Annotated[str, Query(min_length=1, max_length=MAXIMUM_QUERY_LENGTH)],
    pinterest_service: PinterestServiceDependency,
    offset: Annotated[int, Query(ge=0, le=MAXIMUM_OFFSET)] = 0,
    pin_count: Annotated[int, Query(ge=1, le=MAXIMUM_PIN_COUNT)] = DEFAULT_PIN_COUNT,
) -> PinterestPinPage:
    """Return a batch of the picture pins Pinterest's public search finds for the words typed.

    Args:
        query: The words to search for, at least one character.
        pinterest_service: The process-wide Pinterest service.
        offset: How many pins the panel already shows. 0 is a new search; a larger
            number asks for the pins after those. The limit stops a request from
            making the server read thousands of results to skip them.
        pin_count: How many pins to return, at most.

    Returns:
        The batch of pins and whether Pinterest may have more.

    Raises:
        PinterestUnavailable: Pinterest could not be searched (HTTP 502).
    """
    return pinterest_service.search_pins(
        query=query.strip(), offset=offset, pin_count=pin_count
    )


@pinterest_router.get(path="/image")
def download_pinterest_pin_image(
    *,
    image_url: Annotated[PinterestImageUrl, Query()],
    pinterest_service: PinterestServiceDependency,
) -> Response:
    """Send one pin's picture as a file the browser saves to the person's computer.

    The browser cannot read the bytes of a picture on Pinterest's host, and its
    `download` attribute is ignored for another site's address, so the server downloads
    the picture (`PinterestService.download_pin_image`) and sends it from here with
    `Content-Disposition: attachment`, which makes the browser save it as a file. The
    address is checked to be on Pinterest's picture host, as for saving a pin on the mood
    board, so the route cannot be used to fetch any other site. The picture is sent as
    Pinterest served it, not shrunk, because this is the person's own copy.

    Args:
        image_url: The pin's picture address on Pinterest's picture host.
        pinterest_service: The process-wide Pinterest service.

    Returns:
        The picture's bytes, named after the file on Pinterest.

    Raises:
        PinterestUnavailable: The picture could not be downloaded (HTTP 502).
    """
    image_bytes = pinterest_service.download_pin_image(image_url=image_url)
    file_name = clean_original_file_name(
        uploaded_file_name=urlsplit(url=image_url).path.split("/")[-1]
    )
    guessed_media_type, _ = mimetypes.guess_type(url=file_name)
    return Response(
        content=image_bytes,
        media_type=guessed_media_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
