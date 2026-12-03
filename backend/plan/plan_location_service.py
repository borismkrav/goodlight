"""Turn a finished shoot schedule into saved location option cards.

`PlanLocationService` builds up to three cards in the plan's search area: the
city, narrowed to the borough and neighborhood when the schedule names them.
A plan whose schedule names a landmark gets no cards when the schedule is
confirmed, because `PlanService` approves that landmark as the location then.
The user can still ask for cards later, and the landmark stays the location
until a card is approved. Each suggested name is checked against that city and borough, and a confirmed card
is saved immediately. Open slots keep asking for places until the slots are full or
`MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW` suggestion calls in a row add no
card (a raising call counts as one). Unresolved rows are then written for the
empty slots. A name already stored or already rejected is not stored
again, including when the first answer repeats a place. Approve marks a
card. Reject hides that card and asks for a replacement so the open slot
is filled. Retry does that same fill for an unresolved slot. A steering message
in a session replaces that session's pending cards and leaves the stored schedule in
place.

Every card belongs to one session, and a plan can have a set of cards in each of
its sessions. A ready card points at its own place through `poi_id`, the
`caches.poi` row the suggested name resolved to. The place's name,
coordinates, and photo live only on that row, and the view
`planner.location_options` joins them into the card when it is read, so this
service writes a place photo to `caches.poi` and never onto a card. A card
also records the place of the schedule it was scouted for: the locality,
borough, neighborhood, and landmark (`scouted_for_locality_id`,
`scouted_for_sublocality`, `scouted_for_neighborhood`, `scouted_for_poi_id`).
A card whose scouted-for place the plan's schedule no longer names is
outdated: it is shown dimmed and cannot be approved or rejected. Every session of
the plan shares one list of the places already shown or rejected for the
plan's current place, so a session
never offers a place another session already showed or the user refused. Once a
session's card is approved, that session's cards are finished and cannot be approved
or rejected again, but other sessions can still replace the approved location.

This service owns the `planner.*location_option*` stored functions, because
it is the only code that reads or writes location cards. It never writes
the plan row or a message: `PlanService` saves the plan status before and
after each card search and appends `LOCATION_OPTIONS_INTRO`, the sentence
shown above the cards.
"""

import logging
import math
from dataclasses import dataclass, field
from typing import NamedTuple
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from backend.agent.agent_service import AgentSession
from backend.bin.db_service import DbService
from backend.place.place_resolution_service import (
    PlaceNameIsAmbiguous,
    PlaceResolutionService,
)
from backend.plan.location_candidate_service import LocationCandidateService
from backend.plan.location_photo_lookup_service import LocationPhotoLookupService
from backend.schemas.models import (
    CachedLocality,
    LocationCandidate,
    LocationOption,
    LocationOptionCard,
    Plan,
)

CITY_SLOT_COUNT = 3


class AcceptedPlace(NamedTuple):
    """A suggested place that resolved to a `caches.poi` row inside the plan's city.

    `ResolvedPlace.poi_id` can be None for a city-only lookup. A card must
    point at a place, so `_accept_candidate` returns this type, whose
    `poi_id` is always set, and the code that stores the card does not have
    to check it again.

    Attributes:
        poi_id: The `caches.poi` row the name resolved to.
        latitude: The place's latitude, used for the photo lookup.
        longitude: The place's longitude, used for the photo lookup.
    """

    poi_id: str
    latitude: float
    longitude: float


class ScoutedForArea(NamedTuple):
    """The borough and neighborhood a plan's schedule names, which narrow its search area.

    A card is stamped with these when it is stored, and compared with them
    when it is read, so cards found in Brooklyn are outdated once the
    schedule says Queens. They are text because a borough or a neighborhood
    has no cache row of its own.

    Attributes:
        sublocality: The borough, such as Brooklyn, or None.
        neighborhood: The neighborhood, such as DUMBO, or None.
    """

    sublocality: str | None
    neighborhood: str | None


# Claude is asked for at least this many names per call, so one name that
# fails the area check does not leave a single open slot with no fallback.
MIN_PLACES_PER_SUGGESTION_CALL = 3
# The search stops after this many suggestion calls in a row that add no card.
MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW = 3
# A place counts as inside the plan's city when it is this close to the city point,
# because Nominatim often names a borough or district instead of the city.
CITY_MATCH_RADIUS_KILOMETERS = 60.0
EARTH_RADIUS_KILOMETERS = 6371.0
logger = logging.getLogger(name=__name__)
LOCATION_OPTIONS_INTRO = (
    "These are the locations that match this shoot. "
    "Choose one to lock it into the plan."
)


def _normalize_name(*, place_name: str) -> str:
    """Return a place name in lowercase with surrounding spaces removed."""
    return place_name.casefold().strip()


