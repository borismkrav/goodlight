"""Suggest cities and addresses while a person types, using the Photon search API.

`PhotonPlaceSearchService` calls Photon (https://photon.komoot.io), a free
search service built on OpenStreetMap data that answers partial words, such as
`mia` or `3251 s mia`. The profile screen and the Enter Location box on the
plan Overview need that: Nominatim, which `PlaceResolutionService` uses,
answers complete place names and is limited to one request per second, so it
cannot back a fill-as-you-type field. City suggestions carry the locality (the
city or town), `administrative_area_level_1` (the state in the United States),
and the country, which are the three fields stored on `planner.person`.
Address suggestions carry the full address, split into levels, so a picked
address can be stored as a landmark on a plan. Typed coordinates are answered
with one suggestion at that point, named after Photon's reverse lookup of the
nearest place, and results that share no word with the query are dropped.
"""

import logging

import httpx

from backend.place.coordinate_text import CoordinatePair, parse_coordinate_pair
from backend.place.place_names import place_text_contains_a_meaningful_query_word
from backend.schemas.gear_models import CitySuggestion
from backend.schemas.models import AddressSuggestion, PlaceAddress

PHOTON_SEARCH_URL = "https://photon.komoot.io/api/"
PHOTON_REVERSE_URL = "https://photon.komoot.io/reverse"
PHOTON_TIMEOUT_SECONDS = 5.0
MINIMUM_QUERY_CHARACTERS = 2

logger = logging.getLogger(name=__name__)


def _build_street_line(*, properties: dict[str, str]) -> str | None:
    """Join the house number and street, such as `3251 South Miami Avenue`.

    Photon returns the two as separate properties. The house number is put
    first, which is how addresses are written in the United States.

    Args:
        properties: The `properties` object of one Photon feature.

    Returns:
        The street line, or None when the feature has no street.
    """
    street = properties.get("street")
    if not street:
        return None
    house_number = properties.get("housenumber")
    if not house_number:
        return street
    return f"{house_number} {street}"


def _build_formatted_address(*, properties: dict[str, str], street_line: str | None) -> str:
    """Write the full address as one line, such as `3251 South Miami Avenue, Miami, Florida 33129, United States`.

    Photon sends no ready-made address line, so the parts are joined here. A
    missing part is left out, and the postcode follows the state because that
    is how a US address reads.

    Args:
        properties: The `properties` object of one Photon feature.
        street_line: The house number and street, or None.

    Returns:
        The address line without the place's own name.
    """
    state_and_postcode_parts = [properties.get("state"), properties.get("postcode")]
    state_and_postcode = " ".join(part for part in state_and_postcode_parts if part)
    address_parts = [
        street_line,
        properties.get("city"),
        state_and_postcode,
        properties.get("country"),
    ]
    return ", ".join(part for part in address_parts if part)


def _build_address_suggestion(*, feature: dict) -> AddressSuggestion | None:
    """Turn one Photon feature into an address suggestion, or None when it cannot be stored.

    Photon's `district` is a borough such as Brooklyn and its `locality`
    is a smaller named area, so they become `sublocality` and
    `neighborhood`. The place is named after the feature's own name, and a
    plain address with no name is named after its house number and street.

    Args:
        feature: One entry of Photon's `features` list.

    Returns:
        The suggestion, or None when the feature lacks a name or street, a
        point, a city, or a country.
    """
    properties = feature.get("properties", {})
    coordinates = feature.get("geometry", {}).get("coordinates", [])
    street_line = _build_street_line(properties=properties)
    place_name = properties.get("name") or street_line
    has_required_parts = (
        place_name
        and len(coordinates) == 2
        and properties.get("city")
        and properties.get("country")
        and properties.get("countrycode")
    )
    if not has_required_parts:
        return None
    longitude, latitude = coordinates
    osm_type = properties.get("osm_type")
    osm_id = properties.get("osm_id")
    provider_place_id = f"{osm_type}{osm_id}" if osm_type and osm_id else None
    return AddressSuggestion(
        place_name=place_name,
        formatted_address=_build_formatted_address(
            properties=properties, street_line=street_line
        ),
        latitude=latitude,
        longitude=longitude,
        provider_place_id=provider_place_id,
        address=PlaceAddress(
            country=properties["country"],
            country_code=properties["countrycode"].upper(),
            administrative_area_level_1=properties.get("state"),
            administrative_area_level_2=properties.get("county"),
            locality=properties["city"],
            sublocality=properties.get("district"),
            neighborhood=properties.get("locality"),
            route=properties.get("street"),
            street_number=properties.get("housenumber"),
            postal_code=properties.get("postcode"),
        ),
    )


