"""Checks that `PhotonPlaceSearchService` turns a Photon reply into city and address suggestions.

A mock HTTP transport answers, so no request leaves the machine.
"""

import httpx

from backend.place.photon_place_search_service import PhotonPlaceSearchService

PHOTON_REPLY = {
    "features": [
        {"properties": {"name": "Miami", "state": "Florida", "country": "United States"}},
        {"properties": {"name": "Miami", "state": "Florida", "country": "United States"}},
        {"properties": {"name": "Miami Gardens", "state": "Florida", "country": "United States"}},
        {"properties": {"name": "Nameless Place"}},
    ]
}


ADDRESS_REPLY = {
    "features": [
        {
            "geometry": {"coordinates": [-80.2107, 25.7449]},
            "properties": {
                "osm_type": "W",
                "osm_id": 56469108,
                "name": "Vizcaya Museum and Gardens",
                "housenumber": "3251",
                "street": "South Miami Avenue",
                "postcode": "33129",
                "district": "Brickell",
                "city": "Miami",
                "state": "Florida",
                "country": "United States",
                "countrycode": "us",
            },
        },
        {
            "geometry": {"coordinates": [-80.2107, 25.7449]},
            "properties": {
                "name": "Vizcaya Museum and Gardens",
                "street": "South Miami Avenue",
                "housenumber": "3251",
                "postcode": "33129",
                "city": "Miami",
                "state": "Florida",
                "country": "United States",
                "countrycode": "us",
            },
        },
        {
            "geometry": {"coordinates": [-80.19, 25.77]},
            "properties": {
                "housenumber": "100",
                "street": "Biscayne Boulevard",
                "city": "Miami",
                "state": "Florida",
                "country": "United States",
                "countrycode": "us",
            },
        },
        {
            "geometry": {"coordinates": [-80.0, 25.0]},
            "properties": {"name": "Open Water", "country": "United States", "countrycode": "us"},
        },
    ]
}


def _service(
    *, requests_seen: list[httpx.Request], reply: dict = PHOTON_REPLY
) -> PhotonPlaceSearchService:
    """Build a service whose HTTP client answers with `reply`."""

    def answer(request: httpx.Request) -> httpx.Response:
        requests_seen.append(request)
        return httpx.Response(status_code=200, json=reply)

    return PhotonPlaceSearchService(
        http_client=httpx.Client(transport=httpx.MockTransport(handler=answer)),
        user_agent="test-agent",
    )


def test_search_keeps_each_city_once_and_skips_rows_without_a_country() -> None:
    """Photon repeats Miami and returns a row with no country; both are dropped."""
    requests_seen: list[httpx.Request] = []

    suggestions = _service(requests_seen=requests_seen).search_cities(query="Mia", limit=8)

    assert [suggestion.locality for suggestion in suggestions] == ["Miami", "Miami Gardens"]
    assert suggestions[0].administrative_area_level_1 == "Florida"
    assert requests_seen[0].url.params["layer"] == "city"
    assert requests_seen[0].headers["User-Agent"] == "test-agent"


def test_search_returns_nothing_for_a_single_character_without_a_request() -> None:
    """One letter matches too many places, so no request is sent."""
    requests_seen: list[httpx.Request] = []

    suggestions = _service(requests_seen=requests_seen).search_cities(query=" m ", limit=8)

    assert suggestions == []
    assert requests_seen == []


def test_address_search_builds_the_address_and_levels_and_keeps_each_place_once() -> None:
    """A landmark keeps its name, a plain address is named by street, and a result with no city is dropped."""
    requests_seen: list[httpx.Request] = []

    suggestions = _service(requests_seen=requests_seen, reply=ADDRESS_REPLY).search_addresses(
        query="3251 s mia", limit=8
    )

    assert [suggestion.place_name for suggestion in suggestions] == [
        "Vizcaya Museum and Gardens",
        "100 Biscayne Boulevard",
    ]
    landmark = suggestions[0]
    assert landmark.formatted_address == (
        "3251 South Miami Avenue, Miami, Florida 33129, United States"
    )
    assert landmark.provider_place_id == "W56469108"
    assert (landmark.latitude, landmark.longitude) == (25.7449, -80.2107)
    assert landmark.address.country_code == "US"
    assert landmark.address.sublocality == "Brickell"
    assert landmark.address.street_number == "3251"
    assert "layer" not in requests_seen[0].url.params


def test_address_search_returns_nothing_for_a_single_character_without_a_request() -> None:
    """One letter matches too many places, so no request is sent."""
    requests_seen: list[httpx.Request] = []

    suggestions = _service(requests_seen=requests_seen).search_addresses(query="m", limit=8)

    assert suggestions == []
    assert requests_seen == []


REVERSE_REPLY = {
    "features": [
        {
            "geometry": {"coordinates": [-21.9, 64.15]},
            "properties": {
                "name": "Hallgrimskirkja",
                "city": "Reykjavik",
                "state": "Capital Region",
                "country": "Iceland",
                "countrycode": "is",
            },
        }
    ]
}


def test_typed_coordinates_become_one_suggestion_at_that_point_with_the_nearest_place() -> None:
    """The point stays the typed one, the label is the coordinates, and the city comes from Photon's reverse lookup."""
    requests_seen: list[httpx.Request] = []

    suggestions = _service(requests_seen=requests_seen, reply=REVERSE_REPLY).search_addresses(
        query="64.1466, -21.9426", limit=8
    )

    assert len(suggestions) == 1
    suggestion = suggestions[0]
    assert suggestion.place_name == "64.1466, -21.9426"
    assert suggestion.formatted_address == (
        "64.1466, -21.9426, near Reykjavik, Capital Region, Iceland"
    )
    assert (suggestion.latitude, suggestion.longitude) == (64.1466, -21.9426)
    assert suggestion.address.locality == "Reykjavik"
    assert suggestion.address.country_code == "IS"
    assert requests_seen[0].url.path == "/reverse"
    assert requests_seen[0].url.params["lat"] == "64.1466"
    assert requests_seen[0].url.params["lon"] == "-21.9426"


def test_a_countryside_point_uses_the_county_as_its_locality() -> None:
    """A point with no city is stored under its county, so the pick can be saved."""
    reply = {
        "features": [
            {
                "properties": {
                    "county": "Lyngen",
                    "state": "Troms",
                    "country": "Norway",
                    "countrycode": "no",
                }
            }
        ]
    }

    suggestions = _service(requests_seen=[], reply=reply).search_addresses(
        query="69.6, 20.2", limit=8
    )

    assert [suggestion.address.locality for suggestion in suggestions] == ["Lyngen"]


def test_coordinates_in_open_water_give_no_suggestion() -> None:
    """A reverse lookup with no country cannot be stored, so the box says nothing matches."""
    reply = {"features": [{"properties": {"name": "Atlantic Ocean"}}]}

    assert _service(requests_seen=[], reply=reply).search_addresses(query="0.5, -30.5", limit=8) == []
    assert _service(requests_seen=[], reply={"features": []}).search_addresses(
        query="0.5, -30.5", limit=8
    ) == []


def test_address_results_that_share_no_word_with_the_query_are_dropped() -> None:
    """Photon answered "Lyngen Alps" with Miami addresses; none shares a word, so the list is empty."""
    suggestions = _service(requests_seen=[], reply=ADDRESS_REPLY).search_addresses(
        query="Lyngen Alps", limit=8
    )

    assert suggestions == []