@dataclass
class ExcludedPlaces:
    """The places one location search must not store or suggest again.

    A place is excluded by name and by its `caches.poi` row. The name check
    stops a repeat before the geocoder is called, and the name list is what
    Claude is told to avoid. The `poi_id` check is needed as well, because two
    different names can resolve to the same place: a rejected "Pier 1" would
    otherwise come back as "Pier 1 at Brooklyn Bridge Park". The search
    changes this object in place as it stores cards.

    Attributes:
        names_by_normalized_name: Each name's normalized form mapped to the
            name as first seen. The normalized key is for the duplicate check,
            and the original is what Claude is told to avoid.
        poi_ids: The `caches.poi` rows already shown, rejected, or approved.
    """

    names_by_normalized_name: dict[str, str] = field(default_factory=dict)
    poi_ids: set[str] = field(default_factory=set)

    def add_place(self, *, place_name: str | None, poi_id: str | None) -> None:
        """Exclude one place by its name and its `caches.poi` row, when each is known."""
        if place_name is not None:
            self.names_by_normalized_name.setdefault(
                _normalize_name(place_name=place_name), place_name
            )
        if poi_id is not None:
            self.poi_ids.add(poi_id)

    def add_card(self, *, location_option: LocationOption) -> None:
        """Exclude the place a stored card shows."""
        self.add_place(
            place_name=location_option.location_option_name,
            poi_id=location_option.poi_id,
        )

    def add_every_place_of(self, *, other_places: "ExcludedPlaces") -> None:
        """Exclude every place another list excludes."""
        for normalized_name, place_name in other_places.names_by_normalized_name.items():
            self.names_by_normalized_name.setdefault(normalized_name, place_name)
        self.poi_ids.update(other_places.poi_ids)

    def is_name_excluded(self, *, place_name: str) -> bool:
        """Say whether a place with this name, ignoring case and spaces, is excluded."""
        return _normalize_name(place_name=place_name) in self.names_by_normalized_name

    def list_names_for_claude(self) -> list[str]:
        """Return the excluded names as first seen, the list Claude is told to avoid."""
        return list(self.names_by_normalized_name.values())


def _scouted_for_area_of(*, plan: Plan) -> ScoutedForArea:
    """Return the borough and neighborhood the plan's current schedule names.

    A plan with no schedule yet names neither.

    Args:
        plan: The plan with its current schedule.

    Returns:
        The borough and neighborhood, each None when not named.
    """
    if plan.shoot_schedule is None:
        return ScoutedForArea(sublocality=None, neighborhood=None)
    return ScoutedForArea(
        sublocality=plan.shoot_schedule.sublocality,
        neighborhood=plan.shoot_schedule.neighborhood,
    )


def _area_names_differ(*, first_name: str | None, second_name: str | None) -> bool:
    """Say whether two borough or neighborhood names are different areas.

    Two missing names are the same area. Case is ignored, the same way the
    stored functions compare these names, so "brooklyn" and "Brooklyn" are
    one borough.

    Args:
        first_name: One name, or None.
        second_name: The other name, or None.

    Returns:
        True when exactly one is missing, or both are set and differ.
    """
    if first_name is None or second_name is None:
        return first_name is not second_name
    return first_name.casefold() != second_name.casefold()


def _is_outdated(*, option: LocationOption, plan: Plan) -> bool:
    """Say whether a card was scouted for a place the plan no longer has.

    The place is the locality, the borough, the neighborhood, and the
    landmark. A schedule change that keeps all four, such as a new time,
    leaves every card valid. A move from Brooklyn to Queens outdates the
    Brooklyn cards even though the city is still New York.

    Args:
        option: The stored card.
        plan: The plan with its current schedule.

    Returns:
        True when any part of the card's scouted-for place differs from the plan's.
    """
    plan_area = _scouted_for_area_of(plan=plan)
    locality_changed = option.scouted_for_locality_id != plan.locality_id
    sublocality_changed = _area_names_differ(
        first_name=option.scouted_for_sublocality, second_name=plan_area.sublocality
    )
    neighborhood_changed = _area_names_differ(
        first_name=option.scouted_for_neighborhood, second_name=plan_area.neighborhood
    )
    landmark_changed = option.scouted_for_poi_id != plan.poi_id
    return (
        locality_changed
        or sublocality_changed
        or neighborhood_changed
        or landmark_changed
    )