def _format_coordinate_degrees(*, degrees: float) -> str:
    """Write degrees with at most six decimals and no trailing zeros, such as `-21.9426`."""
    return f"{degrees:.6f}".rstrip("0").rstrip(".")


def _build_coordinate_suggestion(
    *, coordinates: CoordinatePair, reverse_feature: dict
) -> AddressSuggestion | None:
    """Turn the place Photon found nearest to typed coordinates into a suggestion at those coordinates.

    The suggestion keeps the point the person typed, not the point of the
    nearest place, and is named after the coordinates. `PlaceResolutionService.store_picked_place`
    needs a locality and a country to store a place, and a point in the
    countryside often has no city, so the county, then the state, stands in
    as the locality. A point with no country, such as open sea, cannot be stored
    and gives None.

    Args:
        coordinates: The point the person typed.
        reverse_feature: The nearest feature in Photon's reverse reply.

    Returns:
        The suggestion, or None when the nearest feature has no country or
        no locality to store the point under.
    """
    properties = reverse_feature.get("properties", {})
    locality = properties.get("city") or properties.get("county") or properties.get("state")
    if not locality or not properties.get("country") or not properties.get("countrycode"):
        return None
    coordinate_label = (
        f"{_format_coordinate_degrees(degrees=coordinates.latitude)}, "
        f"{_format_coordinate_degrees(degrees=coordinates.longitude)}"
    )
    nearby_address = _build_formatted_address(
        properties={**properties, "city": locality}, street_line=None
    )
    return AddressSuggestion(
        place_name=coordinate_label,
        formatted_address=f"{coordinate_label}, near {nearby_address}",
        latitude=coordinates.latitude,
        longitude=coordinates.longitude,
        address=PlaceAddress(
            country=properties["country"],
            country_code=properties["countrycode"].upper(),
            administrative_area_level_1=properties.get("state"),
            administrative_area_level_2=properties.get("county"),
            locality=locality,
            sublocality=properties.get("district"),
            neighborhood=properties.get("locality"),
            postal_code=properties.get("postcode"),
        ),
    )


