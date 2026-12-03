"""Turn a locality, a borough, a neighborhood, or a landmark name into one cached place.

`PlaceResolutionService` is the only class the rest of the application uses
to resolve a place. It reads `caches.locality` and `caches.poi` first. On a
miss it asks a `PlaceGeocoder` for matches, keeps the highest-importance match
among those in the area the user named (or among all of them when none
carries that name), searching a landmark or an address again without its
neighborhood and sublocality when the first search finds nothing, and asks a `TimezoneLookup` for the timezone only when
that locality is not already stored. When a different place ranks almost as
high as the best one, as Belém in Lisbon does next to Belém in Brazil, it
raises `PlaceNameIsAmbiguous` instead of picking one, so the user is asked
which place they mean. Place names are compared with `place_names_match`,
which ignores case and accents. A locality is a city or a town; the
address levels use Google's names (`locality`, `sublocality`, `neighborhood`),
which each geocoder class translates its own answer into. Callers never import
the geocoder library. This service owns the `caches.*` stored functions.
`get_locality` and `get_poi` are public because the plan steps read a cached
locality or landmark by id. `get_poi_photo` and `set_poi_photo` are public
because the location step caches a landmark's reference photo on its
`caches.poi` row. `get_locality_photo` and `set_locality_photo` do the same on
`caches.locality`.

In the app the geocoder is `NominatimPlaceGeocoder`. A cached row never
expires, so a place that is stored once is reused by every later plan.
"""

from typing import Protocol
from uuid import uuid4

from backend.bin.db_service import DbService
from backend.place.place_names import normalize_place_name, place_names_match
from backend.schemas.models import (
    CachedLocality,
    CachedPlacePhoto,
    CachedPoi,
    PlaceAddress,
    PlaceMatch,
    PlaceViewport,
    ResolvedPlace,
)


# A different place whose importance is at least this share of the best
# match's importance is a real alternative, so the user is asked which one
# they mean. Nominatim's numbers for a bare name show where the line falls:
# Paris, Texas is 0.59 of Paris, France and Brooklyn, Illinois is 0.63 of
# Brooklyn, New York, so neither is asked about; Belém in Lisbon is 0.75 of
# Belém in Brazil, Portland, Maine is 0.85 of Portland, Oregon, and
# Cambridge, Massachusetts is 0.96 of Cambridge, England, so those are.
CLOSE_RANK_IMPORTANCE_SHARE = 0.7


class PlaceNameIsAmbiguous(Exception):
    """Raised by `resolve` when the name fits several different places that rank about the same.

    Picking the highest-ranked one silently stored Belém in Brazil, or a
    village in Guinea-Bissau, for a user who meant Belém in Lisbon. The
    caller asks the user which place they mean instead, and the user's answer
    ("Lisbon", "the one in Portugal") narrows the next lookup.

    Attributes:
        place_descriptions: One short description per place, best ranked
            first, such as "Belém, Pará, Brazil" and "Belém, Lisbon, Portugal".
    """

    def __init__(self, *, place_descriptions: list[str]) -> None:
        """Keep the places the user must choose between.

        Args:
            place_descriptions: One description per place, best ranked first.
        """
        self.place_descriptions = place_descriptions
        super().__init__("; ".join(place_descriptions))


def _match_is_in_a_named_area(
    *, address: PlaceAddress, named_area_names: list[str]
) -> bool:
    """Say whether a match's locality, sublocality, or neighborhood equals a name the user gave.

    The user can name an area at any of the three levels, and a geocoder can
    file the same name at a different level than the user did: Claude may
    store Brooklyn as a locality while the geocoder files it as the
    sublocality of New York. Every level of the match is compared with every
    name, so either filing counts. Case and accents are ignored
    (`place_names_match`), because Claude copies the user's spelling: a
    user who types "Belem" means Belém.

    Args:
        address: The address of one geocoder match.
        named_area_names: The neighborhood, sublocality, and locality the user named.

    Returns:
        True when one of the match's area levels holds one of those names.
    """
    match_area_values = [
        area_value
        for area_value in (address.locality, address.sublocality, address.neighborhood)
        if area_value is not None
    ]
    for named_area_name in named_area_names:
        for match_area_value in match_area_values:
            if place_names_match(
                first_place_name=match_area_value, second_place_name=named_area_name
            ):
                return True
    return False