def _distance_kilometers(
    *,
    first_latitude: float,
    first_longitude: float,
    second_latitude: float,
    second_longitude: float,
) -> float:
    """Return the great-circle distance between two points in kilometers.

    Args:
        first_latitude: Latitude of the first point, in degrees.
        first_longitude: Longitude of the first point, in degrees.
        second_latitude: Latitude of the second point, in degrees.
        second_longitude: Longitude of the second point, in degrees.

    Returns:
        The distance along the earth's surface.
    """
    first_latitude_radians = math.radians(first_latitude)
    second_latitude_radians = math.radians(second_latitude)
    latitude_difference = second_latitude_radians - first_latitude_radians
    longitude_difference = math.radians(second_longitude - first_longitude)
    haversine = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(first_latitude_radians)
        * math.cos(second_latitude_radians)
        * math.sin(longitude_difference / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KILOMETERS * math.asin(math.sqrt(haversine))


class LocationOptionNotFound(Exception):
    """Raised when no `planner.location_option` row has the requested id."""


class LocationOptionRejected(Exception):
    """Raised when a location card cannot be approved or rejected."""

    def __init__(self, detail: str) -> None:
        """Keep the reason the route returns as HTTP 409.

        Args:
            detail: Why this card action cannot complete.
        """
        self.detail = detail
        super().__init__(detail)


class PlanLocationService:
    """Build and update location option cards for one plan.

    Collaborators are passed into `__init__` so tests can replace the
    database, the model, the geocoder, and the photo lookup.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        location_candidate_service: LocationCandidateService,
        place_resolution_service: PlaceResolutionService,
        location_photo_lookup_service: LocationPhotoLookupService,
    ) -> None:
        """Store the database, candidate, place, and photo services.

        Args:
            db_service: Runs the location option stored functions.
            location_candidate_service: Asks Claude for place names and bullets.
            place_resolution_service: Checks that a name lands in the city,
                and reads the cached city and landmark rows.
            location_photo_lookup_service: Finds a reference photo near confirmed coordinates.
        """
        self._db_service = db_service
        self._location_candidate_service = location_candidate_service
        self._place_resolution_service = place_resolution_service
        self._location_photo_lookup_service = location_photo_lookup_service

    def build_location_options(
        self, *, plan: Plan, session: AgentSession, user_steering: str | None = None
    ) -> None:
        """Store up to `CITY_SLOT_COUNT` cards in the plan's city.

        Cards already confirmed on a resumed search stay and only open slots
        are filled. The caller reads the cards with `list_location_cards`.
        A plan whose schedule names a landmark is searched too. The landmark's
        own name is on the list of names to avoid, so it is not offered again.

        Args:
            plan: The plan after its schedule was stored.
            session: The plan's Claude message list.
            user_steering: What the user asked the location to be like, such
                as "a cool architectural location", or None for a search from
                the schedule alone. A search the user asked for in words uses
                them, so the first cards already match the request.
        """
        self._fill_city_slots(plan=plan, session=session, user_steering=user_steering)

    def list_location_cards(
        self, *, plan: Plan, session_id: UUID
    ) -> list[LocationOptionCard]:
        """Return the visible cards of one session, without coordinates.

        The session screen shows these cards. Rejected cards are left out by
        `planner.list_location_options`, so a refused place does not come
        back on a later visit. A card is marked outdated when the plan's
        schedule now names another city or landmark than the card was
        scouted for.

        Args:
            plan: The plan the session belongs to, with its current schedule.
            session_id: The session whose cards to return.

        Returns:
            The session's cards ordered by position.
        """
        return [
            LocationOptionCard.model_validate(
                obj={
                    **option.model_dump(),
                    "is_outdated": _is_outdated(option=option, plan=plan),
                },
            )
            for option in self._list_location_options(session_id=session_id)
        ]

    def cache_hero_photos(self, *, plan: Plan) -> None:
        """Look up and store the photos the plan screen's hero shows.

        The city photo is stored on the city's `caches.locality` row. A plan
        with a landmark also stores the landmark's photo on its
        `caches.poi` row, so the "Show location" toggle works before any
        card exists. A photo that is already stored and fresh is not looked
        up again. A lookup error is logged and skipped, because the hero
        falls back to a plain background without a photo.

        Args:
            plan: The plan whose city and landmark photos to store.
        """
        if plan.locality_id is not None:
            self._cache_locality_photo(locality_id=plan.locality_id)
        if plan.poi_id is not None:
            cached_poi = self._place_resolution_service.get_poi(poi_id=plan.poi_id)
            if cached_poi is not None:
                self._cache_poi_photo(
                    poi_id=cached_poi.poi_id,
                    latitude=cached_poi.latitude,
                    longitude=cached_poi.longitude,
                    place_name=cached_poi.poi_name,
                )

    def retry_location_options(self, *, plan: Plan, session: AgentSession) -> None:
        """Fill slots that are unresolved or empty after a rejection.

        Confirmed cards stay. A rejected card is hidden by the list, so its
        position is open and this search fills it. Names already stored for the
        plan, including rejected ones and those of other sessions, are sent back
        so the replacement is a different place. There is no retry cap.

        Args:
            plan: The plan whose visible cards are short of a full set.
            session: The session whose cards are filled.

        Raises:
            LocationOptionRejected: Every slot already has a visible card.
        """
        existing_options = self._list_location_options(session_id=session.session_id)
        unresolved_options = [
            option for option in existing_options if option.card_state == "unresolved"
        ]
        ready_options = [
            option for option in existing_options if option.card_state == "ready"
        ]
        has_open_slot = bool(unresolved_options) or len(ready_options) < CITY_SLOT_COUNT
        if not has_open_slot:
            raise LocationOptionRejected(detail="no open location slot to fill")
        self._delete_unresolved_location_options(session_id=session.session_id)
        self._fill_city_slots(plan=plan, session=session)

    def revise_location_options(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        user_message: str,
    ) -> None:
        """Replace the visible cards using the user's latest sentence.

        The stored shoot schedule and city stay as they are. This session's
        pending cards are dropped so their positions can hold new places, and
        those names are sent back as names to avoid so Claude does not repeat
        them.

        Args:
            plan: The plan whose cards are being replaced.
            session: The session whose cards are replaced. The caller has
                already appended `user_message`.
            user_message: The sentence that steers the next cards.
        """
        places_shown_before_revision = self._find_places_already_shown_or_rejected(
            plan=plan
        )
        self._delete_pending_location_options(session_id=session.session_id)
        self._delete_unresolved_location_options(session_id=session.session_id)
        self._fill_city_slots(
            plan=plan,
            session=session,
            extra_excluded_places=places_shown_before_revision,
            user_steering=user_message,
        )

    def require_card_open_for_approval(
        self, *, plan: Plan, session_id: UUID, location_option_id: str
    ) -> None:
        """Check that the user can approve this card in this session.

        `PlanService.approve_location_option` calls this first, then approves
        the card and stores its place in one stored function,
        `planner.approve_location_option`, because it is the only class that
        saves the plan. The check is here because this class owns the card
        rules. The plan may already have an approved location. Whoever
        approves last wins, so that is not an error here.

        Args:
            plan: The plan that owns the card.
            session_id: The session the user pressed Approve in.
            location_option_id: The card to approve.

        Raises:
            LocationOptionNotFound: No card has this id.
            LocationOptionRejected: The card is not a ready, current card of this
                session, or this session already approved a card.
        """
        self._require_open_card_of_session(
            plan=plan,
            session_id=session_id,
            location_option_id=location_option_id,
        )

    def reject_location_option(
        self, *, plan: Plan, location_option_id: str, session: AgentSession
    ) -> None:
        """Hide that card and fill its slot with a different place.

        The row stays rejected so a later search can avoid its name. The
        position is then open, and `retry_location_options` asks for a
        replacement. The screen keeps a full set of cards.

        Args:
            plan: The plan that owns the card.
            location_option_id: The card to reject.
            session: The session the user pressed Reject in. The replacement
                card is stored in it.

        Raises:
            LocationOptionNotFound: No card has this id.
            LocationOptionRejected: The card is not a ready, current card of this
                session, or this session already approved a card.
        """
        self._require_open_card_of_session(
            plan=plan,
            session_id=session.session_id,
            location_option_id=location_option_id,
        )
        self._update_location_option_selection(
            location_option_id=location_option_id,
            selection_status="rejected",
        )
        self.retry_location_options(plan=plan, session=session)

    def _find_places_already_shown_or_rejected(self, *, plan: Plan) -> ExcludedPlaces:
        """Return the places a new search must not suggest again.

        Every session of the plan shares this list: any place the plan has shown
        or rejected for its current city and landmark, whichever session it was
        in. So a place the user refused in one session never comes back in
        another. The plan's approved location is on the list too, because a
        landmark the user named has no card, and without this a search would
        offer the place the plan already has.

        Args:
            plan: The plan being searched.

        Returns:
            The stored cards' places, without unresolved slots, and the
            approved location when the plan has one.
        """
        excluded_places = ExcludedPlaces()
        for stored_option in self._list_stored_location_options(plan=plan):
            excluded_places.add_card(location_option=stored_option)
        if plan.shoot_location is not None:
            excluded_places.add_place(
                place_name=plan.shoot_location.location_name,
                poi_id=plan.shoot_location.poi_id,
            )
        return excluded_places

    def _require_open_card_of_session(
        self, *, plan: Plan, session_id: UUID, location_option_id: str
    ) -> None:
        """Check that a card can still be approved or rejected in this session.

        Args:
            plan: The plan the caller says owns the card.
            session_id: The session the user acted in.
            location_option_id: The card to check.

        Raises:
            LocationOptionNotFound: No card has this id.
            LocationOptionRejected: The card is on another plan or in another
                session, is an unresolved slot, was scouted for a city or landmark
                the plan no longer has, or this session already approved a card.
        """
        location_option = self._get_location_option(
            location_option_id=location_option_id
        )
        if location_option.plan_id != plan.plan_id:
            raise LocationOptionRejected(detail="location option is not on this plan")
        if location_option.session_id != session_id:
            raise LocationOptionRejected(
                detail="location option belongs to another session"
            )
        if location_option.card_state != "ready":
            raise LocationOptionRejected(detail="location option is not ready")
        if _is_outdated(option=location_option, plan=plan):
            raise LocationOptionRejected(
                detail="location option was scouted for an earlier city or place"
            )
        session_options = self._list_location_options(session_id=session_id)
        if any(option.selection_status == "approved" for option in session_options):
            raise LocationOptionRejected(
                detail="a location was already approved from this session"
            )

    def _fill_city_slots(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        extra_excluded_places: ExcludedPlaces | None = None,
        user_steering: str | None = None,
    ) -> None:
        """Fill three slots in the resolved city.

        A place is stored once. A repeat in the same answer, or a place
        already shown, rejected, or approved (by name or by the `caches.poi`
        row its name resolves to), is skipped and the slot stays open for
        the next suggestion. A failed or raising suggestion call, or one
        that adds no new place, is retried with the refused names sent back.
        After `MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW` such calls in a row the
        search ends, so a model that keeps failing cannot loop forever.

        Args:
            plan: The plan whose city cards are being built.
            session: The plan's Claude message list.
            extra_excluded_places: Places to avoid on top of the plan's shared
                list of shown and rejected places, such as the pending cards a
                revision just deleted.
            user_steering: The user's sentence for this search. None when the
                user gave no words for this search.
        """
        all_positions = list(range(1, CITY_SLOT_COUNT + 1))
        if plan.locality_id is None or plan.shoot_schedule is None:
            self._store_unresolved_slots(
                plan=plan,
                session_id=session.session_id,
                positions=all_positions,
            )
            return
        cached_locality = self._place_resolution_service.get_locality(
            locality_id=plan.locality_id
        )
        if cached_locality is None:
            self._store_unresolved_slots(
                plan=plan,
                session_id=session.session_id,
                positions=all_positions,
            )
            return

        # returns empty list on the first build since no cards are stored yet;
        # ready, taken and open are all empty lists following from that
        visible_options = self._list_location_options(session_id=session.session_id)
        ready_options = [
            option for option in visible_options if option.card_state == "ready"
        ]
        taken_positions = {option.position for option in ready_options}
        open_positions = [
            position for position in all_positions if position not in taken_positions
        ]
        excluded_places = self._find_places_already_shown_or_rejected(plan=plan)
        for ready_option in ready_options:
            excluded_places.add_card(location_option=ready_option)
        if extra_excluded_places is not None:
            excluded_places.add_every_place_of(other_places=extra_excluded_places)
        failed_suggestion_calls_in_a_row = 0
        while open_positions:
            candidates = self._request_location_candidates(
                plan=plan,
                session=session,
                cached_locality=cached_locality,
                ask_count=max(len(open_positions), MIN_PLACES_PER_SUGGESTION_CALL),
                rejected_names=excluded_places.list_names_for_claude(),
                user_steering=user_steering,
            )
            cards_stored = self._store_candidates_in_open_positions(
                plan=plan,
                session_id=session.session_id,
                candidates=candidates,
                cached_locality=cached_locality,
                open_positions=open_positions,
                excluded_places=excluded_places,
            )
            if cards_stored > 0:
                failed_suggestion_calls_in_a_row = 0
                continue
            failed_suggestion_calls_in_a_row += 1
            if failed_suggestion_calls_in_a_row >= MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW:
                break
        if open_positions:
            self._store_unresolved_slots(
                plan=plan,
                session_id=session.session_id,
                positions=open_positions,
            )

    def _request_location_candidates(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        cached_locality: CachedLocality,
        ask_count: int,
        rejected_names: list[str],
        user_steering: str | None,
    ) -> list[LocationCandidate]:
        """Ask Claude for place names, and return none when the call fails.

        A raised error is logged and becomes an empty list, so the caller
        counts it as one failed suggestion call and tries again.

        Args:
            plan: The plan whose shoot schedule guides the suggestion.
            session: The plan's Claude message list.
            cached_locality: The resolved city row for this plan.
            ask_count: How many places to request.
            rejected_names: Names Claude must not repeat.
            user_steering: The user's sentence for this search, or None.

        Returns:
            The suggested places, or an empty list when the call failed.
        """
        try:
            return self._location_candidate_service.suggest_places(
                session=session,
                locality=cached_locality.locality,
                country=cached_locality.country,
                shoot_schedule=plan.shoot_schedule,
                count=ask_count,
                rejected_names=rejected_names,
                user_steering=user_steering,
            )
        except Exception:
            logger.exception(
                msg=f"Location suggestion call failed for plan {plan.plan_id}"
            )
            return []

    def _store_candidates_in_open_positions(
        self,
        *,
        plan: Plan,
        session_id: UUID,
        candidates: list[LocationCandidate],
        cached_locality: CachedLocality,
        open_positions: list[int],
        excluded_places: ExcludedPlaces,
    ) -> int:
        """Store each new, in-city candidate in the next open slot.

        Stops when no slot is open. A stored card's position is removed from
        `open_positions`.

        Args:
            plan: The plan that owns the cards.
            session_id: The session the cards are stored in.
            candidates: The places Claude suggested, in order.
            cached_locality: The resolved city row for this plan.
            open_positions: Slots still empty. Changed in place.
            excluded_places: Places this search must not store or suggest
                again. Changed in place.

        Returns:
            The number of cards this batch stored.
        """
        cards_stored = 0
        for candidate in candidates:
            if not open_positions:
                break
            stored_a_card = self._store_candidate_when_new(
                plan=plan,
                session_id=session_id,
                candidate=candidate,
                cached_locality=cached_locality,
                position=open_positions[0],
                excluded_places=excluded_places,
            )
            if stored_a_card:
                open_positions.pop(0)
                cards_stored += 1
        return cards_stored

    def _store_candidate_when_new(
        self,
        *,
        plan: Plan,
        session_id: UUID,
        candidate: LocationCandidate,
        cached_locality: CachedLocality,
        position: int,
        excluded_places: ExcludedPlaces,
    ) -> bool:
        """Store the candidate when its place is new and in the plan's city and borough.

        Whatever the outcome, the name is added to `excluded_places`, so it is
        neither stored twice nor suggested again. A name already excluded is
        skipped before the geocoder is called. A name that is new can still
        resolve to a place already excluded (a reworded "Pier 1"), so the
        resolved `poi_id` is checked too. When the place is a repeat or does
        not resolve in the city and borough, nothing is stored and the caller
        keeps that slot open. A stored card points at the `caches.poi` row
        the name resolved to, and the place's photo is stored on that row.

        Args:
            plan: The plan that would own the card.
            session_id: The session the card would be stored in.
            candidate: The place Claude suggested.
            cached_locality: The resolved city row for this plan.
            position: The open slot this card would fill.
            excluded_places: Places this search must not store or suggest
                again. Changed in place.

        Returns:
            True when a ready card was stored.
        """
        is_repeated_name = excluded_places.is_name_excluded(place_name=candidate.name)
        excluded_places.add_place(place_name=candidate.name, poi_id=None)
        if is_repeated_name:
            return False
        accepted_place = self._accept_candidate(
            candidate=candidate,
            cached_locality=cached_locality,
            plan_sublocality=_scouted_for_area_of(plan=plan).sublocality,
        )
        if accepted_place is None:
            return False
        is_repeated_place = accepted_place.poi_id in excluded_places.poi_ids
        excluded_places.add_place(place_name=None, poi_id=accepted_place.poi_id)
        if is_repeated_place:
            return False
        self._cache_poi_photo(
            poi_id=accepted_place.poi_id,
            latitude=accepted_place.latitude,
            longitude=accepted_place.longitude,
            place_name=candidate.name,
        )
        self._store_ready_card(
            plan=plan,
            session_id=session_id,
            position=position,
            candidate=candidate,
            poi_id=accepted_place.poi_id,
        )
        return True

    def _accept_candidate(
        self,
        *,
        candidate: LocationCandidate,
        cached_locality: CachedLocality,
        plan_sublocality: str | None,
    ) -> AcceptedPlace | None:
        """Resolve the suggested name and keep it only when it is in the plan's city and borough.

        One call is one attempt. Nominatim often reports a borough or
        district (for example "City of Westminster") as the place's locality,
        so a place is in the city when its locality name equals the plan's
        locality name or its coordinates are within
        `CITY_MATCH_RADIUS_KILOMETERS` of the plan's locality point.

        When the plan names a borough, the place must also be filed in that
        borough, because the city radius around New York would let Manhattan
        places onto a Brooklyn plan. The borough is checked by name, not by
        the borough's rectangle, because Brooklyn's rectangle also covers
        lower Manhattan. A place the geocoder files in no borough is refused
        too. The neighborhood is not checked: Nominatim's neighborhood names
        are unreliable (it files Wynwood Walls in Overtown), so the
        neighborhood only steers Claude's suggestions.

        A geocoder error is logged and treated as a place that did not
        resolve, so one timeout does not fail the whole search. A name that
        fits several different places (`PlaceNameIsAmbiguous`) is refused
        too: Claude suggested it, so there is no user to ask, and a card for
        the wrong one of them would mislead. The reason a name is refused is
        logged.

        `PlaceResolutionService.resolve` stores every named place as a
        `caches.poi` row, and the card points at that row, so a resolved
        place without a `poi_id` is refused instead of stored as a card with
        no place.

        Args:
            candidate: The name Claude suggested.
            cached_locality: The resolved city row for this plan.
            plan_sublocality: The borough the plan's schedule names, or None.

        Returns:
            The place's `caches.poi` id and point when it is in the city and
            borough, otherwise None.
        """
        try:
            resolved_place = self._place_resolution_service.resolve(
                place_name=candidate.name,
                sublocality=plan_sublocality,
                locality=cached_locality.locality,
            )
        except PlaceNameIsAmbiguous as ambiguous_place_name:
            logger.info(
                msg=(
                    f"Refused {candidate.name!r}: it fits several places: "
                    f"{ambiguous_place_name.place_descriptions}"
                )
            )
            return None
        except Exception:
            logger.exception(msg=f"Place lookup failed for {candidate.name!r}")
            return None
        if resolved_place is None:
            logger.info(msg=f"Refused {candidate.name!r}: geocoder found no match")
            return None
        if resolved_place.poi_id is None:
            logger.info(msg=f"Refused {candidate.name!r}: no landmark row was stored")
            return None
        has_same_locality_name = (
            resolved_place.locality.casefold() == cached_locality.locality.casefold()
        )
        distance_to_city_kilometers = _distance_kilometers(
            first_latitude=resolved_place.latitude,
            first_longitude=resolved_place.longitude,
            second_latitude=cached_locality.latitude,
            second_longitude=cached_locality.longitude,
        )
        is_near_city = distance_to_city_kilometers <= CITY_MATCH_RADIUS_KILOMETERS
        if not has_same_locality_name and not is_near_city:
            logger.info(
                msg=(
                    f"Refused {candidate.name!r}: resolved to "
                    f"{resolved_place.locality!r}, "
                    f"{distance_to_city_kilometers:.0f} km from "
                    f"{cached_locality.locality!r}"
                )
            )
            return None
        is_outside_plan_borough = plan_sublocality is not None and _area_names_differ(
            first_name=resolved_place.sublocality, second_name=plan_sublocality
        )
        if is_outside_plan_borough:
            logger.info(
                msg=(
                    f"Refused {candidate.name!r}: in borough "
                    f"{resolved_place.sublocality!r}, not {plan_sublocality!r}"
                )
            )
            return None
        return AcceptedPlace(
            poi_id=resolved_place.poi_id,
            latitude=resolved_place.latitude,
            longitude=resolved_place.longitude,
        )

    def _cache_locality_photo(self, *, locality_id: str) -> None:
        """Store the city's photo on its `caches.locality` row unless a fresh one is there.

        A found photo is kept for 30 days and a miss for 3 days, decided by
        `caches.get_locality_photo`. A lookup that raises is logged and not
        stored, so the next call tries again.

        Args:
            locality_id: The `caches.locality` id.
        """
        try:
            cached_photo = self._place_resolution_service.get_locality_photo(
                locality_id=locality_id
            )
            if cached_photo is not None:
                return
            cached_locality = self._place_resolution_service.get_locality(
                locality_id=locality_id
            )
            if cached_locality is None:
                return
            photo_url = self._location_photo_lookup_service.photo_for_city(
                latitude=cached_locality.latitude,
                longitude=cached_locality.longitude,
                city_name=cached_locality.locality,
            )
            self._place_resolution_service.set_locality_photo(
                locality_id=locality_id, photo_url=photo_url
            )
        except Exception:
            logger.exception(msg=f"City photo lookup failed for {locality_id!r}")

    def _cache_poi_photo(
        self,
        *,
        poi_id: str,
        latitude: float,
        longitude: float,
        place_name: str,
    ) -> None:
        """Store a reference photo on the place's `caches.poi` row unless a fresh one is there.

        Cards and approved locations read their photo from that row through
        the views `planner.location_options` and `planner.shoot_locations`,
        so this row is the only place a place photo is written. A fresh
        result, including a stored miss, is kept without calling Wikimedia
        Commons; `caches.get_poi_photo` decides what is fresh. A lookup or a
        write that raises is logged and not stored, so the next location
        search tries again. The card is still saved, because the photo is
        optional.

        Args:
            poi_id: The `caches.poi` id of the place.
            latitude: The place's latitude.
            longitude: The place's longitude.
            place_name: The place's name, used when the coordinates have no photo.
        """
        try:
            cached_photo = self._place_resolution_service.get_poi_photo(poi_id=poi_id)
            if cached_photo is not None:
                return
            photo_url = self._location_photo_lookup_service.photo_for_place(
                latitude=latitude,
                longitude=longitude,
                place_name=place_name,
            )
            self._place_resolution_service.set_poi_photo(
                poi_id=poi_id, photo_url=photo_url
            )
        except Exception:
            logger.exception(msg=f"Photo lookup failed for {place_name!r}")

    def _store_ready_card(
        self,
        *,
        plan: Plan,
        session_id: UUID,
        position: int,
        candidate: LocationCandidate,
        poi_id: str,
    ) -> None:
        """Insert one confirmed card as pending and ready.

        The card stores the place's `caches.poi` id with Claude's label and
        bullets. The place's name, coordinates, and photo are read from that
        row whenever the card is read, so they are not written here.

        Args:
            plan: The plan that owns the card.
            session_id: The session the card is stored in.
            position: The slot the card fills.
            candidate: The label and bullets Claude wrote for the place.
            poi_id: The `caches.poi` row of the place the card shows.
        """
        self._insert_location_option(
            plan=plan,
            session_id=session_id,
            poi_id=poi_id,
            position=position,
            label=candidate.label,
            match_bullets=candidate.match_bullets,
            selection_status="pending",
            card_state="ready",
        )

    def _store_unresolved_slots(
        self, *, plan: Plan, session_id: UUID, positions: list[int]
    ) -> None:
        """Insert one unresolved row, with no place, for each empty position of a session.

        Args:
            plan: The plan that owns the rows.
            session_id: The session the rows are stored in.
            positions: The slots the search could not fill.
        """
        for position in positions:
            self._insert_location_option(
                plan=plan,
                session_id=session_id,
                poi_id=None,
                position=position,
                label=None,
                match_bullets=[],
                selection_status=None,
                card_state="unresolved",
            )

    def _insert_location_option(
        self,
        *,
        plan: Plan,
        session_id: UUID,
        poi_id: str | None,
        position: int,
        label: str | None,
        match_bullets: list[str],
        selection_status: str | None,
        card_state: str,
    ) -> None:
        """Insert one location card by calling `planner.insert_location_option`.

        The location search writes a ready card as soon as a place passes the city
        check, or an unresolved card when the search could not fill a slot.
        The card is stored under the given session, stamped with the locality,
        borough, neighborhood, and landmark of the plan's schedule when the
        search started, so a later schedule change can tell the card is
        outdated.

        Args:
            plan: The plan that owns the card, with the schedule the search used.
            session_id: The session the card is stored in.
            poi_id: The `caches.poi` row of the card's place, or None for an
                unresolved slot.
            position: The slot the card fills.
            label: A short tag, or None for an unresolved slot.
            match_bullets: Why the place fits, empty for an unresolved slot.
            selection_status: `pending` for a ready card, None otherwise.
            card_state: `ready` or `unresolved`.
        """
        plan_area = _scouted_for_area_of(plan=plan)
        self._db_service.call_sp_one(
            sp_name="planner.insert_location_option",
            parameters={
                "_location_option_id": uuid4().hex,
                "_plan_id": plan.plan_id,
                "_session_id": session_id,
                "_scouted_for_locality_id": plan.locality_id,
                "_scouted_for_sublocality": plan_area.sublocality,
                "_scouted_for_neighborhood": plan_area.neighborhood,
                "_scouted_for_poi_id": plan.poi_id,
                "_poi_id": poi_id,
                "_position": position,
                "_label": label,
                "_match_bullets": Jsonb(obj=match_bullets),
                "_selection_status": selection_status,
                "_card_state": card_state,
            },
            row_model=LocationOption,
        )

    def _list_location_options(self, *, session_id: UUID) -> list[LocationOption]:
        """Return the visible location cards of one session.

        Pending, approved, and unresolved cards are returned. Rejected cards
        are left out so a later visit does not show them again.

        Args:
            session_id: The session whose cards to load.

        Returns:
            One `LocationOption` per visible card, ordered by position.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_location_options",
            parameters={"_session_id": session_id},
            row_model=LocationOption,
        )

    def _list_stored_location_options(self, *, plan: Plan) -> list[LocationOption]:
        """Return every card stored for the plan's current place.

        The screen uses `_list_location_options`, which leaves rejected cards
        out and reads one session. A search still needs the names of every card of
        every session, rejected ones included, so it does not suggest the same
        place again. Cards scouted for an earlier city, borough, neighborhood,
        or landmark are not returned.

        Args:
            plan: The plan whose cards to load.

        Returns:
            One `LocationOption` per stored card.
        """
        plan_area = _scouted_for_area_of(plan=plan)
        return self._db_service.call_sp_many(
            sp_name="planner.list_stored_location_options",
            parameters={
                "_plan_id": plan.plan_id,
                "_scouted_for_locality_id": plan.locality_id,
                "_scouted_for_sublocality": plan_area.sublocality,
                "_scouted_for_neighborhood": plan_area.neighborhood,
                "_scouted_for_poi_id": plan.poi_id,
            },
            row_model=LocationOption,
        )

    def _get_location_option(self, *, location_option_id: str) -> LocationOption:
        """Load one location card by id.

        Args:
            location_option_id: The id stored on `planner.location_option`.

        Returns:
            The stored card.

        Raises:
            LocationOptionNotFound: No row has this id.
        """
        location_option = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_location_option",
            parameters={"_location_option_id": location_option_id},
            row_model=LocationOption,
        )
        if location_option is None:
            raise LocationOptionNotFound
        return location_option

    def _update_location_option_selection(
        self, *, location_option_id: str, selection_status: str
    ) -> LocationOption:
        """Set approve or reject on one ready card and return the updated card.

        Args:
            location_option_id: The card to update.
            selection_status: `approved` or `rejected`.

        Returns:
            The card as stored after the update.

        Raises:
            LocationOptionNotFound: No ready card has this id.
        """
        location_option = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_location_option_selection",
            parameters={
                "_location_option_id": location_option_id,
                "_selection_status": selection_status,
            },
            row_model=LocationOption,
        )
        if location_option is None:
            raise LocationOptionNotFound
        return location_option

    def _delete_pending_location_options(self, *, session_id: UUID) -> None:
        """Delete a session's pending ready cards so a later message can fill those positions.

        Approved cards stay. The caller records the deleted names and passes
        them as names to avoid on the next suggestion. The unique position
        constraint would reject a new card in a slot a pending row still holds.

        Args:
            session_id: The session whose pending cards to clear.
        """
        self._db_service.call_sp_many(
            sp_name="planner.delete_pending_location_options",
            parameters={"_session_id": session_id},
            row_model=LocationOption,
        )

    def _delete_unresolved_location_options(self, *, session_id: UUID) -> None:
        """Delete a session's unresolved cards before a retry.

        Confirmed cards stay.

        Args:
            session_id: The session whose unresolved slots to clear.
        """
        self._db_service.call_sp_many(
            sp_name="planner.delete_unresolved_location_options",
            parameters={"_session_id": session_id},
            row_model=LocationOption,
        )