class PhotonPlaceSearchService:
    """Search Photon for the cities and addresses that start with the text typed so far, or sit at typed coordinates."""

    def __init__(self, *, http_client: httpx.Client, user_agent: str) -> None:
        """Keep the HTTP client and the User-Agent Photon asks callers to send.

        Args:
            http_client: The client used for every request. Tests pass one
                with a mock transport so no network is used.
            user_agent: A string that identifies this application to Photon.
        """
        self._http_client = http_client
        self._user_agent = user_agent

    def search_cities(self, *, query: str, limit: int) -> list[CitySuggestion]:
        """Return up to `limit` distinct cities that match `query`.

        A query shorter than `MINIMUM_QUERY_CHARACTERS` returns an empty list
        without a request, because one letter matches thousands of places and
        a field fires a request on every keystroke. Photon can return the
        same city more than once, for example as a city and as a district, so
        suggestions with the same city, state, and country are kept once.

        Args:
            query: The text typed so far.
            limit: The most suggestions to return.

        Returns:
            Suggestions in Photon's relevance order.
        """
        trimmed_query = query.strip()
        if len(trimmed_query) < MINIMUM_QUERY_CHARACTERS:
            return []
        features = self._find_features(
            url=PHOTON_SEARCH_URL,
            search_parameters={
                "q": trimmed_query,
                "layer": "city",
                "lang": "en",
                "limit": limit * 2,
            },
        )
        suggestions: list[CitySuggestion] = []
        seen_keys: set[tuple[str, str, str]] = set()
        for feature in features:
            properties = feature.get("properties", {})
            city_name = properties.get("name")
            country_name = properties.get("country")
            if not city_name or not country_name:
                continue
            state_name = properties.get("state", "")
            suggestion_key = (city_name.lower(), state_name.lower(), country_name.lower())
            if suggestion_key in seen_keys:
                continue
            seen_keys.add(suggestion_key)
            suggestions.append(
                CitySuggestion(
                    locality=city_name,
                    administrative_area_level_1=state_name,
                    country=country_name,
                )
            )
            if len(suggestions) == limit:
                break
        return suggestions

    def search_addresses(self, *, query: str, limit: int) -> list[AddressSuggestion]:
        """Return up to `limit` distinct addresses and landmarks that match `query`.

        Text that is a coordinate pair, such as `64.1466, -21.9426`, returns
        one suggestion at that point (`_find_address_of_coordinates`), because
        a name search cannot match numbers and would offer unrelated places.

        For any other text, a result is kept only when it has a name or a
        street to call it by, a point, a city, and a country.
        `PlaceResolutionService.store_picked_place` needs the city and the
        country to store the place, so offering a result without them would
        let the person pick something that cannot be saved. A result is also
        dropped when it shares no meaningful word with the query
        (`place_text_contains_a_meaningful_query_word`): Photon always
        answers with its nearest guesses, so "Lyngen Alps" returned addresses
        in Alaska. Photon can return the same place twice, so results with the
        same name and address are kept once.

        Args:
            query: The text typed so far.
            limit: The most suggestions to return.

        Returns:
            Suggestions in Photon's relevance order. A query shorter than
            `MINIMUM_QUERY_CHARACTERS` returns an empty list without a request,
            and so does a query none of whose results pass the checks above.
        """
        trimmed_query = query.strip()
        if len(trimmed_query) < MINIMUM_QUERY_CHARACTERS:
            return []
        typed_coordinates = parse_coordinate_pair(text=trimmed_query)
        if typed_coordinates is not None:
            return self._find_address_of_coordinates(coordinates=typed_coordinates)
        features = self._find_features(
            url=PHOTON_SEARCH_URL,
            search_parameters={"q": trimmed_query, "lang": "en", "limit": limit * 2},
        )
        suggestions: list[AddressSuggestion] = []
        seen_keys: set[tuple[str, str]] = set()
        for feature in features:
            suggestion = _build_address_suggestion(feature=feature)
            if suggestion is None:
                continue
            shares_a_word_with_query = place_text_contains_a_meaningful_query_word(
                place_text=f"{suggestion.place_name} {suggestion.formatted_address}",
                query=trimmed_query,
            )
            if not shares_a_word_with_query:
                continue
            suggestion_key = (suggestion.place_name.lower(), suggestion.formatted_address.lower())
            if suggestion_key in seen_keys:
                continue
            seen_keys.add(suggestion_key)
            suggestions.append(suggestion)
            if len(suggestions) == limit:
                break
        return suggestions

    def _find_address_of_coordinates(self, *, coordinates: CoordinatePair) -> list[AddressSuggestion]:
        """Return one suggestion at typed coordinates, named after the nearest place Photon knows.

        Photon's reverse search (the same service as the name search) turns a
        point into the nearest place, which supplies the city, state, and
        country that a stored place needs.

        Args:
            coordinates: The point the person typed.

        Returns:
            A list with the one suggestion, or an empty list when Photon
            knows no place with a country near the point.
        """
        reverse_features = self._find_features(
            url=PHOTON_REVERSE_URL,
            search_parameters={
                "lat": coordinates.latitude,
                "lon": coordinates.longitude,
                "lang": "en",
                "limit": 1,
            },
        )
        if not reverse_features:
            return []
        suggestion = _build_coordinate_suggestion(
            coordinates=coordinates, reverse_feature=reverse_features[0]
        )
        return [] if suggestion is None else [suggestion]

    def _find_features(
        self, *, url: str, search_parameters: dict[str, str | int | float]
    ) -> list[dict]:
        """Send one search to Photon and return the features it answered with.

        The name searches and the coordinate lookup share this request so the
        timeout and the User-Agent header are written once.

        Args:
            url: The Photon route to call, `PHOTON_SEARCH_URL` or `PHOTON_REVERSE_URL`.
            search_parameters: The query-string parameters for this search.

        Returns:
            The `features` list from Photon's GeoJSON reply. A timeout, a
            connection failure, or an HTTP error becomes an empty list, so
            the suggestion box shows no matches instead of a 500 that
            includes Photon's URL.
        """
        try:
            response = self._http_client.get(
                url=url,
                params=search_parameters,
                headers={"User-Agent": self._user_agent},
                timeout=PHOTON_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except httpx.HTTPError:
            logger.warning("Photon search failed for %s", url, exc_info=True)
            return []
        return response.json().get("features", [])