def _keep_matches_in_a_named_area(
    *, matches: list[PlaceMatch], named_area_names: list[str]
) -> list[PlaceMatch]:
    """Keep the matches whose locality, sublocality, or neighborhood is a name the user gave.

    Nominatim returns places whose current name differs from the query. For
    "Amsterdam" it lists New York, which was once New Amsterdam, with a
    higher importance than Amsterdam in the Netherlands. Ranking every match
    stored New York for a user who asked for Amsterdam, so only the matches
    in a named area are kept. When no match has such a name, as with "NYC"
    against a locality of "New York", every match is kept, so a nickname
    still resolves. A landmark alone names no area, and every match is kept.

    Args:
        matches: The geocoder response, in the order it was returned.
        named_area_names: The neighborhood, sublocality, and locality the
            user named.

    Returns:
        The matches to rank, in the geocoder's order.
    """
    if not named_area_names:
        return matches
    matches_in_named_area = [
        match
        for match in matches
        if _match_is_in_a_named_area(
            address=match.address, named_area_names=named_area_names
        )
    ]
    if not matches_in_named_area:
        return matches
    return matches_in_named_area


def _pick_highest_ranked_match(*, candidate_matches: list[PlaceMatch]) -> PlaceMatch | None:
    """Return the match with the highest importance, and the earliest one on a tie.

    Args:
        candidate_matches: The matches to rank, in the geocoder's order.

    Returns:
        The best match, or None when there are no matches.
    """
    if not candidate_matches:
        return None
    best_match = candidate_matches[0]
    for match in candidate_matches[1:]:
        if match.importance > best_match.importance:
            best_match = match
    return best_match


def _identify_the_place_of(*, address: PlaceAddress) -> tuple[str, str, str]:
    """Return the locality, state, and country code that tell one place from another.

    Belém in Brazil comes back three times (the city, the municipality, and
    an administrative area), and all three are one place to the user. Belém
    in Lisbon is a different place because its locality is Lisbon. The names
    are in comparison form, so a spelling with or without accents is the
    same place.

    Args:
        address: The address of one geocoder match.

    Returns:
        The comparison key of the place the match is in.
    """
    locality_key = normalize_place_name(place_name=address.locality or "")
    state_key = normalize_place_name(
        place_name=address.administrative_area_level_1 or ""
    )
    country_key = normalize_place_name(place_name=address.country_code or "")
    return (locality_key, state_key, country_key)


def _describe_place_for_the_user(*, address: PlaceAddress) -> str:
    """Write a match's place the way the user would tell it apart, such as "Belém, Lisbon, Portugal".

    The levels are listed from the narrowest to the country, and a name that
    repeats the level before it is left out, so Belém in Brazil reads
    "Belém, Pará, Brazil" rather than "Belém, Belém, Pará, Brazil".

    Args:
        address: The address of one geocoder match.

    Returns:
        The description Claude reads out when it asks which place is meant.
    """
    description_parts: list[str] = []
    address_levels = (
        address.neighborhood,
        address.sublocality,
        address.locality,
        address.administrative_area_level_1,
        address.country,
    )
    for address_level in address_levels:
        if address_level is None:
            continue
        is_already_listed = any(
            place_names_match(first_place_name=address_level, second_place_name=listed_part)
            for listed_part in description_parts
        )
        if is_already_listed:
            continue
        description_parts.append(address_level)
    return ", ".join(description_parts)


def _locality_is_in_every_named_wider_area(
    *, cached_locality: CachedLocality, named_wider_area_names: list[str]
) -> bool:
    """Say whether a cached locality lies in each state and country the user named.

    Each named wider area must be the locality's state or its country.
    Naming none of them accepts every locality.

    Args:
        cached_locality: One `caches.locality` row with the locality's name.
        named_wider_area_names: The state and the country the user named.

    Returns:
        True when every named wider area is the row's state or country.
    """
    locality_wider_area_names = [
        area_name
        for area_name in (
            cached_locality.administrative_area_level_1,
            cached_locality.country,
        )
        if area_name is not None
    ]
    for named_wider_area_name in named_wider_area_names:
        is_one_of_the_locality_areas = any(
            place_names_match(
                first_place_name=named_wider_area_name, second_place_name=area_name
            )
            for area_name in locality_wider_area_names
        )
        if not is_one_of_the_locality_areas:
            return False
    return True


def _describe_places_ranked_close_to_the_best_match(
    *, candidate_matches: list[PlaceMatch], best_match: PlaceMatch
) -> list[str]:
    """List the different places among the matches that rank close to the best one, best first.

    A match ranks close when its importance is at least
    `CLOSE_RANK_IMPORTANCE_SHARE` of the best match's. Matches in the same
    place (`_identify_the_place_of`) are listed once. One entry means the
    best match has no real rival; more than one means the user must choose.

    Args:
        candidate_matches: The matches that were ranked.
        best_match: The match that ranked highest.

    Returns:
        One description per different place, starting with the best match's.
    """
    lowest_close_importance = best_match.importance * CLOSE_RANK_IMPORTANCE_SHARE
    close_matches = [
        match for match in candidate_matches if match.importance >= lowest_close_importance
    ]
    close_matches.sort(key=lambda match: match.importance, reverse=True)
    place_descriptions: list[str] = []
    listed_place_keys: set[tuple[str, str, str]] = set()
    for match in [best_match, *close_matches]:
        place_key = _identify_the_place_of(address=match.address)
        if place_key in listed_place_keys:
            continue
        listed_place_keys.add(place_key)
        place_descriptions.append(_describe_place_for_the_user(address=match.address))
    return place_descriptions


