"""Checks that a place name becomes one cached locality, and a landmark becomes a poi.

The geocoder and the timezone lookup are fakes, so these tests do not call
OpenStreetMap or compute a real timezone. The service must keep the
highest-importance match in the area the user named (comparing names without
case or accents), reuse a locality it already stored, keep a borough such as
Brooklyn as the sublocality of its city, store a landmark's address details,
return nothing when the geocoder has no match, and raise
`PlaceNameIsAmbiguous` instead of storing one of two different places that
rank close together.
"""

from datetime import UTC, datetime
from typing import cast

import pytest

from backend.bin.db_service import DbService
from backend.place.place_resolution_service import (
    PlaceNameIsAmbiguous,
    PlaceResolutionService,
)
from backend.schemas.models import (
    CachedLocality,
    CachedPlacePhoto,
    CachedPoi,
    PlaceAddress,
    PlaceMatch,
    PlaceViewport,
    ResolvedPlace,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

RETRIEVED_AT = datetime(year=2026, month=1, day=1, tzinfo=UTC)


class FakeGeocoder:
    """Stand-in for a `PlaceGeocoder` that returns fixed matches and records each query.

    Attributes:
        queries: Every query `search` received, in order.
        words_with_no_answer: A query that contains any of these words gets an
            empty answer, the way Nominatim answers when one comma-separated
            part of the query is not in its record of the place.
    """

    def __init__(self, *, matches: list[PlaceMatch]) -> None:
        """Store the matches `search` will return.

        Args:
            matches: The geocoder results, in the order a real response would
                list them.
        """
        self._matches = matches
        self.queries: list[str] = []
        self.words_with_no_answer: list[str] = []

    def search(self, *, query: str) -> list[PlaceMatch]:
        """Record `query` and return the fixed matches.

        Args:
            query: The place text the service asked to resolve.

        Returns:
            The matches passed to the constructor, or an empty list when the
            query holds a word from `words_with_no_answer`.
        """
        self.queries.append(query)
        query_has_a_word_with_no_answer = any(
            word in query for word in self.words_with_no_answer
        )
        if query_has_a_word_with_no_answer:
            return []
        return self._matches


class FakeTimezoneLookup:
    """Stand-in for a `TimezoneLookup` that returns one name and records each coordinate pair."""

    def __init__(self, *, timezone_name: str | None) -> None:
        """Store the timezone `timezone_name` will return.

        Args:
            timezone_name: The IANA name, or None when the lookup should fail.
        """
        self._timezone_name = timezone_name
        self.coordinates: list[tuple[float, float]] = []

    def timezone_name(self, *, latitude: float, longitude: float) -> str | None:
        """Record the coordinates and return the fixed timezone.

        Args:
            latitude: The match latitude.
            longitude: The match longitude.

        Returns:
            The timezone passed to the constructor.
        """
        self.coordinates.append((latitude, longitude))
        return self._timezone_name


class FakeCache(StoredFunctionDbFake):
    """Stand-in for `DbService` that holds `caches.locality` and `caches.poi` rows in memory.

    Each method answers the `caches.*` stored function of the same name and
    takes that function's arguments.
    """

    def __init__(self) -> None:
        """Start with no stored places."""
        self.localities: list[CachedLocality] = []
        self.pois: list[CachedPoi] = []
        self.poi_photos: dict[str, str | None] = {}
        self.locality_photos: dict[str, str | None] = {}

    def find_localities_by_name(self, *, locality: str) -> list[CachedLocality]:
        """Return localities whose name matches, ignoring case.

        Args:
            locality: The locality name to look up.

        Returns:
            Every stored locality with that name.
        """
        return [
            cached_locality
            for cached_locality in self.localities
            if cached_locality.locality.casefold() == locality.casefold()
        ]

    def find_locality_by_identity(
        self,
        *,
        locality: str,
        administrative_area_level_1: str | None,
        country_code: str,
    ) -> CachedLocality | None:
        """Return the locality with this name, state, and country code.

        Args:
            locality: The locality name.
            administrative_area_level_1: The state. None matches a stored null state.
            country_code: The two-letter country code.

        Returns:
            The stored locality, or None.
        """
        for cached_locality in self.localities:
            same_name = cached_locality.locality.casefold() == locality.casefold()
            same_state = (cached_locality.administrative_area_level_1 or "") == (
                administrative_area_level_1 or ""
            )
            same_country = (
                cached_locality.country_code.casefold() == country_code.casefold()
            )
            if same_name and same_state and same_country:
                return cached_locality
        return None

    def insert_locality(self, **locality_columns: object) -> CachedLocality:
        """Store the locality built from the `caches.insert_locality` arguments and return it.

        The real function sets `retrieved_at` itself, so the fake does too.

        Args:
            **locality_columns: One argument per `caches.locality` column.

        Returns:
            The stored row.
        """
        cached_locality = CachedLocality.model_validate(
            {**locality_columns, "retrieved_at": RETRIEVED_AT}
        )
        self.localities.append(cached_locality)
        return cached_locality

    def find_pois_by_name(self, *, poi_name: str) -> list[CachedPoi]:
        """Return landmarks whose name matches, ignoring case.

        Args:
            poi_name: The landmark name to look up.

        Returns:
            Every stored poi with that name.
        """
        return [
            poi for poi in self.pois if poi.poi_name.casefold() == poi_name.casefold()
        ]

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Return the locality with this id.

        Args:
            locality_id: The `caches.locality` id.

        Returns:
            The stored locality, or None.
        """
        for cached_locality in self.localities:
            if cached_locality.locality_id == locality_id:
                return cached_locality
        return None

    def get_poi(self, *, poi_id: str) -> CachedPoi | None:
        """Return the landmark with this id.

        Args:
            poi_id: The `caches.poi` id.

        Returns:
            The stored landmark, or None.
        """
        for poi in self.pois:
            if poi.poi_id == poi_id:
                return poi
        return None

    def insert_poi(self, **poi_columns: object) -> CachedPoi:
        """Store the landmark built from the `caches.insert_poi` arguments and return it.

        The real function sets `retrieved_at` itself, so the fake does too.

        Args:
            **poi_columns: One argument per `caches.poi` column.

        Returns:
            The stored row.
        """
        poi = CachedPoi.model_validate({**poi_columns, "retrieved_at": RETRIEVED_AT})
        self.pois.append(poi)
        return poi

    def get_poi_photo(self, *, poi_id: str) -> CachedPlacePhoto | None:
        """Return the stored photo result for this landmark, or None when never looked up.

        Args:
            poi_id: The `caches.poi` id.

        Returns:
            The stored result, which has no URL for a stored miss.
        """
        if poi_id not in self.poi_photos:
            return None
        return CachedPlacePhoto(photo_url=self.poi_photos[poi_id])

    def set_poi_photo(self, *, poi_id: str, photo_url: str | None) -> None:
        """Store the photo result for this landmark.

        Args:
            poi_id: The `caches.poi` id.
            photo_url: The thumbnail URL, or None for a miss.
        """
        self.poi_photos[poi_id] = photo_url

    def get_locality_photo(self, *, locality_id: str) -> CachedPlacePhoto | None:
        """Return the stored photo result for this locality, or None when never looked up.

        Args:
            locality_id: The `caches.locality` id.
        """
        if locality_id not in self.locality_photos:
            return None
        return CachedPlacePhoto(photo_url=self.locality_photos[locality_id])

    def set_locality_photo(self, *, locality_id: str, photo_url: str | None) -> None:
        """Store the photo result for this locality.

        Args:
            locality_id: The `caches.locality` id.
            photo_url: The thumbnail URL, or None for a miss.
        """
        self.locality_photos[locality_id] = photo_url


def _match(
    *,
    importance: float,
    latitude: float,
    longitude: float,
    address: PlaceAddress,
    display_name: str | None = None,
    viewport: PlaceViewport | None = None,
    provider_place_id: str | None = None,
    place_types: list[str] | None = None,
) -> PlaceMatch:
    """Build one Nominatim geocoder match for a test.

    Args:
        importance: The ranking number Nominatim would send.
        latitude: The match latitude.
        longitude: The match longitude.
        address: The address levels, already under Google's names.
        display_name: The geocoder's name for the place.
        viewport: The rectangle the place covers.
        provider_place_id: The geocoder's id for the place.
        place_types: The geocoder's words for what the place is.

    Returns:
        A `PlaceMatch` with those values.
    """
    return PlaceMatch(
        provider="nominatim",
        provider_place_id=provider_place_id,
        display_name=display_name,
        importance=importance,
        latitude=latitude,
        longitude=longitude,
        viewport=viewport,
        place_types=place_types or [],
        address=address,
    )


def _cached_locality(
    *,
    locality_id: str,
    locality: str,
    administrative_area_level_1: str | None,
    country: str,
    country_code: str,
    latitude: float,
    longitude: float,
    timezone_name: str,
) -> CachedLocality:
    """Build a `caches.locality` row that a test puts in the cache before resolving.

    Args:
        locality_id: The row id.
        locality: The locality name.
        administrative_area_level_1: The state, or None.
        country: The country name.
        country_code: The two-letter country code.
        latitude: The stored latitude.
        longitude: The stored longitude.
        timezone_name: The stored IANA timezone.

    Returns:
        The row.
    """
    return CachedLocality(
        locality_id=locality_id,
        locality=locality,
        administrative_area_level_1=administrative_area_level_1,
        country=country,
        country_code=country_code,
        latitude=latitude,
        longitude=longitude,
        provider="nominatim",
        retrieved_at=RETRIEVED_AT,
        timezone_name=timezone_name,
    )


def _service(
    *,
    matches: list[PlaceMatch],
    timezone_name: str | None = "Europe/Lisbon",
    cache: FakeCache | None = None,
) -> tuple[PlaceResolutionService, FakeGeocoder, FakeTimezoneLookup, FakeCache]:
    """Build the service with fakes and return each fake for assertions.

    Args:
        matches: The geocoder response.
        timezone_name: The timezone the lookup returns.
        cache: A cache that already holds rows, or None for an empty cache.

    Returns:
        The service, the geocoder, the timezone lookup, and the cache.
    """
    geocoder = FakeGeocoder(matches=matches)
    timezone_lookup = FakeTimezoneLookup(timezone_name=timezone_name)
    place_cache = cache or FakeCache()
    service = PlaceResolutionService(
        db_service=cast(DbService, place_cache),
        place_geocoder=geocoder,
        timezone_lookup=timezone_lookup,
    )
    return service, geocoder, timezone_lookup, place_cache


BROOKLYN_NEW_YORK_MATCH = _match(
    importance=0.75,
    latitude=40.65,
    longitude=-73.95,
    address=PlaceAddress(
        sublocality="Brooklyn",
        administrative_area_level_2="Kings County",
        locality="New York",
        administrative_area_level_1="New York",
        country="United States",
        country_code="US",
    ),
    display_name="Brooklyn",
    viewport=PlaceViewport(
        low_latitude=40.55,
        low_longitude=-74.06,
        high_latitude=40.74,
        high_longitude=-73.83,
    ),
    provider_place_id="relation/9691750",
)


def test_highest_importance_match_is_stored() -> None:
    """The second match is kept when its importance is higher.

    The list order is not the ranking. Lisbon in Ohio is first and lower.
    Lisbon in Portugal is second and higher, so the stored locality is
    Portugal's and the timezone lookup uses Portugal's coordinates.
    """
    service, geocoder, timezone_lookup, cache = _service(
        matches=[
            _match(
                importance=0.2,
                latitude=39.76,
                longitude=-83.64,
                address=PlaceAddress(
                    locality="Lisbon",
                    administrative_area_level_1="Ohio",
                    country="United States",
                    country_code="US",
                ),
            ),
            _match(
                importance=0.8,
                latitude=38.72,
                longitude=-9.14,
                address=PlaceAddress(
                    locality="Lisbon",
                    administrative_area_level_1="Lisbon",
                    country="Portugal",
                    country_code="PT",
                ),
            ),
        ]
    )

    resolved = service.resolve(place_name=None, locality="Lisbon")

    assert resolved is not None
    assert resolved.locality == "Lisbon"
    assert resolved.administrative_area_level_1 == "Lisbon"
    assert resolved.country == "Portugal"
    assert resolved.country_code == "PT"
    assert resolved.latitude == 38.72
    assert resolved.longitude == -9.14
    assert resolved.timezone_name == "Europe/Lisbon"
    assert resolved.poi_id is None
    assert geocoder.queries == ["Lisbon"]
    assert timezone_lookup.coordinates == [(38.72, -9.14)]
    assert cache.localities[0].country_code == "PT"
    assert cache.pois == []


def test_equal_importance_in_one_place_keeps_the_first_match() -> None:
    """Two matches in the same place with the same importance keep the earlier list entry.

    Nominatim returns a city and its municipality as two matches. They are
    one place, so nobody is asked, and the first one in the geocoder list is
    the one stored.
    """
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.4,
                latitude=1.0,
                longitude=2.0,
                address=PlaceAddress(
                    locality="Springfield",
                    administrative_area_level_1="Illinois",
                    country="United States",
                    country_code="US",
                ),
            ),
            _match(
                importance=0.4,
                latitude=3.0,
                longitude=4.0,
                address=PlaceAddress(
                    locality="Springfield",
                    administrative_area_level_1="Illinois",
                    country="United States",
                    country_code="US",
                ),
            ),
        ]
    )

    resolved = service.resolve(
        place_name=None,
        locality="Springfield",
    )

    assert resolved is not None
    assert resolved.latitude == 1.0
    assert cache.localities[0].latitude == 1.0


def _belem_matches() -> list[PlaceMatch]:
    """Return what Nominatim answers for "Belem", trimmed to the three places that matter.

    Belém in Brazil ranks highest, Belém in Lisbon is close behind it (0.75
    of its importance), and the only spelling without an accent is a
    village in Guinea-Bissau far below both.
    """
    return [
        _match(
            importance=0.611,
            latitude=-1.45,
            longitude=-48.5,
            address=PlaceAddress(
                locality="Belém",
                administrative_area_level_1="Pará",
                country="Brazil",
                country_code="BR",
            ),
        ),
        _match(
            importance=0.458,
            latitude=38.7,
            longitude=-9.2,
            address=PlaceAddress(
                sublocality="Belém",
                locality="Lisbon",
                country="Portugal",
                country_code="PT",
            ),
        ),
        _match(
            importance=0.147,
            latitude=12.3,
            longitude=-16.1,
            address=PlaceAddress(
                locality="Belem",
                administrative_area_level_1="Cacheu Region",
                country="Guinea-Bissau",
                country_code="GW",
            ),
        ),
    ]


def test_a_name_typed_without_its_accent_matches_the_accented_places() -> None:
    """"Belem" is Belém, so the village spelled "Belem" does not win on spelling alone.

    Before accents were ignored, every Belém was dropped from the named area
    and the village in Guinea-Bissau, ranked 0.147, was stored.
    """
    service, _, _, cache = _service(matches=_belem_matches())

    with pytest.raises(PlaceNameIsAmbiguous) as raised:
        service.resolve(place_name=None, neighborhood="Belem", locality=None)

    assert raised.value.place_descriptions == [
        "Belém, Pará, Brazil",
        "Belém, Lisbon, Portugal",
    ]
    assert cache.localities == []


def test_two_different_places_with_close_ranks_raise_instead_of_storing_one() -> None:
    """Springfield, Illinois and Springfield, Missouri rank the same, so the user must choose."""
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.613,
                latitude=1.0,
                longitude=2.0,
                address=PlaceAddress(
                    locality="Springfield",
                    administrative_area_level_1="Illinois",
                    country="United States",
                    country_code="US",
                ),
            ),
            _match(
                importance=0.596,
                latitude=3.0,
                longitude=4.0,
                address=PlaceAddress(
                    locality="Springfield",
                    administrative_area_level_1="Missouri",
                    country="United States",
                    country_code="US",
                ),
            ),
        ]
    )

    with pytest.raises(PlaceNameIsAmbiguous) as raised:
        service.resolve(place_name=None, locality="Springfield")

    assert raised.value.place_descriptions == [
        "Springfield, Illinois, United States",
        "Springfield, Missouri, United States",
    ]
    assert cache.localities == []


def test_a_far_lower_ranked_place_with_the_same_name_is_not_asked_about() -> None:
    """Paris, Texas ranks at 0.59 of Paris, France, so Paris, France is stored without a question."""
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.897,
                latitude=48.86,
                longitude=2.35,
                address=PlaceAddress(
                    locality="Paris",
                    administrative_area_level_1="Ile-de-France",
                    country="France",
                    country_code="FR",
                ),
            ),
            _match(
                importance=0.53,
                latitude=33.66,
                longitude=-95.55,
                address=PlaceAddress(
                    locality="Paris",
                    administrative_area_level_1="Texas",
                    country="United States",
                    country_code="US",
                ),
            ),
        ]
    )

    resolved = service.resolve(place_name=None, locality="Paris")

    assert resolved is not None
    assert resolved.country == "France"
    assert len(cache.localities) == 1


def test_the_state_and_country_the_user_named_are_added_to_the_query() -> None:
    """The answer "the one in Massachusetts" reaches the geocoder, so the next lookup is narrower."""
    service, geocoder, _, _ = _service(
        matches=[
            _match(
                importance=0.672,
                latitude=42.37,
                longitude=-71.11,
                address=PlaceAddress(
                    locality="Cambridge",
                    administrative_area_level_1="Massachusetts",
                    country="United States",
                    country_code="US",
                ),
            )
        ]
    )

    resolved = service.resolve(
        place_name=None,
        locality="Cambridge",
        administrative_area_level_1="Massachusetts",
        country="United States",
    )

    assert resolved is not None
    assert geocoder.queries == ["Cambridge, Massachusetts, United States"]


def test_higher_ranked_match_for_another_city_is_not_stored() -> None:
    """Amsterdam resolves to Amsterdam even when New York ranks higher.

    Nominatim lists New York, once New Amsterdam, for the query "Amsterdam",
    with a higher importance than Amsterdam in the Netherlands. Ranking by
    importance alone stored New York and planned the shoot there.
    """
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.79,
                latitude=52.37,
                longitude=4.89,
                address=PlaceAddress(
                    locality="Amsterdam",
                    administrative_area_level_1="North Holland",
                    country="Netherlands",
                    country_code="NL",
                ),
            ),
            _match(
                importance=0.88,
                latitude=40.71,
                longitude=-74.0,
                address=PlaceAddress(
                    locality="New York",
                    administrative_area_level_1="New York",
                    country="United States",
                    country_code="US",
                ),
            ),
        ],
        timezone_name="Europe/Amsterdam",
    )

    resolved = service.resolve(
        place_name=None,
        locality="Amsterdam",
    )

    assert resolved is not None
    assert resolved.locality == "Amsterdam"
    assert resolved.country_code == "NL"
    assert cache.localities[0].locality == "Amsterdam"


def test_locality_name_found_in_no_match_falls_back_to_importance() -> None:
    """A nickname such as "NYC" still resolves to the highest-ranked match.

    No locality is called "NYC", so filtering by name would leave nothing.
    Every match is ranked instead, and the user is not asked again for a
    city the geocoder understood.
    """
    service, _, _, _ = _service(
        matches=[
            _match(
                importance=0.3,
                latitude=1.0,
                longitude=2.0,
                address=PlaceAddress(
                    locality="Rochester",
                    administrative_area_level_1="New York",
                    country="United States",
                    country_code="US",
                ),
            ),
            _match(
                importance=0.9,
                latitude=40.71,
                longitude=-74.0,
                address=PlaceAddress(
                    locality="New York",
                    administrative_area_level_1="New York",
                    country="United States",
                    country_code="US",
                ),
            ),
        ],
        timezone_name="America/New_York",
    )

    resolved = service.resolve(place_name=None, locality="NYC")

    assert resolved is not None
    assert resolved.locality == "New York"


def test_a_borough_resolves_to_its_city_and_keeps_the_borough() -> None:
    """"Brooklyn" stores New York as the locality and returns Brooklyn as the sublocality.

    Brooklyn, Illinois is a village whose locality is Brooklyn, so it also
    carries the name the user gave. Brooklyn in New York ranks higher and
    wins. The locality row is New York, not Brooklyn, because Brooklyn is part
    of New York City. The borough's rectangle and id belong to Brooklyn, not
    to New York, so they are not copied onto the New York row.
    """
    service, geocoder, _, cache = _service(
        matches=[
            BROOKLYN_NEW_YORK_MATCH,
            _match(
                importance=0.4,
                latitude=38.65,
                longitude=-90.16,
                address=PlaceAddress(
                    locality="Brooklyn",
                    administrative_area_level_1="Illinois",
                    country="United States",
                    country_code="US",
                ),
            ),
        ],
        timezone_name="America/New_York",
    )

    resolved = service.resolve(
        place_name=None,
        sublocality="Brooklyn",
        locality=None,
    )

    assert resolved is not None
    assert resolved.locality == "New York"
    assert resolved.sublocality == "Brooklyn"
    assert resolved.poi_id is None
    assert geocoder.queries == ["Brooklyn"]
    assert cache.localities[0].locality == "New York"
    assert cache.localities[0].provider_place_id is None
    assert cache.localities[0].viewport_low_latitude is None
    assert cache.pois == []


def test_a_borough_filed_as_a_locality_comes_back_as_a_sublocality() -> None:
    """When Claude puts Brooklyn in `locality`, the geocoder's answer moves it to `sublocality`.

    No match has a locality named Brooklyn, but the New York match has a
    sublocality of that name, so it counts as being in the area the user
    named.
    """
    service, _, _, _ = _service(
        matches=[BROOKLYN_NEW_YORK_MATCH], timezone_name="America/New_York"
    )

    resolved = service.resolve(
        place_name=None,
        locality="Brooklyn",
    )

    assert resolved is not None
    assert resolved.locality == "New York"
    assert resolved.sublocality == "Brooklyn"


def test_a_locality_match_stores_its_own_area_and_id() -> None:
    """A match that is the locality itself keeps its rectangle, id, and types on the locality row.

    A later search inside the city can use the rectangle, and the id lets the
    row be refreshed from the same geocoder.
    """
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.8,
                latitude=25.77,
                longitude=-80.19,
                address=PlaceAddress(
                    administrative_area_level_2="Miami-Dade County",
                    locality="Miami",
                    administrative_area_level_1="Florida",
                    country="United States",
                    country_code="US",
                ),
                viewport=PlaceViewport(
                    low_latitude=25.71,
                    low_longitude=-80.32,
                    high_latitude=25.86,
                    high_longitude=-80.14,
                ),
                provider_place_id="relation/1216769",
                place_types=["boundary", "administrative"],
            )
        ],
        timezone_name="America/New_York",
    )

    service.resolve(place_name=None, locality="Miami")

    stored_locality = cache.localities[0]
    assert stored_locality.administrative_area_level_2 == "Miami-Dade County"
    assert stored_locality.viewport_low_latitude == 25.71
    assert stored_locality.viewport_high_longitude == -80.14
    assert stored_locality.provider == "nominatim"
    assert stored_locality.provider_place_id == "relation/1216769"
    assert stored_locality.place_types == ["boundary", "administrative"]


def test_no_geocoder_match_returns_nothing() -> None:
    """An empty geocoder response does not store a locality.

    The caller asks the user to name the place again. A blank row would look
    like a resolved place.
    """
    service, _, timezone_lookup, cache = _service(matches=[])

    resolved = service.resolve(
        place_name=None,
        locality="Not A Place",
    )

    assert resolved is None
    assert timezone_lookup.coordinates == []
    assert cache.localities == []


def test_no_place_level_returns_nothing_without_a_lookup() -> None:
    """A request with no landmark and no area does not call the geocoder."""
    service, geocoder, _, _ = _service(matches=[])

    resolved = service.resolve(place_name=None, locality=None)

    assert resolved is None
    assert geocoder.queries == []


def test_landmark_is_stored_as_a_poi_with_its_address_details() -> None:
    """Brooklyn Bridge Park is a poi in New York that keeps its borough, neighborhood, and area.

    The locality comes from the address, not from the landmark name. The poi
    keeps the name the user said so a later request can find this row
    without calling the geocoder again, and it keeps the geocoder's own name,
    the address levels below the locality, and the rectangle the park covers,
    so a later search can look for spots inside the park.
    """
    service, geocoder, _, cache = _service(
        matches=[
            _match(
                importance=0.6,
                latitude=40.70,
                longitude=-73.99,
                address=PlaceAddress(
                    neighborhood="DUMBO",
                    sublocality="Brooklyn",
                    administrative_area_level_2="Kings County",
                    locality="New York",
                    administrative_area_level_1="New York",
                    country="United States",
                    country_code="US",
                    route="Furman Street",
                    street_number="334",
                    postal_code="11201",
                ),
                display_name="Brooklyn Bridge Park",
                viewport=PlaceViewport(
                    low_latitude=40.69,
                    low_longitude=-74.00,
                    high_latitude=40.71,
                    high_longitude=-73.99,
                ),
                provider_place_id="way/56469108",
                place_types=["leisure", "park"],
            )
        ],
        timezone_name="America/New_York",
    )

    resolved = service.resolve(
        place_name="brooklyn bridge park", sublocality="Brooklyn", locality="New York"
    )

    assert resolved is not None
    assert geocoder.queries == ["brooklyn bridge park, Brooklyn, New York"]
    assert resolved.locality == "New York"
    assert resolved.sublocality == "Brooklyn"
    assert resolved.neighborhood == "DUMBO"
    assert resolved.poi_id is not None
    stored_poi = cache.pois[0]
    assert stored_poi.poi_name == "brooklyn bridge park"
    assert stored_poi.display_name == "Brooklyn Bridge Park"
    assert stored_poi.locality_id == resolved.locality_id
    assert stored_poi.administrative_area_level_2 == "Kings County"
    assert stored_poi.route == "Furman Street"
    assert stored_poi.street_number == "334"
    assert stored_poi.postal_code == "11201"
    assert stored_poi.viewport_low_longitude == -74.00
    assert stored_poi.provider_place_id == "way/56469108"
    assert stored_poi.place_types == ["leisure", "park"]
    assert cache.localities[0].timezone_name == "America/New_York"
    assert cache.localities[0].provider_place_id is None


def test_cached_locality_skips_the_geocoder_and_the_timezone_lookup() -> None:
    """A second request for the same locality reads the stored row.

    The timezone was saved on the first resolution. Calling the geocoder or
    the timezone lookup again would repeat work the cache exists to avoid.
    """
    cache = FakeCache()
    cache.localities.append(
        _cached_locality(
            locality_id="locality-1",
            locality="Lisbon",
            administrative_area_level_1="Lisbon",
            country="Portugal",
            country_code="PT",
            latitude=38.72,
            longitude=-9.14,
            timezone_name="Europe/Lisbon",
        )
    )
    service, geocoder, timezone_lookup, _ = _service(matches=[], cache=cache)

    resolved = service.resolve(place_name=None, locality="Lisbon")

    assert resolved == ResolvedPlace(
        locality_id="locality-1",
        poi_id=None,
        locality="Lisbon",
        administrative_area_level_1="Lisbon",
        country="Portugal",
        country_code="PT",
        latitude=38.72,
        longitude=-9.14,
        timezone_name="Europe/Lisbon",
    )
    assert geocoder.queries == []
    assert timezone_lookup.coordinates == []


def test_a_borough_in_a_cached_city_still_asks_the_geocoder() -> None:
    """"Brooklyn, New York" is not answered by the cached New York row.

    The cached row has no borough, so it cannot say whether Brooklyn is in
    New York. The geocoder is asked, and the cached row is reused.
    """
    cache = FakeCache()
    cache.localities.append(
        _cached_locality(
            locality_id="locality-new-york",
            locality="New York",
            administrative_area_level_1="New York",
            country="United States",
            country_code="US",
            latitude=40.71,
            longitude=-74.0,
            timezone_name="America/New_York",
        )
    )
    service, geocoder, timezone_lookup, _ = _service(
        matches=[BROOKLYN_NEW_YORK_MATCH], cache=cache
    )

    resolved = service.resolve(
        place_name=None, sublocality="Brooklyn", locality="New York"
    )

    assert resolved is not None
    assert resolved.locality_id == "locality-new-york"
    assert resolved.sublocality == "Brooklyn"
    assert geocoder.queries == ["Brooklyn, New York"]
    assert timezone_lookup.coordinates == []


def test_cached_landmark_skips_the_geocoder() -> None:
    """A stored poi is returned with its locality and the geocoder is not called.

    The poi row points at the locality, so the timezone comes from that row.
    """
    cache = FakeCache()
    cache.localities.append(
        _cached_locality(
            locality_id="locality-1",
            locality="San Francisco",
            administrative_area_level_1="California",
            country="United States",
            country_code="US",
            latitude=37.82,
            longitude=-122.48,
            timezone_name="America/Los_Angeles",
        )
    )
    cache.pois.append(
        CachedPoi(
            poi_id="poi-1",
            poi_name="Golden Gate Bridge",
            locality_id="locality-1",
            latitude=37.8199,
            longitude=-122.4783,
            provider="nominatim",
            retrieved_at=RETRIEVED_AT,
        )
    )
    service, geocoder, timezone_lookup, _ = _service(matches=[], cache=cache)

    resolved = service.resolve(
        place_name="Golden Gate Bridge",
        locality=None,
    )

    assert resolved is not None
    assert resolved.poi_id == "poi-1"
    assert resolved.locality_id == "locality-1"
    assert resolved.latitude == 37.8199
    assert resolved.longitude == -122.4783
    assert resolved.timezone_name == "America/Los_Angeles"
    assert geocoder.queries == []
    assert timezone_lookup.coordinates == []


def test_existing_locality_does_not_look_up_the_timezone_again() -> None:
    """A new landmark in a stored locality reuses that locality's timezone.

    The geocoder still runs because the landmark is new. The timezone lookup
    does not, because `caches.locality` already has it.
    """
    cache = FakeCache()
    cache.localities.append(
        _cached_locality(
            locality_id="locality-1",
            locality="San Francisco",
            administrative_area_level_1="California",
            country="United States",
            country_code="US",
            latitude=37.77,
            longitude=-122.42,
            timezone_name="America/Los_Angeles",
        )
    )
    service, _, timezone_lookup, _ = _service(
        matches=[
            _match(
                importance=0.7,
                latitude=37.82,
                longitude=-122.48,
                address=PlaceAddress(
                    locality="San Francisco",
                    administrative_area_level_1="California",
                    country="United States",
                    country_code="US",
                ),
            )
        ],
        cache=cache,
    )

    resolved = service.resolve(
        place_name="Golden Gate Bridge", locality="San Francisco"
    )

    assert resolved is not None
    assert resolved.locality_id == "locality-1"
    assert resolved.timezone_name == "America/Los_Angeles"
    assert resolved.poi_id is not None
    assert resolved.latitude == 37.82
    assert resolved.longitude == -122.48
    assert timezone_lookup.coordinates == []


def test_match_without_a_locality_is_not_stored() -> None:
    """A match whose address names no city or town returns nothing.

    The locality row is the place's identity and holds its timezone, so a
    match without one cannot be stored, and the user is asked again.
    """
    service, _, timezone_lookup, cache = _service(
        matches=[
            _match(
                importance=0.5,
                latitude=25.08,
                longitude=55.14,
                address=PlaceAddress(
                    country="United Arab Emirates", country_code="AE"
                ),
            )
        ]
    )

    resolved = service.resolve(
        place_name="Dubai Marina Walk",
        locality=None,
    )

    assert resolved is None
    assert timezone_lookup.coordinates == []
    assert cache.localities == []


def test_poi_photo_is_stored_and_read_back() -> None:
    """A stored photo URL is returned for that landmark and nothing for another."""
    service, _, _, _ = _service(matches=[])

    service.set_poi_photo(poi_id="poi-1", photo_url="https://example.test/a.jpg")

    cached_photo = service.get_poi_photo(poi_id="poi-1")
    assert cached_photo is not None
    assert cached_photo.photo_url == "https://example.test/a.jpg"
    assert service.get_poi_photo(poi_id="poi-2") is None


def test_poi_photo_miss_is_stored_as_a_row_without_a_url() -> None:
    """A lookup that found nothing is stored, so it reads back as a cached miss."""
    service, _, _, _ = _service(matches=[])

    service.set_poi_photo(poi_id="poi-1", photo_url=None)

    cached_photo = service.get_poi_photo(poi_id="poi-1")
    assert cached_photo is not None
    assert cached_photo.photo_url is None


def test_locality_photo_is_stored_and_read_back() -> None:
    """A stored locality photo reads back, a stored miss reads back empty, and another locality has none."""
    service, _, _, _ = _service(matches=[])

    service.set_locality_photo(
        locality_id="locality-1", photo_url="https://example.test/c.jpg"
    )
    service.set_locality_photo(locality_id="locality-2", photo_url=None)

    found = service.get_locality_photo(locality_id="locality-1")
    miss = service.get_locality_photo(locality_id="locality-2")
    assert found is not None and found.photo_url == "https://example.test/c.jpg"
    assert miss is not None and miss.photo_url is None
    assert service.get_locality_photo(locality_id="locality-3") is None


def test_a_city_whose_centre_lies_in_a_borough_stays_the_whole_city() -> None:
    """"Mexico City" resolves to the city with no borough, and stores the city's own area.

    Nominatim files the city's centre point in the borough Cuauhtémoc. The
    user named the city itself, so the borough is not copied onto the
    schedule, where it would narrow the location search to one borough.
    """
    service, _, _, cache = _service(
        matches=[
            _match(
                importance=0.8,
                latitude=19.43,
                longitude=-99.13,
                address=PlaceAddress(
                    sublocality="Cuauhtémoc",
                    locality="Mexico City",
                    administrative_area_level_1="Mexico City",
                    country="Mexico",
                    country_code="MX",
                ),
                viewport=PlaceViewport(
                    low_latitude=19.04,
                    low_longitude=-99.36,
                    high_latitude=19.59,
                    high_longitude=-98.94,
                ),
                provider_place_id="relation/1376330",
            )
        ],
        timezone_name="America/Mexico_City",
    )

    resolved = service.resolve(
        place_name=None,
        locality="Mexico City",
    )

    assert resolved is not None
    assert resolved.locality == "Mexico City"
    assert resolved.sublocality is None
    assert cache.localities[0].provider_place_id == "relation/1376330"
    assert cache.localities[0].viewport_low_latitude == 19.04


def _cache_with_golden_gate() -> FakeCache:
    """Return a cache holding San Francisco and the Golden Gate Bridge, both retrieved on `RETRIEVED_AT`.

    Returns:
        The cache.
    """
    cache = FakeCache()
    cache.localities.append(
        _cached_locality(
            locality_id="locality-1",
            locality="San Francisco",
            administrative_area_level_1="California",
            country="United States",
            country_code="US",
            latitude=37.77,
            longitude=-122.42,
            timezone_name="America/Los_Angeles",
        )
    )
    cache.pois.append(
        CachedPoi(
            poi_id="poi-1",
            poi_name="Golden Gate Bridge",
            locality_id="locality-1",
            latitude=37.8199,
            longitude=-122.4783,
            provider="nominatim",
            retrieved_at=RETRIEVED_AT,
        )
    )
    return cache


GOLDEN_GATE_MATCH = PlaceMatch(
    provider="nominatim",
    provider_place_id="way/1",
    display_name="Golden Gate Bridge",
    importance=1.0,
    latitude=37.8200,
    longitude=-122.4785,
    address=PlaceAddress(
        locality="San Francisco",
        administrative_area_level_1="California",
        country="United States",
        country_code="US",
    ),
)


def test_a_cached_landmark_is_reused_however_old_it_is() -> None:
    """A cached row never expires, so an old landmark is returned without a geocoder call."""
    service, geocoder, _, _ = _service(matches=[GOLDEN_GATE_MATCH], cache=_cache_with_golden_gate())

    resolved = service.resolve(place_name="Golden Gate Bridge", locality=None)

    assert geocoder.queries == []
    assert resolved is not None
    assert resolved.latitude == 37.8199


def test_a_picked_address_is_stored_as_a_poi_without_asking_the_geocoder() -> None:
    """A suggestion the person picked is stored as it is, so no search by name runs.

    The poi keeps the address line and the street levels from the suggestion,
    and its locality row is created from the same address, so a plan can
    point at both.
    """
    service, geocoder, _, cache = _service(matches=[], timezone_name="America/New_York")
    picked_match = PlaceMatch(
        provider="photon",
        provider_place_id="W56469108",
        display_name="Vizcaya Museum and Gardens",
        formatted_address="3251 South Miami Avenue, Miami, Florida 33129, United States",
        importance=1.0,
        latitude=25.7449,
        longitude=-80.2107,
        address=PlaceAddress(
            locality="Miami",
            administrative_area_level_1="Florida",
            country="United States",
            country_code="US",
            route="South Miami Avenue",
            street_number="3251",
            postal_code="33129",
        ),
    )

    resolved = service.store_picked_place(
        match=picked_match, place_name="Vizcaya Museum and Gardens"
    )

    assert resolved is not None
    assert geocoder.queries == []
    assert resolved.locality == "Miami"
    assert resolved.poi_id is not None
    stored_poi = cache.pois[0]
    assert stored_poi.poi_name == "Vizcaya Museum and Gardens"
    assert stored_poi.provider == "photon"
    assert stored_poi.formatted_address == picked_match.formatted_address
    assert stored_poi.street_number == "3251"
    assert cache.localities[0].timezone_name == "America/New_York"


MIAMI_STREET_ADDRESS_MATCH = _match(
    importance=0.00007,
    latitude=25.7727,
    longitude=-80.1988,
    address=PlaceAddress(
        administrative_area_level_2="Miami-Dade County",
        locality="Miami",
        administrative_area_level_1="Florida",
        country="United States",
        country_code="US",
        route="Southwest North River Drive",
        street_number="236",
        postal_code="33130",
    ),
    display_name=None,
    viewport=None,
    provider_place_id="node/1",
    place_types=["place", "house"],
)


def test_an_address_is_searched_again_without_the_neighborhood_when_nothing_answers() -> None:
    """A plan in "Downtown" Miami still finds "236 SW North River Drive".

    Nominatim answers only when every comma-separated part of the query is in
    its record, and a house is filed under the city, not under "Downtown". The
    first query, with "Downtown", gets no answer, so the service asks again
    without it and stores the house as a poi in Miami. Without the retry the
    neighborhood the user named earlier would refuse a valid address.
    """
    service, geocoder, _, cache = _service(
        matches=[MIAMI_STREET_ADDRESS_MATCH], timezone_name="America/New_York"
    )
    geocoder.words_with_no_answer = ["Downtown"]

    resolved = service.resolve(
        place_name="236 SW North River Drive",
        neighborhood="Downtown",
        locality="Miami",
        administrative_area_level_1="Florida",
        country="United States",
    )

    assert geocoder.queries == [
        "236 SW North River Drive, Downtown, Miami, Florida, United States",
        "236 SW North River Drive, Miami, Florida, United States",
    ]
    assert resolved is not None
    assert resolved.locality == "Miami"
    assert resolved.poi_id is not None
    assert cache.pois[0].street_number == "236"


def test_the_sublocality_is_dropped_after_the_neighborhood_and_the_city_is_kept() -> None:
    """Every retry drops one more narrow area, and no retry drops the city.

    The neighborhood goes first, then the sublocality. The city, state, and
    country stay in every query, because a search without them could store a
    place in another city.
    """
    service, geocoder, _, _ = _service(matches=[MIAMI_STREET_ADDRESS_MATCH])
    geocoder.words_with_no_answer = ["Downtown", "Brickell"]

    service.resolve(
        place_name="236 SW North River Drive",
        neighborhood="Downtown",
        sublocality="Brickell",
        locality="Miami",
    )

    assert geocoder.queries == [
        "236 SW North River Drive, Downtown, Brickell, Miami",
        "236 SW North River Drive, Brickell, Miami",
        "236 SW North River Drive, Miami",
    ]


def test_a_search_for_areas_only_is_not_retried_without_them() -> None:
    """A neighborhood named without a landmark is searched once.

    The area name is the thing being looked for, so dropping it would look up
    the city instead and store a different place than the one the user named.
    """
    service, geocoder, _, cache = _service(matches=[MIAMI_STREET_ADDRESS_MATCH])
    geocoder.words_with_no_answer = ["Downtown"]

    resolved = service.resolve(
        place_name=None,
        neighborhood="Downtown",
        locality="Miami",
    )

    assert resolved is None
    assert geocoder.queries == ["Downtown, Miami"]
    assert cache.localities == []
