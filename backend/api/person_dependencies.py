"""FastAPI dependencies that read who is making a request, and their clock.

The browser stores the `person_id` of the profile the visitor chose and sends
it in the `X-Person-Id` header on every request. This module owns the two
dependencies every person-scoped route needs: the shared `UserService`, and
the id read from that header. Keeping them here means each router does not
repeat the header check, and a missing or unknown id fails the same way on
every route. `ClientClockDependency` reads the visitor's own time and timezone
from two more headers the browser sends, which the session and schedule routes
use to read "tomorrow" as the visitor means it.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request

from backend.schemas.models import ClientClock
from backend.user.user_service import UserService


def user_service_from_app(request: Request) -> UserService:
    """Return the `UserService` built when the process started.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide user service.
    """
    return request.app.state.user_service


UserServiceDependency = Annotated[
    UserService, Depends(dependency=user_service_from_app)
]


def person_id_from_header(
    *,
    user_service: UserServiceDependency,
    x_person_id: Annotated[UUID | None, Header()] = None,
) -> UUID:
    """Return the id in `X-Person-Id` after checking that the person exists.

    A route that reads or writes one person's data must know whose data it
    is. Checking the row here stops a stale id, such as a profile that was
    deleted, from creating plans or gear sessions under a person who is gone.

    Args:
        user_service: The process-wide user service.
        x_person_id: The `X-Person-Id` header value. FastAPI answers 422 when
            the value is not a UUID.

    Returns:
        The id of an existing person.

    Raises:
        HTTPException: 400 when the header is missing.
        PersonNotFound: No person has that id. The shared handler in
            `plan_error_handlers.py` answers it with 404.
    """
    if x_person_id is None:
        raise HTTPException(status_code=400, detail="X-Person-Id header is required")
    user_service.get_person(person_id=x_person_id)
    return x_person_id


PersonIdDependency = Annotated[UUID, Depends(dependency=person_id_from_header)]


def require_url_person_matches_header(
    *,
    person_id: UUID,
    header_person_id: PersonIdDependency,
) -> UUID:
    """Return the URL `person_id` when it is the person in `X-Person-Id`.

    The header is the profile the browser chose. A route whose path also
    names a person must not act on a different one, or one visitor could
    replace another person's profile. `GET /api/people` and
    `POST /api/people` stay open, because that is how a visitor gets an id,
    and `GET /api/people/{person_id}/photo` stays open, because an `<img>`
    tag cannot send the header.

    Args:
        person_id: The id in the URL.
        header_person_id: The id from `X-Person-Id`, already checked to exist.

    Returns:
        The URL id, which is the same person as the header.

    Raises:
        HTTPException: 403 when the two ids differ.
    """
    if person_id != header_person_id:
        raise HTTPException(
            status_code=403,
            detail="X-Person-Id does not match the person in the URL",
        )
    return person_id


UrlPersonIdDependency = Annotated[
    UUID, Depends(dependency=require_url_person_matches_header)
]


def client_clock_from_headers(
    *,
    x_client_time: Annotated[datetime | None, Header()] = None,
    x_client_timezone: Annotated[str | None, Header()] = None,
) -> ClientClock | None:
    """Return the visitor's current time and timezone from the request headers.

    The browser sends `X-Client-Time` (an ISO time with its UTC offset) and
    `X-Client-Timezone` (an IANA name) on every request. A request without
    both, such as a script calling the API, gets None, and the schedule
    service falls back to its own clock.

    Args:
        x_client_time: The `X-Client-Time` header. FastAPI answers 422 when
            the value is not a time.
        x_client_timezone: The `X-Client-Timezone` header.

    Returns:
        The visitor's clock, or None when either header is missing.
    """
    if x_client_time is None or not x_client_timezone:
        return None
    return ClientClock(local_time=x_client_time, timezone_name=x_client_timezone)


ClientClockDependency = Annotated[
    ClientClock | None, Depends(dependency=client_clock_from_headers)
]