def _build_viewport_column_values(
    *, viewport: PlaceViewport | None
) -> dict[str, float | None]:
    """Spread a viewport into the four `_viewport_` arguments of the insert functions.

    A missing viewport writes four nulls, which the tables' check allows,
    because a rectangle with some corners missing would not describe an area.

    Args:
        viewport: The rectangle the place covers, or None.

    Returns:
        The four arguments, keyed by stored-function argument name.
    """
    if viewport is None:
        return {
            "_viewport_low_latitude": None,
            "_viewport_low_longitude": None,
            "_viewport_high_latitude": None,
            "_viewport_high_longitude": None,
        }
    return {
        "_viewport_low_latitude": viewport.low_latitude,
        "_viewport_low_longitude": viewport.low_longitude,
        "_viewport_high_latitude": viewport.high_latitude,
        "_viewport_high_longitude": viewport.high_longitude,
    }


class PlaceGeocoder(Protocol):
    """The search operation a geocoder must provide.

    `PlaceResolutionService` depends on this method, not on a vendor class,
    so a test can return a fixed list.
    """

    def search(self, *, query: str) -> list[PlaceMatch]:
        """Return every match for `query`, in the geocoder's list order.

        Args:
            query: The place text to look up.

        Returns:
            The matches. An empty list means the name was not found.
        """


class TimezoneLookup(Protocol):
    """The timezone operation a coordinate lookup must provide.

    The locality row stores the result so a later request for the same
    locality does not call this again.
    """

    def timezone_name(self, *, latitude: float, longitude: float) -> str | None:
        """Return the IANA timezone that contains this point.

        Args:
            latitude: The point's latitude.
            longitude: The point's longitude.

        Returns:
            The timezone name, or None when the point has no timezone.
        """


