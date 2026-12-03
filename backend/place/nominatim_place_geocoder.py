"""Call OpenStreetMap Nominatim through geopy and return `PlaceMatch` rows.

`NominatimPlaceGeocoder` is the only module that imports geopy, and the only
module that knows Nominatim's address keys. It translates those keys into
Google's address component names (`locality`, `sublocality`, `neighborhood`,
and so on) on `PlaceAddress`, so `PlaceResolutionService` reads one set of
names whichever geocoder answered. Nominatim requires a
User-Agent and at most one request per second, so this class waits between
calls.
"""

import threading
import time
from typing import Any

from geopy.geocoders import Nominatim
from geopy.location import Location

from backend.schemas.models import PlaceAddress, PlaceMatch, PlaceViewport

_MINIMUM_SECONDS_BETWEEN_REQUESTS = 1.0

# Nominatim keys for each Google address level, most preferred first. The
# first key the address has wins. Nominatim names the same level differently
# from place to place: a city is `city`, `town`, `village`, or `municipality`,
# and a state is `state` in the United States and `region` elsewhere.
_LOCALITY_KEYS = ("city", "town", "village", "municipality")
_ADMINISTRATIVE_AREA_LEVEL_1_KEYS = ("state", "region", "province")
_ADMINISTRATIVE_AREA_LEVEL_2_KEYS = ("county", "state_district")
_NEIGHBORHOOD_KEYS = ("neighbourhood", "quarter")


def _find_first_address_value(
    *, address: dict[str, str], address_keys: tuple[str, ...]
) -> str | None:
    """Return the value of the first key in `address_keys` that the address has.

    Args:
        address: The Nominatim address, with string values only.
        address_keys: The Nominatim keys for one address level, most preferred first.

    Returns:
        The value, or None when the address has none of the keys.
    """
    for address_key in address_keys:
        address_value = address.get(address_key)
        if address_value:
            return address_value
    return None


def translate_nominatim_address(*, address: dict[str, str]) -> PlaceAddress:
    """Translate a Nominatim address into Google's address component names.

    Most levels map one key to one key, with a fallback list where Nominatim
    uses several words for one level. The borough level needs a rule:
    Nominatim puts Brooklyn in `suburb`, but in London it puts the borough in
    `borough` and a smaller area such as Whitechapel in `suburb`. So
    `sublocality` is `borough` when the address has one and `suburb`
    otherwise. When `borough` was used, `suburb` is the smaller area, and it
    becomes `neighborhood` unless the address already has a `neighbourhood`
    or `quarter`.

    `city_district` is the last fallback for `sublocality`, used only when
    the address has neither `borough` nor `suburb`. Lisbon files the
    district Belém there and nothing else, and without it Belém came back as
    Lisbon with no area, so the lookup could not see that it matched "Belem".
    It cannot come first, because New York fills `city_district` with the
    county (Kings County) above the borough Brooklyn in `suburb`.

    Args:
        address: The Nominatim address, with string values only.

    Returns:
        The same address under Google's names. The country code is uppercase.
    """
    borough = address.get("borough")
    suburb = address.get("suburb")
    sublocality = borough or suburb or address.get("city_district")
    neighborhood = _find_first_address_value(
        address=address, address_keys=_NEIGHBORHOOD_KEYS
    )
    suburb_is_smaller_than_borough = borough is not None and suburb is not None
    if neighborhood is None and suburb_is_smaller_than_borough:
        neighborhood = suburb
    country_code = address.get("country_code")
    if country_code is not None:
        country_code = country_code.upper()
    return PlaceAddress(
        country=address.get("country"),
        country_code=country_code,
        administrative_area_level_1=_find_first_address_value(
            address=address, address_keys=_ADMINISTRATIVE_AREA_LEVEL_1_KEYS
        ),
        administrative_area_level_2=_find_first_address_value(
            address=address, address_keys=_ADMINISTRATIVE_AREA_LEVEL_2_KEYS
        ),
        locality=_find_first_address_value(address=address, address_keys=_LOCALITY_KEYS),
        sublocality=sublocality,
        neighborhood=neighborhood,
        route=address.get("road"),
        street_number=address.get("house_number"),
        postal_code=address.get("postcode"),
    )


def _build_viewport_from_bounding_box(*, bounding_box: Any) -> PlaceViewport | None:
    """Turn Nominatim's `boundingbox` into a `PlaceViewport`.

    Nominatim sends the box as four strings in the order south latitude,
    north latitude, west longitude, east longitude. Anything else, such as a
    missing box, becomes None instead of a wrong rectangle.

    Args:
        bounding_box: The `boundingbox` value from the raw Nominatim result.

    Returns:
        The viewport, or None when the box is missing or malformed.
    """
    if not isinstance(bounding_box, list) or len(bounding_box) != 4:
        return None
    try:
        south_latitude = float(bounding_box[0])
        north_latitude = float(bounding_box[1])
        west_longitude = float(bounding_box[2])
        east_longitude = float(bounding_box[3])
    except (TypeError, ValueError):
        return None
    return PlaceViewport(
        low_latitude=south_latitude,
        low_longitude=west_longitude,
        high_latitude=north_latitude,
        high_longitude=east_longitude,
    )


