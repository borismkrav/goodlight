"""Checks how `NominatimPlaceGeocoder` translates a Nominatim answer into Google's address names.

Nominatim files the same address level under different keys from place to
place, so these tests pin the translation with addresses copied from real
Nominatim answers. A wrong translation would store Brooklyn as a city, or
drop a borough the user named, without any error.
"""

from types import SimpleNamespace
from typing import cast

import pytest
from geopy.location import Location

from backend.place.nominatim_place_geocoder import (
    NominatimPlaceGeocoder,
    translate_nominatim_address,
)
from backend.schemas.models import PlaceAddress, PlaceViewport


def test_a_new_york_borough_and_neighborhood_become_sublocality_and_neighborhood() -> None:
    """DUMBO's address files Brooklyn under `suburb` and DUMBO under `neighbourhood`."""
    place_address = translate_nominatim_address(
        address={
            "neighbourhood": "Dumbo",
            "suburb": "Brooklyn",
            "city_district": "Kings County",
            "city": "New York",
            "state": "New York",
            "postcode": "11242",
            "country": "United States",
            "country_code": "us",
        }
    )

    assert place_address == PlaceAddress(
        country="United States",
        country_code="US",
        administrative_area_level_1="New York",
        administrative_area_level_2=None,
        locality="New York",
        sublocality="Brooklyn",
        neighborhood="Dumbo",
        postal_code="11242",
    )


def test_a_london_borough_wins_over_the_suburb_inside_it() -> None:
    """In London `borough` is the borough and `suburb` is the smaller area inside it.

    Nominatim answers Old Shoreditch Station with Tower Hamlets as `borough`,
    Whitechapel as `suburb`, and Spitalfields as `quarter`. The borough is the
    sublocality, and the quarter is the neighborhood.
    """
    place_address = translate_nominatim_address(
        address={
            "building": "Old Shoreditch Station",
            "road": "Pedley Street",
            "quarter": "Spitalfields",
            "suburb": "Whitechapel",
            "borough": "London Borough of Tower Hamlets",
            "city": "Greater London",
            "state": "England",
            "postcode": "E1 5ER",
            "country": "United Kingdom",
            "country_code": "gb",
        }
    )

    assert place_address.sublocality == "London Borough of Tower Hamlets"
    assert place_address.neighborhood == "Spitalfields"
    assert place_address.route == "Pedley Street"
    assert place_address.locality == "Greater London"


def test_a_suburb_inside_a_borough_becomes_the_neighborhood_when_none_is_named() -> None:
    """With a `borough` and a `suburb` and no `neighbourhood`, the suburb is the neighborhood."""
    place_address = translate_nominatim_address(
        address={
            "suburb": "Whitechapel",
            "borough": "London Borough of Tower Hamlets",
            "city": "Greater London",
            "country": "United Kingdom",
            "country_code": "gb",
        }
    )

    assert place_address.sublocality == "London Borough of Tower Hamlets"
    assert place_address.neighborhood == "Whitechapel"


def test_a_city_district_with_no_suburb_becomes_the_sublocality() -> None:
    """Lisbon files the district Belém under `city_district` and nothing between it and the city.

    Copied from Nominatim's answer for "Belem, Lisbon". Without this, Belém
    came back as Lisbon with no area, and a lookup for "Belem" could not tell
    it was a match.
    """
    place_address = translate_nominatim_address(
        address={
            "city_district": "Belém",
            "city": "Lisboa",
            "county": "Lisboa",
            "country": "Portugal",
            "country_code": "pt",
        }
    )

    assert place_address.sublocality == "Belém"
    assert place_address.neighborhood is None
    assert place_address.locality == "Lisboa"


def test_a_suburb_wins_over_the_county_new_york_files_as_city_district() -> None:
    """New York puts Kings County in `city_district`, so Brooklyn in `suburb` stays the borough."""
    place_address = translate_nominatim_address(
        address={
            "suburb": "Brooklyn",
            "city_district": "Kings County",
            "city": "New York",
            "country": "United States",
            "country_code": "us",
        }
    )

    assert place_address.sublocality == "Brooklyn"
    assert place_address.neighborhood is None


@pytest.mark.parametrize("locality_key", ["town", "village", "municipality"])
def test_town_village_and_municipality_fill_the_locality(locality_key: str) -> None:
    """A locality that is not labeled `city` still becomes the locality.

    Nominatim uses town, village, or municipality for the same role. Leaving
    those unread would drop a real place and ask the user again.
    """
    place_address = translate_nominatim_address(
        address={
            locality_key: "Sintra",
            "state": "Lisbon",
            "country": "Portugal",
            "country_code": "pt",
        }
    )

    assert place_address.locality == "Sintra"


def test_search_builds_a_match_with_its_id_area_and_types() -> None:
    """One raw Nominatim result becomes a `PlaceMatch` with every field the cache stores.

    The bounding box arrives as south, north, west, east strings, and becomes
    a viewport with numbers. The id joins the OpenStreetMap type and number,
    because a number alone is shared between a node and a way.
    """
    raw_location = {
        "class": "leisure",
        "type": "park",
        "name": "Brooklyn Bridge Park",
        "display_name": "Brooklyn Bridge Park, Brooklyn, New York, United States",
        "importance": 0.55,
        "osm_type": "way",
        "osm_id": 56469108,
        "boundingbox": ["40.6918847", "40.7051759", "-74.0039676", "-73.9864459"],
        "address": {
            "park": "Brooklyn Bridge Park",
            "suburb": "Brooklyn",
            "city": "New York",
            "state": "New York",
            "country": "United States",
            "country_code": "us",
        },
    }
    geocoder = NominatimPlaceGeocoder(user_agent="goodlight_tests")
    location = cast(
        Location,
        SimpleNamespace(raw=raw_location, latitude=40.698, longitude=-73.999),
    )

    place_match = geocoder._place_match(location=location)

    assert place_match.provider == "nominatim"
    assert place_match.provider_place_id == "way/56469108"
    assert place_match.display_name == "Brooklyn Bridge Park"
    assert place_match.place_types == ["leisure", "park"]
    assert place_match.viewport == PlaceViewport(
        low_latitude=40.6918847,
        low_longitude=-74.0039676,
        high_latitude=40.7051759,
        high_longitude=-73.9864459,
    )
    assert place_match.address.sublocality == "Brooklyn"
    assert place_match.address.locality == "New York"
