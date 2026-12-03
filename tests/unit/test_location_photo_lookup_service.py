"""Checks the Wikimedia Commons lookups for a place photo and a city photo.

The HTTP client is a mock transport, so these tests do not call Commons. Each
test records the search each request asked for, which shows the order the
service tries them in.
"""

import httpx
import pytest

from backend.plan.location_photo_lookup_service import (
    LocationPhotoLookupService,
    build_wikimedia_user_agent_from_env,
)


def _commons_page(*, thumbnail_url: str) -> dict:
    """Build a Commons query response with one file page."""
    return {
        "query": {
            "pages": {
                "1": {"imageinfo": [{"thumburl": thumbnail_url, "url": "https://full.test/x.jpg"}]}
            }
        }
    }


def _service(
    *, answers: dict[str, str | None]
) -> tuple[LocationPhotoLookupService, list[dict[str, str]]]:
    """Build the service over a Commons fake and return the requests it received.

    Args:
        answers: Commons `generator` to the thumbnail it returns, or None for no file.
            A title search is keyed by `search:<text>`, a coordinate search by `geosearch`.

    Returns:
        The service and the query parameters of every request, in order.
    """
    requests: list[dict[str, str]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        parameters = dict(request.url.params)
        requests.append(parameters)
        key = (
            f"search:{parameters['gsrsearch']}"
            if parameters["generator"] == "search"
            else "geosearch"
        )
        thumbnail_url = answers.get(key)
        if thumbnail_url is None:
            return httpx.Response(status_code=200, json={"batchcomplete": ""})
        return httpx.Response(status_code=200, json=_commons_page(thumbnail_url=thumbnail_url))

    service = LocationPhotoLookupService(
        user_agent="goodlight_tests",
        http_client=httpx.Client(transport=httpx.MockTransport(handler=answer))
    )
    return service, requests


def test_city_photo_uses_the_skyline_title_search_first() -> None:
    """A city is searched as "<city> skyline", and a hit skips the coordinate search."""
    service, requests = _service(answers={"search:Lisbon skyline": "https://thumb.test/lisbon.jpg"})

    photo_url = service.photo_for_city(latitude=38.72, longitude=-9.14, city_name="Lisbon")

    assert photo_url == "https://thumb.test/lisbon.jpg"
    assert [request["generator"] for request in requests] == ["search"]


def test_city_photo_falls_back_to_the_wide_coordinate_search() -> None:
    """With no skyline file, the 10 km search around the city point is used."""
    service, requests = _service(answers={"geosearch": "https://thumb.test/near.jpg"})

    photo_url = service.photo_for_city(latitude=38.72, longitude=-9.14, city_name="Lisbon")

    assert photo_url == "https://thumb.test/near.jpg"
    assert [request["generator"] for request in requests] == ["search", "geosearch"]
    assert requests[1]["ggsradius"] == "10000"


def test_city_photo_is_none_when_commons_has_nothing() -> None:
    """No skyline file and nothing near the point is a normal miss."""
    service, _ = _service(answers={})

    assert service.photo_for_city(latitude=0.0, longitude=0.0, city_name="Nowhere") is None


def test_place_photo_tries_near_then_wide_then_the_name() -> None:
    """A landmark is searched at 1 km, then 10 km, then by title."""
    service, requests = _service(answers={"search:Vizcaya": "https://thumb.test/vizcaya.jpg"})

    photo_url = service.photo_for_place(latitude=25.74, longitude=-80.21, place_name="Vizcaya")

    assert photo_url == "https://thumb.test/vizcaya.jpg"
    assert [request.get("ggsradius", "title") for request in requests] == ["1000", "10000", "title"]


def test_user_agent_includes_the_contact_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Wikimedia needs a contact in the header, so the setting is appended to the app name."""
    monkeypatch.setenv("WIKIMEDIA_CONTACT", "photos@example.com")

    user_agent = build_wikimedia_user_agent_from_env()

    assert user_agent == "goodlight/1.0 (photos@example.com)"


def test_user_agent_without_a_contact_is_the_bare_application_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing setting does not stop the app; the header just has no contact."""
    monkeypatch.setenv("WIKIMEDIA_CONTACT", "")

    user_agent = build_wikimedia_user_agent_from_env()

    assert user_agent == "goodlight/1.0"