def _build_provider_place_id(*, raw_location: dict[str, Any]) -> str | None:
    """Build Nominatim's id for a place as `<osm_type>/<osm_id>`, such as `way/56469108`.

    OpenStreetMap ids are only unique within one object type (node, way, or
    relation), so the type is part of the id.

    Args:
        raw_location: The raw Nominatim result.

    Returns:
        The id, or None when the result has no type or no id.
    """
    osm_type = raw_location.get("osm_type")
    osm_id = raw_location.get("osm_id")
    if not osm_type or osm_id is None:
        return None
    return f"{osm_type}/{osm_id}"


def _read_place_types(*, raw_location: dict[str, Any]) -> list[str]:
    """Return Nominatim's `class` and `type` for a place, such as `man_made` and `bridge`.

    geopy asks Nominatim for its `json` format, which names the category
    `class`. The newer `jsonv2` format calls the same value `category`.

    Args:
        raw_location: The raw Nominatim result.

    Returns:
        The words that are present, in that order.
    """
    place_types: list[str] = []
    for type_key in ("class", "type"):
        type_value = raw_location.get(type_key)
        if isinstance(type_value, str) and type_value:
            place_types.append(type_value)
    return place_types


class NominatimPlaceGeocoder:
    """Search Nominatim and convert each hit into a `PlaceMatch`.

    `addressdetails` is requested so the address includes every level from
    the street to the country. Results are returned in Nominatim's list
    order. Ranking is left to `PlaceResolutionService`.
    """

    def __init__(self, *, user_agent: str) -> None:
        """Store the User-Agent Nominatim requires on every request.

        The geocoder object is created here. The first network call happens
        in `search`, not in this constructor.

        Args:
            user_agent: A string that identifies this application to Nominatim.
        """
        self._geolocator = Nominatim(user_agent=user_agent, timeout=10)
        self._last_request_at_monotonic: float | None = None
        # One geocoder is shared by every worker thread. The lock keeps two
        # searches from both passing the one-request-per-second wait.
        self._rate_limit_lock = threading.Lock()

    def search(self, *, query: str) -> list[PlaceMatch]:
        """Return every Nominatim match for `query`.

        The call asks for English address fields and full address details.
        A missing result becomes an empty list. The method waits until one
        second has passed since the previous call, because Nominatim rejects
        a faster rate.

        Args:
            query: The place text to look up.

        Returns:
            One `PlaceMatch` per Nominatim result, in response order.
        """
        with self._rate_limit_lock:
            self._wait_for_rate_limit()
            locations = self._geolocator.geocode(
                query=query,
                exactly_one=False,
                addressdetails=True,
                language="en",
            )
            self._last_request_at_monotonic = time.monotonic()
        if locations is None:
            return []
        if not isinstance(locations, list):
            locations = [locations]
        place_matches: list[PlaceMatch] = []
        for location in locations:
            place_matches.append(self._place_match(location=location))
        return place_matches

    def _wait_for_rate_limit(self) -> None:
        """Sleep until a second has passed since the previous Nominatim call.

        The first call does not sleep. A shorter gap would violate Nominatim's
        usage policy and can cause the next request to be refused.
        """
        if self._last_request_at_monotonic is None:
            return
        elapsed_seconds = time.monotonic() - self._last_request_at_monotonic
        remaining_seconds = _MINIMUM_SECONDS_BETWEEN_REQUESTS - elapsed_seconds
        if remaining_seconds > 0:
            time.sleep(remaining_seconds)

    def _place_match(self, *, location: Location) -> PlaceMatch:
        """Copy one geopy `Location` into a `PlaceMatch`.

        A missing address, or an address that is not a dictionary, becomes an
        empty dictionary so `.items()` is not called on the wrong type.
        Address values that are not strings are dropped. The importance
        defaults to zero when Nominatim omits it, so a match that does
        include the number still ranks above it. A blank `name` becomes None,
        because a road segment or a house has no name of its own.

        Args:
            location: One result from `geocode`.

        Returns:
            The match the resolution service can rank and store.
        """
        raw_location = location.raw
        address = raw_location.get("address") or {}
        if not isinstance(address, dict):
            address = {}
        string_address = {
            key: value
            for key, value in address.items()
            if isinstance(key, str) and isinstance(value, str)
        }
        importance = raw_location.get("importance", 0.0)
        display_name = raw_location.get("name") or None
        return PlaceMatch(
            provider="nominatim",
            provider_place_id=_build_provider_place_id(raw_location=raw_location),
            display_name=display_name,
            formatted_address=raw_location.get("display_name"),
            importance=float(importance),
            latitude=location.latitude,
            longitude=location.longitude,
            viewport=_build_viewport_from_bounding_box(
                bounding_box=raw_location.get("boundingbox")
            ),
            place_types=_read_place_types(raw_location=raw_location),
            address=translate_nominatim_address(address=string_address),
        )