class PlaceResolutionService:
    """Resolve a place name to a `caches.locality` row and an optional poi.

    A locality-only name that already has one cached row is returned
    immediately. A landmark name that already has one cached poi is returned
    with that poi's locality. Anything else is geocoded, then inserted.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        place_geocoder: PlaceGeocoder,
        timezone_lookup: TimezoneLookup,
    ) -> None:
        """Store the cache, the geocoder, and the timezone lookup.

        Nothing is contacted here. `resolve` reads the cache first and calls
        the geocoder only on a miss.

        Args:
            db_service: Reads and writes `caches.locality` and `caches.poi`.
            place_geocoder: Returns matches for a place name.
            timezone_lookup: Computes an IANA timezone from coordinates.
        """
        self._db_service = db_service
        self._place_geocoder = place_geocoder
        self._timezone_lookup = timezone_lookup

    def resolve(
        self,
        *,
        place_name: str | None,
        neighborhood: str | None = None,
        sublocality: str | None = None,
        locality: str | None,
        administrative_area_level_1: str | None = None,
        country: str | None = None,
    ) -> ResolvedPlace | None:
        """Return the cached place for this landmark or area, or None.

        None means the user did not name a place, or the geocoder returned no
        usable match. The caller then asks the user to name the place again
        instead of planning from a missing locality. A landmark is stored as
        a poi whose locality comes from the match address. The named
        neighborhood, sublocality, and locality are passed to
        `_keep_matches_in_a_named_area`, so a geocoder hit in another place
        cannot win just because it ranks higher. The state and the country
        are added to the geocoder query, so "Cambridge" with "Massachusetts"
        finds only the Cambridge there. That is how the user's answer to an
        ambiguity question narrows the next lookup.

        A landmark or an address is searched with its neighborhood and
        sublocality first and, when the geocoder returns nothing, again
        without them (`_search_dropping_narrow_areas_until_found`). Nominatim
        requires every comma-separated part of the query to match, and a
        street record in OpenStreetMap has no neighborhood part, so a plan
        that names "Downtown" would otherwise refuse "236 SW North River
        Drive". The filter above still prefers matches in the named areas.

        When a different place ranks close to the best match
        (`_describe_places_ranked_close_to_the_best_match`), nothing is stored
        and `PlaceNameIsAmbiguous` is raised with the places to choose from.

        A neighborhood or a sublocality without a landmark resolves to the
        locality it sits in, with no poi row: "Brooklyn" stores New York, and
        the returned place carries Brooklyn as its sublocality so the caller
        can keep the borough on the schedule. The plan needs it later to
        search inside Brooklyn.

        Args:
            place_name: The landmark the user named, or None.
            neighborhood: The neighborhood the user named, such as DUMBO, or None.
            sublocality: The borough or district the user named, such as
                Brooklyn, or None.
            locality: The city or town the user named, or None.
            administrative_area_level_1: The state or province the user
                named, or None.
            country: The country the user named, or None.

        Returns:
            The resolved place, or None when it cannot be stored.

        Raises:
            PlaceNameIsAmbiguous: Different places rank close to each other,
                so the user has to say which one they mean.
        """
        named_area_names = [
            area_name
            for area_name in (neighborhood, sublocality, locality)
            if area_name is not None
        ]
        named_wider_area_names = [
            area_name
            for area_name in (administrative_area_level_1, country)
            if area_name is not None
        ]
        if place_name is None and not named_area_names:
            return None
        cached_place = self._read_cached_place(
            place_name=place_name,
            named_area_names=named_area_names,
            locality=locality,
            named_wider_area_names=named_wider_area_names,
        )
        if cached_place is not None:
            return cached_place
        matches = self._search_dropping_narrow_areas_until_found(
            place_name=place_name,
            neighborhood=neighborhood,
            sublocality=sublocality,
            city_and_wider_area_names=[
                area_name
                for area_name in (locality, *named_wider_area_names)
                if area_name is not None
            ],
        )
        candidate_matches = _keep_matches_in_a_named_area(
            matches=matches, named_area_names=named_area_names
        )
        chosen_match = _pick_highest_ranked_match(candidate_matches=candidate_matches)
        if chosen_match is None:
            return None
        close_place_descriptions = _describe_places_ranked_close_to_the_best_match(
            candidate_matches=candidate_matches, best_match=chosen_match
        )
        if len(close_place_descriptions) > 1:
            raise PlaceNameIsAmbiguous(place_descriptions=close_place_descriptions)
        return self._insert_or_reuse_locality_and_poi_rows(
            match=chosen_match,
            place_name=place_name,
            named_area_names=named_area_names,
        )

    def store_picked_place(self, *, match: PlaceMatch, place_name: str) -> ResolvedPlace | None:
        """Store a place the person picked from an address suggestion, with no geocoder call.

        `resolve` searches a geocoder by name, which is right for a name Claude
        extracted from free text. A picked suggestion already is the geocoder's
        answer, so searching again would cost a request and could land on a
        different place with the same name. This method stores the picked
        match as a `caches.poi` row and its `caches.locality` row through the
        same code `resolve` uses, so both paths reuse a locality and a landmark
        that is already cached.

        Args:
            match: The suggestion the person picked, as a geocoder match.
            place_name: The name to store the landmark under. For a street
                address this is the house number and street.

        Returns:
            The stored place, or None when the address has no locality,
            country, or timezone to store it under.
        """
        return self._insert_or_reuse_locality_and_poi_rows(
            match=match, place_name=place_name, named_area_names=[]
        )

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Load one cached locality by id.

        A plan and a landmark row both store this id. The plan steps read
        the locality name and country from it, and a cached landmark is
        returned with its locality's timezone.

        Args:
            locality_id: The `caches.locality` id.

        Returns:
            The stored locality, or None when the id is missing.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="caches.get_locality",
            parameters={"_locality_id": locality_id},
            row_model=CachedLocality,
        )

    def get_poi(self, *, poi_id: str) -> CachedPoi | None:
        """Load one cached landmark by id.

        A plan stores this id when the user named a landmark. The location
        step loads that row for the single location card.

        Args:
            poi_id: The `caches.poi` id.

        Returns:
            The stored landmark, or None when the id is missing.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="caches.get_poi",
            parameters={"_poi_id": poi_id},
            row_model=CachedPoi,
        )

    def get_poi_photo(self, *, poi_id: str) -> CachedPlacePhoto | None:
        """Load the cached photo lookup result for one landmark, if it is fresh.

        None means the location step must look the photo up: the landmark was
        never looked up, or the last lookup is past its time to live. A
        result whose `photo_url` is None is a fresh miss.

        Args:
            poi_id: The `caches.poi` id.

        Returns:
            The cached result, or None when there is no fresh result.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="caches.get_poi_photo",
            parameters={"_poi_id": poi_id},
            row_model=CachedPlacePhoto,
        )

    def set_poi_photo(self, *, poi_id: str, photo_url: str | None) -> None:
        """Store the photo lookup result on the landmark's `caches.poi` row.

        Args:
            poi_id: The `caches.poi` id.
            photo_url: The thumbnail URL, or None when the lookup found no photo.
        """
        self._db_service.call_sp_one_or_none(
            sp_name="caches.set_poi_photo",
            parameters={"_poi_id": poi_id, "_photo_url": photo_url},
            row_model=CachedPoi,
        )

    def get_locality_photo(self, *, locality_id: str) -> CachedPlacePhoto | None:
        """Load the cached photo lookup result for one locality, if it is fresh.

        None means the caller must look the photo up: the locality was never
        looked up, or the last lookup is past its time to live. A result
        whose `photo_url` is None is a fresh miss.

        Args:
            locality_id: The `caches.locality` id.

        Returns:
            The cached result, or None when there is no fresh result.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="caches.get_locality_photo",
            parameters={"_locality_id": locality_id},
            row_model=CachedPlacePhoto,
        )

    def set_locality_photo(self, *, locality_id: str, photo_url: str | None) -> None:
        """Store the photo lookup result on the locality's `caches.locality` row.

        Args:
            locality_id: The `caches.locality` id.
            photo_url: The thumbnail URL, or None when the lookup found no photo.
        """
        self._db_service.call_sp_one_or_none(
            sp_name="caches.set_locality_photo",
            parameters={"_locality_id": locality_id, "_photo_url": photo_url},
            row_model=CachedLocality,
        )

    def _read_cached_place(
        self,
        *,
        place_name: str | None,
        named_area_names: list[str],
        locality: str | None,
        named_wider_area_names: list[str],
    ) -> ResolvedPlace | None:
        """Return a stored place when one row matches the name exactly.

        Several rows with the same name are not a hit. The geocoder has to
        rank those. One row is enough, and that path does not compute a
        timezone because the locality row already has one. Only a request
        that names a locality and nothing narrower can be answered from
        `caches.locality`: a borough or a neighborhood has no row of its own,
        so "Brooklyn" goes to the geocoder, which knows it is in New York.
        When the user also named a state or a country, only rows in it count,
        so "Cambridge, Massachusetts" is not answered with a cached Cambridge
        in England.

        Args:
            place_name: The landmark the user named, or None.
            named_area_names: The neighborhood, sublocality, and locality the
                user named.
            locality: The city or town the user named, or None.
            named_wider_area_names: The state and the country the user named.

        Returns:
            The stored place, or None when the cache cannot answer.
        """
        if place_name is not None:
            return self._read_cached_poi(place_name=place_name, locality=locality)
        names_only_a_locality = named_area_names == [locality]
        if not names_only_a_locality or locality is None:
            return None
        cached_localities = [
            cached_locality
            for cached_locality in self._find_localities_by_name(locality=locality)
            if _locality_is_in_every_named_wider_area(
                cached_locality=cached_locality,
                named_wider_area_names=named_wider_area_names,
            )
        ]
        if len(cached_localities) != 1:
            return None
        return self._resolved_from_locality(
            cached_locality=cached_localities[0], cached_poi=None
        )

    def _read_cached_poi(
        self, *, place_name: str, locality: str | None
    ) -> ResolvedPlace | None:
        """Return the locality for a landmark when exactly one poi matches.

        When the user also named a locality, only a poi in a locality of that
        name counts, so "Central Park" cached for one city is not returned for
        a request in another. A name that matches more than one poi is not a
        hit.

        Args:
            place_name: The landmark name the user typed.
            locality: The city or town the user named, or None.

        Returns:
            The poi and its locality, or None when the name is missing,
            shared, or cached only for a different locality.
        """
        candidates: list[tuple[CachedPoi, CachedLocality]] = []
        for cached_poi in self._find_pois_by_name(poi_name=place_name):
            cached_locality = self.get_locality(locality_id=cached_poi.locality_id)
            if cached_locality is None:
                continue
            is_in_another_locality = locality is not None and not place_names_match(
                first_place_name=cached_locality.locality, second_place_name=locality
            )
            if is_in_another_locality:
                continue
            candidates.append((cached_poi, cached_locality))
        if len(candidates) != 1:
            return None
        cached_poi, cached_locality = candidates[0]
        return self._resolved_from_locality(
            cached_locality=cached_locality, cached_poi=cached_poi
        )

    def _query(self, *, place_name: str | None, named_area_names: list[str]) -> str:
        """Build the geocoder query from the names the user gave, most specific first.

        A landmark and its areas are sent together, such as
        "Brooklyn Bridge Park, Brooklyn, New York", so the geocoder can prefer
        the landmark in that area. Any one name alone is sent by itself.

        Args:
            place_name: The landmark the user named, or None.
            named_area_names: Every area the user named, from the neighborhood
                out to the country, most specific first.

        Returns:
            The query string.
        """
        query_parts: list[str] = []
        if place_name is not None:
            query_parts.append(place_name)
        query_parts.extend(named_area_names)
        return ", ".join(query_parts)

    def _search_dropping_narrow_areas_until_found(
        self,
        *,
        place_name: str | None,
        neighborhood: str | None,
        sublocality: str | None,
        city_and_wider_area_names: list[str],
    ) -> list[PlaceMatch]:
        """Search the geocoder, removing the neighborhood and then the sublocality until it answers.

        Nominatim only returns a result when every comma-separated part of the
        query matches it. OpenStreetMap files a street or a house under its
        city, not under a neighborhood such as "Downtown", so
        "236 SW North River Drive, Downtown, Miami" finds nothing while
        "236 SW North River Drive, Miami" finds the house. The neighborhood and
        the sublocality are the narrowest names and the least reliable ones, so
        they are the first to go. The city, state, and country stay in every
        attempt: without them the search could answer with a place in another
        city.

        Only a search for a landmark or an address retries. For a search that
        names only areas, the area names are the thing being looked for, and
        removing them would look up a different place.

        Each retry is another geocoder call, so a retry happens only after an
        empty answer.

        Args:
            place_name: The landmark or address the user named, or None.
            neighborhood: The neighborhood the user named, or None.
            sublocality: The borough or district the user named, or None.
            city_and_wider_area_names: The city, state, and country the user
                named, most specific first, which every attempt keeps.

        Returns:
            The matches of the first attempt that returned any, or an empty
            list when every attempt returned nothing.
        """
        narrow_area_names = [
            area_name
            for area_name in (neighborhood, sublocality)
            if area_name is not None
        ]
        area_name_attempts: list[list[str]] = [
            [*narrow_area_names, *city_and_wider_area_names]
        ]
        if place_name is not None:
            names_left_after_dropping_each_narrow_area = [
                narrow_area_names[drop_count:]
                for drop_count in range(1, len(narrow_area_names) + 1)
            ]
            for names_left in names_left_after_dropping_each_narrow_area:
                area_name_attempts.append([*names_left, *city_and_wider_area_names])
        for area_names in area_name_attempts:
            query = self._query(place_name=place_name, named_area_names=area_names)
            matches = self._place_geocoder.search(query=query)
            if matches:
                return matches
        return []

    def _insert_or_reuse_locality_and_poi_rows(
        self,
        *,
        match: PlaceMatch,
        place_name: str | None,
        named_area_names: list[str],
    ) -> ResolvedPlace | None:
        """Insert `caches.locality` and `caches.poi` rows, reusing a locality row that already exists.

        The timezone lookup runs only for a new locality. A landmark also
        inserts a poi whose name is the name the user typed, so the next
        request can find it. A match with no locality, no country, or no
        country code is not stored, because the locality row needs all three
        to be told apart from another place with the same name.

        An area-only request has no poi row to keep its borough and
        neighborhood, so when the match is a borough or a neighborhood the
        returned place carries the match's own. That is how "Brooklyn", even
        when Claude filed it as a locality, comes back as the sublocality
        Brooklyn of the locality New York. When the match is the locality
        itself (`_match_is_the_locality`), its borough is left off, because it
        is only the borough the city's centre point falls in: "Mexico City"
        must not come back as the Cuauhtémoc borough.

        Args:
            match: The geocoder match that won the ranking.
            place_name: The landmark name, or None for an area-only request.
            named_area_names: The neighborhood, sublocality, and locality the
                user named, narrowest first.

        Returns:
            The stored place, or None when the address has no locality,
            country, or country code, or the new locality has no timezone.
        """
        address = match.address
        if not address.locality or not address.country or not address.country_code:
            return None
        match_is_the_locality = self._match_is_the_locality(
            match=match, place_name=place_name, named_area_names=named_area_names
        )
        cached_locality = self._find_locality_by_identity(
            locality=address.locality,
            administrative_area_level_1=address.administrative_area_level_1,
            country_code=address.country_code,
        )
        if cached_locality is None:
            timezone_name = self._timezone_lookup.timezone_name(
                latitude=match.latitude,
                longitude=match.longitude,
            )
            if timezone_name is None:
                return None
            cached_locality = self._insert_locality(
                match=match,
                match_is_the_locality=match_is_the_locality,
                timezone_name=timezone_name,
            )
        if place_name is not None:
            cached_poi = self._insert_poi_row_or_return_existing_row(
                place_name=place_name,
                locality_id=cached_locality.locality_id,
                match=match,
            )
            return self._resolved_from_locality(
                cached_locality=cached_locality, cached_poi=cached_poi
            )
        resolved_area = self._resolved_from_locality(
            cached_locality=cached_locality, cached_poi=None
        )
        if match_is_the_locality:
            return resolved_area
        return resolved_area.model_copy(
            update={
                "sublocality": address.sublocality,
                "neighborhood": address.neighborhood,
            }
        )

    def _match_is_the_locality(
        self,
        *,
        match: PlaceMatch,
        place_name: str | None,
        named_area_names: list[str],
    ) -> bool:
        """Say whether the match describes the locality itself, not a place inside it.

        A new locality row is often created from a landmark's address or a
        borough's address. The landmark's viewport, id, and full address are
        not the locality's, so they are copied onto the locality row only when
        the match is the locality. That is true when the user named no
        landmark and either the narrowest name they gave is the match's
        locality, or the match has no sublocality or neighborhood. "Miami"
        passes the second test. "Mexico City" passes the first, even though
        Nominatim files the city's centre point in the borough Cuauhtémoc.
        "Brooklyn" fails both: its match is the borough of New York, and its
        rectangle is the borough's, not the city's.

        Args:
            match: The geocoder match that won the ranking.
            place_name: The landmark name, or None for an area-only request.
            named_area_names: The neighborhood, sublocality, and locality the
                user named, narrowest first.

        Returns:
            True when the match is the locality itself.
        """
        if place_name is not None:
            return False
        match_locality = match.address.locality
        narrowest_named_area = named_area_names[0] if named_area_names else None
        names_the_match_locality = (
            match_locality is not None
            and narrowest_named_area is not None
            and place_names_match(
                first_place_name=narrowest_named_area, second_place_name=match_locality
            )
        )
        if names_the_match_locality:
            return True
        has_a_narrower_area = (
            match.address.sublocality is not None
            or match.address.neighborhood is not None
        )
        return not has_a_narrower_area

    def _insert_poi_row_or_return_existing_row(
        self, *, place_name: str, locality_id: str, match: PlaceMatch
    ) -> CachedPoi:
        """Insert a `caches.poi` row for this landmark and locality, or return the existing row.

        The next request for this landmark in this locality should find the
        row here instead of calling the geocoder again. An existing row is
        returned as it is, so the cards and locations that point at it keep
        the same place.

        Args:
            place_name: The landmark name the user typed.
            locality_id: The locality row this landmark belongs to.
            match: The geocoder match for the landmark.

        Returns:
            The stored landmark row.
        """
        for cached_poi in self._find_pois_by_name(poi_name=place_name):
            if cached_poi.locality_id == locality_id:
                return cached_poi
        return self._insert_poi(
            poi_id=uuid4().hex,
            poi_name=place_name,
            locality_id=locality_id,
            match=match,
        )

    def _resolved_from_locality(
        self, *, cached_locality: CachedLocality, cached_poi: CachedPoi | None
    ) -> ResolvedPlace:
        """Copy a stored locality, and an optional poi, into a `ResolvedPlace`.

        Latitude and longitude are the landmark point when a poi was
        resolved. The locality point is the same for every landmark in that
        locality, so a photo lookup at the locality point returns one image
        for every card. A locality-only place keeps the locality point, and
        has no sublocality or neighborhood here because only a poi row stores
        them; `_insert_or_reuse_locality_and_poi_rows` adds them from a fresh
        geocoder answer.

        Args:
            cached_locality: The `caches.locality` row.
            cached_poi: The landmark row the caller already loaded, or None
                for a locality-only place.

        Returns:
            The place the caller stores on the plan.
        """
        latitude = cached_locality.latitude
        longitude = cached_locality.longitude
        poi_id = None
        sublocality = None
        neighborhood = None
        if cached_poi is not None:
            latitude = cached_poi.latitude
            longitude = cached_poi.longitude
            poi_id = cached_poi.poi_id
            sublocality = cached_poi.sublocality
            neighborhood = cached_poi.neighborhood
        return ResolvedPlace(
            locality_id=cached_locality.locality_id,
            poi_id=poi_id,
            locality=cached_locality.locality,
            sublocality=sublocality,
            neighborhood=neighborhood,
            administrative_area_level_1=cached_locality.administrative_area_level_1,
            country=cached_locality.country,
            country_code=cached_locality.country_code,
            latitude=latitude,
            longitude=longitude,
            timezone_name=cached_locality.timezone_name,
        )

    def _find_localities_by_name(self, *, locality: str) -> list[CachedLocality]:
        """Return every cached locality with this name, ignoring case.

        One row means the place was resolved before and can be reused. More
        than one row means the name is shared, so the caller geocodes instead
        of choosing a stored row.

        Args:
            locality: The locality name to look up.

        Returns:
            The matching locality rows. Empty when the name is not cached.
        """
        return self._db_service.call_sp_many(
            sp_name="caches.find_localities_by_name",
            parameters={"_locality": locality},
            row_model=CachedLocality,
        )

    def _find_pois_by_name(self, *, poi_name: str) -> list[CachedPoi]:
        """Return every cached landmark with this name, ignoring case.

        One row means the landmark was resolved before. More than one row
        means the name is shared, so the caller geocodes instead.

        Args:
            poi_name: The landmark name to look up.

        Returns:
            The matching poi rows. Empty when the name is not cached.
        """
        return self._db_service.call_sp_many(
            sp_name="caches.find_pois_by_name",
            parameters={"_poi_name": poi_name},
            row_model=CachedPoi,
        )

    def _find_locality_by_identity(
        self,
        *,
        locality: str,
        administrative_area_level_1: str | None,
        country_code: str,
    ) -> CachedLocality | None:
        """Return the cached locality for this name, state, and country code.

        A null state matches a stored null state. The caller uses this after
        a geocoder match so an existing locality keeps its timezone.

        Args:
            locality: The locality name from the geocoder address.
            administrative_area_level_1: The state or province, or None.
            country_code: The two-letter country code.

        Returns:
            The stored locality, or None when this identity is new.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="caches.find_locality_by_identity",
            parameters={
                "_locality": locality,
                "_administrative_area_level_1": administrative_area_level_1,
                "_country_code": country_code,
            },
            row_model=CachedLocality,
        )

    def _insert_locality(
        self, *, match: PlaceMatch, match_is_the_locality: bool, timezone_name: str
    ) -> CachedLocality:
        """Insert one locality from a geocoder match by calling `caches.insert_locality`.

        The name, state, and country identify the row and come from the
        match's address. The county and the point always come from the match.
        The full address, the viewport, the place types, and the geocoder's id
        describe the match itself, so they are written only when
        `match_is_the_locality` is True; otherwise they would describe a
        landmark or a borough. Reading the row back confirms the database
        accepted the coordinates and the timezone that later requests will
        reuse.

        Args:
            match: The geocoder match whose address names this locality.
            match_is_the_locality: True when the match is the locality itself.
            timezone_name: The IANA timezone at the match's point.

        Returns:
            The row `caches.insert_locality` returned.
        """
        address = match.address
        formatted_address = None
        viewport = None
        place_types: list[str] = []
        provider_place_id = None
        if match_is_the_locality:
            formatted_address = match.formatted_address
            viewport = match.viewport
            place_types = match.place_types
            provider_place_id = match.provider_place_id
        return self._db_service.call_sp_one(
            sp_name="caches.insert_locality",
            parameters={
                "_locality_id": uuid4().hex,
                "_locality": address.locality,
                "_administrative_area_level_1": address.administrative_area_level_1,
                "_country": address.country,
                "_country_code": address.country_code,
                "_administrative_area_level_2": address.administrative_area_level_2,
                "_formatted_address": formatted_address,
                "_latitude": match.latitude,
                "_longitude": match.longitude,
                **_build_viewport_column_values(viewport=viewport),
                "_place_types": place_types,
                "_provider": match.provider,
                "_provider_place_id": provider_place_id,
                "_timezone_name": timezone_name,
            },
            row_model=CachedLocality,
        )

    def _insert_poi(
        self, *, poi_id: str, poi_name: str, locality_id: str, match: PlaceMatch
    ) -> CachedPoi:
        """Insert one landmark from a geocoder match by calling `caches.insert_poi`.

        `locality_id` must already be a `caches.locality` row. `poi_name` is
        the landmark name the user typed. Every other value is the geocoder's
        answer, so the row keeps the borough, the neighborhood, the street,
        and the area the landmark covers.

        Args:
            poi_id: The id for the new row.
            poi_name: The landmark name the user typed.
            locality_id: The locality row this landmark belongs to.
            match: The geocoder match for the landmark.

        Returns:
            The row `caches.insert_poi` returned.
        """
        address = match.address
        return self._db_service.call_sp_one(
            sp_name="caches.insert_poi",
            parameters={
                "_poi_id": poi_id,
                "_poi_name": poi_name,
                "_locality_id": locality_id,
                "_display_name": match.display_name,
                "_formatted_address": match.formatted_address,
                "_administrative_area_level_2": address.administrative_area_level_2,
                "_sublocality": address.sublocality,
                "_neighborhood": address.neighborhood,
                "_route": address.route,
                "_street_number": address.street_number,
                "_postal_code": address.postal_code,
                "_latitude": match.latitude,
                "_longitude": match.longitude,
                **_build_viewport_column_values(viewport=match.viewport),
                "_place_types": match.place_types,
                "_provider": match.provider,
                "_provider_place_id": match.provider_place_id,
            },
            row_model=CachedPoi,
        )
