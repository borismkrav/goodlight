"""Checks how `PlanLocationService` stores location cards and fills open slots.

These tests use a recording database that answers the location option
stored functions, and fakes for Claude, the geocoder, and the photo lookup.
They do not open Postgres or call Claude. A card must carry the row id the
insert function expects, must point at its own `caches.poi` row, and a search
must not store the same place twice.

The fake database keeps the `caches.poi` rows the fake geocoder stores, and
joins a card's `poi_id` to them when the card is read, the way the view
`planner.location_options` does.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest

from backend.plan.location_candidate_service import SUGGEST_PLACES_SYSTEM_PROMPT
from backend.plan.plan_location_service import (
    MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW,
    LocationOptionRejected,
    PlanLocationService,
)
from backend.schemas.models import (
    CachedLocality,
    CachedPlacePhoto,
    CachedPoi,
    LocationCandidate,
    LocationOption,
    Plan,
    ResolvedPlace,
    ShootSchedule,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    OTHER_SESSION_ID,
    PLAN_ID,
    build_stored_plan,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake


class RecordingLocationDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps inserted location cards and `caches.poi` rows."""

    def __init__(self) -> None:
        """Start with no inserted cards and no stored places."""
        self.inserted_location_options: list[LocationOption] = []
        self.stored_pois: dict[str, CachedPoi] = {}

    def insert_location_option(self, **card_columns: object) -> LocationOption:
        """Keep the card built from the `planner.insert_location_option` arguments.

        Args:
            **card_columns: One argument per `planner.location_option` column.

        Returns:
            The card, as the stored function would return it.
        """
        location_option = self._read_card_with_its_place(card_columns=card_columns)
        self.inserted_location_options.append(location_option)
        return location_option

    def _read_card_with_its_place(self, *, card_columns: dict[str, object]) -> LocationOption:
        """Build the card the view `planner.location_options` would return.

        The insert arguments hold only the card's `poi_id`. The view adds the
        place's name, borough, neighborhood, coordinates, and photo from that
        `caches.poi` row, so this fake reads them from `stored_pois`.

        Args:
            card_columns: The insert arguments, without the leading `_`.

        Returns:
            The card with its place's details, or without them for an
            unresolved slot or a place this fake does not store.
        """
        card_poi_id = card_columns["poi_id"]
        card_place = None
        if card_poi_id is not None:
            card_place = self.stored_pois.get(str(card_poi_id))
        place_columns: dict[str, object] = {}
        if card_place is not None:
            place_columns = {
                "location_option_name": card_place.poi_name,
                "sublocality": card_place.sublocality,
                "neighborhood": card_place.neighborhood,
                "latitude": card_place.latitude,
                "longitude": card_place.longitude,
                "photo_url": card_place.photo_url,
            }
        return LocationOption.model_validate({**card_columns, **place_columns})


def _session() -> Any:
    """Return a stand-in for the `AgentSession` of the session the cards belong to."""
    return SimpleNamespace(session_id=SESSION_ID)


def _location_service(*, recording_db: RecordingLocationDb) -> PlanLocationService:
    """Build a location service whose only real collaborator is the database fake."""
    return PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, object()),
        place_resolution_service=cast(Any, object()),
        location_photo_lookup_service=cast(Any, object()),
    )


def _plan() -> Plan:
    """Build the smallest plan the insert helpers need."""
    return build_stored_plan(
        created_at=datetime(year=2026, month=10, day=7, tzinfo=UTC),
        user_request="architecture in Miami",
        plan_status="shoot_schedule",
        shoot_schedule_status="schedule_collected",
    )


def test_unresolved_slot_sets_location_option_id() -> None:
    """An empty slot is stored with the row id the insert function expects."""
    recording_db = RecordingLocationDb()
    location_service = _location_service(recording_db=recording_db)

    location_service._store_unresolved_slots(
        plan=_plan(), session_id=SESSION_ID, positions=[1]
    )

    stored_card = recording_db.inserted_location_options[0]
    assert stored_card.location_option_id
    assert stored_card.card_state == "unresolved"
    assert stored_card.position == 1


def test_ready_card_sets_location_option_id() -> None:
    """A confirmed place is stored with the row id the insert function expects.

    The card stores the place's `poi_id`, and its name is read from that
    `caches.poi` row.
    """
    recording_db = RecordingLocationDb()
    recording_db.stored_pois["poi-perez"] = CachedPoi(
        poi_id="poi-perez",
        poi_name="Perez Art Museum",
        locality_id="city-1",
        latitude=25.78,
        longitude=-80.18,
        provider="nominatim",
        retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
    )
    location_service = _location_service(recording_db=recording_db)

    location_service._store_ready_card(
        plan=_plan(),
        session_id=SESSION_ID,
        position=2,
        candidate=LocationCandidate(
            name="Perez Art Museum",
            label="Coastal",
            match_bullets=["Open sky", "Water", "Concrete"],
        ),
        poi_id="poi-perez",
    )

    (stored_card,) = recording_db.inserted_location_options
    assert stored_card.location_option_id
    assert stored_card.card_state == "ready"
    assert stored_card.poi_id == "poi-perez"
    assert stored_card.location_option_name == "Perez Art Museum"


def test_suggestion_exception_stops_the_city_search() -> None:
    """A model that keeps raising ends the search after a fixed number of calls.

    A budget of None means keep filling open slots, so the failed-call limit
    is what stops the loop. The open slots are stored unresolved.
    """

    class RaisingCandidates:
        """Stand-in for `LocationCandidateService` that fails every suggestion call."""

        def __init__(self) -> None:
            """Start with no calls."""
            self.calls = 0

        def suggest_places(self, **kwargs: object) -> list[LocationCandidate]:
            """Record the call and raise.

            Args:
                kwargs: The suggestion arguments. Unused.

            Raises:
                RuntimeError: Always, so the search has to stop.
            """
            del kwargs
            self.calls += 1
            raise RuntimeError("suggestion stopped")

    class SearchDb(RecordingLocationDb):
        """Stand-in for `DbService` that lists no cards."""

        def list_location_options(self, *, session_id: UUID) -> list[LocationOption]:
            """Return no cards so every slot is open.

            Args:
                session_id: Unused.

            Returns:
                An empty list.
            """
            del session_id
            return []

        def list_stored_location_options(
            self,
            *,
            plan_id: UUID,
            scouted_for_locality_id: str | None,
            scouted_for_sublocality: str | None,
            scouted_for_neighborhood: str | None,
            scouted_for_poi_id: str | None,
        ) -> list[LocationOption]:
            """Return no cards, so no place is held back.

            Args:
                plan_id: Unused.
                scouted_for_locality_id: Unused.
                scouted_for_sublocality: Unused.
                scouted_for_neighborhood: Unused.
                scouted_for_poi_id: Unused.

            Returns:
                An empty list.
            """
            del (
                plan_id,
                scouted_for_locality_id,
                scouted_for_sublocality,
                scouted_for_neighborhood,
                scouted_for_poi_id,
            )
            return []

    candidates = RaisingCandidates()
    recording_db = SearchDb()
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AcceptingPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, object()),
    )
    plan = _plan()
    plan.locality_id = "city-1"
    plan.shoot_schedule = ShootSchedule(subject="architecture", time_of_day="sunset")

    location_service._fill_city_slots(plan=plan, session=_session())

    assert candidates.calls == MAX_FAILED_SUGGESTION_CALLS_IN_A_ROW
    unresolved_cards = [
        card
        for card in recording_db.inserted_location_options
        if card.card_state == "unresolved"
    ]
    assert len(unresolved_cards) == 3


def _miami() -> CachedLocality:
    """Return the city the slot tests resolve against."""
    return CachedLocality(
        locality_id="city-1",
        locality="Miami",
        administrative_area_level_1="Florida",
        country="United States",
        country_code="US",
        provider="nominatim",
        retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
        latitude=25.76,
        longitude=-80.19,
        timezone_name="America/New_York",
    )


def _candidate(name: str) -> LocationCandidate:
    """Return one suggested place with the three bullets a card stores.

    Args:
        name: The place name on the card.
    """
    return LocationCandidate(
        name=name,
        label="Coastal",
        match_bullets=["Open sky", "Water", "Concrete"],
    )


def _ready_card(
    *,
    location_option_id: str,
    position: int,
    name: str,
    session_id: UUID = SESSION_ID,
) -> LocationOption:
    """Return one stored ready card of the plan's city, as the view returns it.

    Args:
        location_option_id: The row id.
        position: The slot from 1 to 3.
        name: The place name, from the card's `caches.poi` row.
        session_id: The session the card belongs to.
    """
    return LocationOption(
        location_option_id=location_option_id,
        plan_id=PLAN_ID,
        session_id=session_id,
        scouted_for_locality_id="city-1",
        poi_id=f"poi-{name}",
        position=position,
        location_option_name=name,
        label="Coastal",
        match_bullets=["Open sky", "Water", "Concrete"],
        photo_url=None,
        latitude=25.78,
        longitude=-80.18,
        selection_status="pending",
        card_state="ready",
    )


class ScriptedCandidates:
    """Stand-in for `LocationCandidateService` that returns one scripted batch per call."""

    def __init__(self, *, batches: list[list[LocationCandidate]]) -> None:
        """Store the batches in call order.

        Args:
            batches: Each entry is the list one `suggest_places` call returns.
        """
        self._batches = batches
        self.rejected_names_per_call: list[list[str]] = []

    def suggest_places(self, **kwargs: object) -> list[LocationCandidate]:
        """Return the next batch and record the names the caller said to avoid.

        Args:
            kwargs: The suggestion arguments. `rejected_names` is recorded.

        Returns:
            The next scripted batch. An extra call returns no places.
        """
        rejected_names = kwargs.get("rejected_names", [])
        recorded_names = [str(name) for name in rejected_names] if isinstance(rejected_names, list) else []
        self.rejected_names_per_call.append(recorded_names)
        if not self._batches:
            return []
        return self._batches.pop(0)


class AcceptingPlaces:
    """Stand-in for `PlaceResolutionService` that knows only Miami.

    Like the real `resolve`, every named place is stored as a `caches.poi`
    row, here in the dictionary the fake database also reads, so a stored
    card can be joined to its place's name and photo.
    """

    def __init__(self, *, stored_pois: dict[str, CachedPoi]) -> None:
        """Share the `caches.poi` rows with the fake database.

        Args:
            stored_pois: The fake database's place rows, keyed by `poi_id`.
                Changed in place.
        """
        self.stored_pois = stored_pois
        self.photo_looked_up_poi_ids: set[str] = set()

    def get_locality(self, *, locality_id: str) -> CachedLocality:
        """Return Miami as the plan's cached city.

        Args:
            locality_id: Unused. This fake holds one city.
        """
        del locality_id
        return _miami()

    def resolve(
        self,
        *,
        place_name: str,
        sublocality: str | None,
        locality: str,
    ) -> ResolvedPlace:
        """Store a Miami place for any suggested name and return it.

        Args:
            place_name: The suggested name. It becomes the `caches.poi`
                name and part of its id. The coordinates are fixed.
            sublocality: Unused. This fake files no place in a borough.
            locality: Unused. This fake always answers Miami.

        Returns:
            A resolved Miami place with its `poi_id`.
        """
        del sublocality, locality
        poi_id = f"poi-{place_name}"
        self.stored_pois.setdefault(
            poi_id,
            CachedPoi(
                poi_id=poi_id,
                poi_name=place_name,
                locality_id="city-1",
                latitude=25.78,
                longitude=-80.18,
                provider="nominatim",
                retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
            ),
        )
        return ResolvedPlace(
            locality_id="city-1",
            poi_id=poi_id,
            locality="Miami",
            country="United States",
            country_code="US",
            latitude=25.78,
            longitude=-80.18,
            timezone_name="America/New_York",
        )

    def get_poi_photo(self, *, poi_id: str) -> CachedPlacePhoto | None:
        """Return the stored photo result, or None when the place was never looked up.

        Args:
            poi_id: The `caches.poi` id.
        """
        if poi_id not in self.photo_looked_up_poi_ids:
            return None
        return CachedPlacePhoto(photo_url=self.stored_pois[poi_id].photo_url)

    def set_poi_photo(self, *, poi_id: str, photo_url: str | None) -> None:
        """Store the photo result on the place's row, as `caches.set_poi_photo` does.

        Args:
            poi_id: The `caches.poi` id.
            photo_url: The thumbnail URL, or None for a miss.
        """
        self.stored_pois[poi_id] = self.stored_pois[poi_id].model_copy(
            update={"photo_url": photo_url}
        )
        self.photo_looked_up_poi_ids.add(poi_id)


class SilentPhotos:
    """Stand-in for `LocationPhotoLookupService` that finds no photo."""

    def photo_for_place(self, *, latitude: float, longitude: float, place_name: str) -> None:
        """Return no photo.

        Args:
            latitude: Unused.
            longitude: Unused.
            place_name: Unused.
        """
        del latitude, longitude, place_name


class CitySearchDb(RecordingLocationDb):
    """Stand-in for `DbService` that holds city cards and hides rejected ones from the list."""

    def __init__(self, *, stored_cards: list[LocationOption] | None = None) -> None:
        """Start from the cards the test already stored.

        Args:
            stored_cards: Rows that exist before the search. None starts empty.
        """
        super().__init__()
        self.stored_cards = list(stored_cards or [])
        self.inserted_location_options = self.stored_cards

    def list_location_options(self, *, session_id: UUID) -> list[LocationOption]:
        """Return the cards of one session that the screen is allowed to show.

        Args:
            session_id: The session whose cards to return.

        Returns:
            Pending, approved, and unresolved cards. Rejected cards are omitted.
        """
        return [
            card
            for card in self.stored_cards
            if card.session_id == session_id
            and (card.card_state == "unresolved" or card.selection_status in {"pending", "approved"})
        ]

    def list_stored_location_options(
        self,
        *,
        plan_id: UUID,
        scouted_for_locality_id: str | None,
        scouted_for_sublocality: str | None,
        scouted_for_neighborhood: str | None,
        scouted_for_poi_id: str | None,
    ) -> list[LocationOption]:
        """Return every stored card of the plan for one scouted-for place, rejected ones too.

        Args:
            plan_id: Unused. Every stored card is on the one plan.
            scouted_for_locality_id: The city the cards were scouted for.
            scouted_for_sublocality: The borough the cards were scouted for, or None.
            scouted_for_neighborhood: The neighborhood the cards were scouted for, or None.
            scouted_for_poi_id: The landmark the cards were scouted for, or None.
        """
        del plan_id
        return [
            card
            for card in self.stored_cards
            if card.scouted_for_locality_id == scouted_for_locality_id
            and card.scouted_for_sublocality == scouted_for_sublocality
            and card.scouted_for_neighborhood == scouted_for_neighborhood
            and card.scouted_for_poi_id == scouted_for_poi_id
        ]

    def get_location_option(self, *, location_option_id: str) -> LocationOption:
        """Return one stored card by id.

        Args:
            location_option_id: The row id.
        """
        for card in self.stored_cards:
            if card.location_option_id == location_option_id:
                return card
        raise AssertionError(location_option_id)

    def update_location_option_selection(
        self, *, location_option_id: str, selection_status: str
    ) -> LocationOption:
        """Mark one card approved or rejected.

        Args:
            location_option_id: The row id.
            selection_status: `approved` or `rejected`.
        """
        card = self.get_location_option(location_option_id=location_option_id)
        card.selection_status = selection_status
        return card

    def delete_unresolved_location_options(self, *, session_id: UUID) -> list[LocationOption]:
        """Remove one session's unresolved rows before a retry.

        Args:
            session_id: The session whose unresolved rows go.
        """
        is_unresolved_here = lambda card: (
            card.card_state == "unresolved" and card.session_id == session_id
        )
        unresolved_cards = [card for card in self.stored_cards if is_unresolved_here(card)]
        self.stored_cards = [card for card in self.stored_cards if not is_unresolved_here(card)]
        self.inserted_location_options = self.stored_cards
        return unresolved_cards

    def insert_location_option(self, **card_columns: object) -> LocationOption:
        """Keep the card, joined to its place, in the same list the search reads back.

        Args:
            **card_columns: One argument per `planner.location_option` column.
        """
        location_option = self._read_card_with_its_place(card_columns=card_columns)
        self.stored_cards.append(location_option)
        self.inserted_location_options = self.stored_cards
        return location_option


def _city_plan() -> Plan:
    """Return a city plan whose schedule is complete."""
    plan = _plan()
    plan.locality_id = "city-1"
    plan.plan_status = "draft_submitted"
    plan.shoot_schedule_status = "confirmed"
    plan.shoot_schedule = ShootSchedule(subject="architecture", time_of_day="sunset")
    return plan


def test_suggest_places_prompt_requires_different_places() -> None:
    """The suggestion prompt tells Claude the places in one answer must differ."""
    assert "different place" in SUGGEST_PLACES_SYSTEM_PROMPT


def test_fill_city_slots_stores_each_place_once() -> None:
    """A repeated name in the first answer is not stored twice.

    The first call returns the same place twice. The open slot is filled
    from the next call, and that call is told the names already stored.
    """
    candidates = ScriptedCandidates(
        batches=[
            [_candidate("Perez Art Museum"), _candidate("Perez Art Museum"), _candidate("South Pointe")],
            [_candidate("Vizcaya")],
        ]
    )
    recording_db = CitySearchDb()
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AcceptingPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service._fill_city_slots(plan=_city_plan(), session=_session())

    ready_names = [
        card.location_option_name
        for card in recording_db.list_location_options(session_id=SESSION_ID)
        if card.card_state == "ready"
    ]
    assert ready_names == ["Perez Art Museum", "South Pointe", "Vizcaya"]
    assert "Perez Art Museum" in candidates.rejected_names_per_call[1]
    assert "South Pointe" in candidates.rejected_names_per_call[1]


class AliasPlaces(AcceptingPlaces):
    """Stand-in for `PlaceResolutionService` that resolves "(PAMM)" to the museum.

    A real geocoder files a reworded name under the place it already knows,
    so two different names can share one `caches.poi` row.
    """

    def resolve(
        self,
        *,
        place_name: str,
        sublocality: str | None,
        locality: str,
    ) -> ResolvedPlace:
        """Resolve "Perez Art Museum (PAMM)" to the row of "Perez Art Museum".

        Args:
            place_name: The suggested name.
            sublocality: Unused.
            locality: Unused.
        """
        canonical_name = place_name.removesuffix(" (PAMM)")
        return super().resolve(
            place_name=canonical_name,
            sublocality=sublocality,
            locality=locality,
        )


def test_fill_city_slots_skips_a_new_name_for_a_place_already_stored() -> None:
    """A reworded name that resolves to a stored place does not become a second card.

    The names differ, so the name check lets the second one through, but it
    resolves to the same `caches.poi` row as the first card.
    """
    candidates = ScriptedCandidates(
        batches=[
            [
                _candidate("Perez Art Museum"),
                _candidate("Perez Art Museum (PAMM)"),
                _candidate("South Pointe"),
            ],
            [_candidate("Vizcaya")],
        ]
    )
    recording_db = CitySearchDb()
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AliasPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service._fill_city_slots(plan=_city_plan(), session=_session())

    ready_names = [
        card.location_option_name
        for card in recording_db.list_location_options(session_id=SESSION_ID)
        if card.card_state == "ready"
    ]
    assert ready_names == ["Perez Art Museum", "South Pointe", "Vizcaya"]


def test_rejecting_a_card_fills_the_open_slot_with_a_new_place() -> None:
    """Rejecting one ready card asks for a replacement so three cards remain.

    The rejected name is sent on the next suggestion so that place is not
    stored again.
    """
    rejected_card = _ready_card(location_option_id="card-1", position=1, name="Bayside")
    recording_db = CitySearchDb(
        stored_cards=[
            rejected_card,
            _ready_card(location_option_id="card-2", position=2, name="South Pointe"),
            _ready_card(location_option_id="card-3", position=3, name="Vizcaya"),
        ]
    )
    candidates = ScriptedCandidates(batches=[[_candidate("Perez Art Museum")]])
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AcceptingPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service.reject_location_option(
        plan=_city_plan(),
        location_option_id="card-1",
        session=_session(),
    )

    visible_cards = recording_db.list_location_options(session_id=SESSION_ID)
    visible_names = [card.location_option_name for card in visible_cards if card.card_state == "ready"]
    assert sorted(visible_names) == ["Perez Art Museum", "South Pointe", "Vizcaya"]
    assert "Bayside" in candidates.rejected_names_per_call[0]


class BoroughPlaces(AcceptingPlaces):
    """Stand-in that reports a borough name for one place and Miami for the rest."""

    def resolve(
        self,
        *,
        place_name: str,
        sublocality: str | None,
        locality: str,
    ) -> ResolvedPlace | None:
        """Return a borough-named place for "Wynwood", nothing for "Nowhere", Miami otherwise.

        Args:
            place_name: The suggested name.
            sublocality: Unused.
            locality: Unused.

        Returns:
            The resolved place, or None for "Nowhere".
        """
        if place_name == "Nowhere":
            return None
        resolved_place = super().resolve(
            place_name=place_name,
            sublocality=sublocality,
            locality=locality,
        )
        if place_name == "Wynwood":
            return resolved_place.model_copy(update={"locality": "Miami-Dade County"})
        return resolved_place


def test_rejecting_a_card_retries_after_a_refused_name() -> None:
    """One refused name does not leave the open slot unresolved.

    The first answer holds only a name the geocoder cannot find. The search
    asks again, and the second answer fills the slot.
    """
    recording_db = CitySearchDb(
        stored_cards=[
            _ready_card(location_option_id="card-1", position=1, name="Bayside"),
            _ready_card(location_option_id="card-2", position=2, name="South Pointe"),
            _ready_card(location_option_id="card-3", position=3, name="Vizcaya"),
        ]
    )
    candidates = ScriptedCandidates(
        batches=[[_candidate("Nowhere")], [_candidate("Perez Art Museum")]]
    )
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, BoroughPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service.reject_location_option(
        plan=_city_plan(),
        location_option_id="card-1",
        session=_session(),
    )

    visible_cards = recording_db.list_location_options(session_id=SESSION_ID)
    assert [card.card_state for card in visible_cards] == ["ready", "ready", "ready"]
    assert "Nowhere" in candidates.rejected_names_per_call[1]


def test_place_in_a_borough_is_accepted_when_near_the_city() -> None:
    """A place whose city name differs from the plan's city is kept when it is nearby."""
    recording_db = CitySearchDb()
    candidates = ScriptedCandidates(
        batches=[[_candidate("Wynwood"), _candidate("South Pointe"), _candidate("Vizcaya")]]
    )
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, BoroughPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service._fill_city_slots(plan=_city_plan(), session=_session())

    ready_names = [
        card.location_option_name
        for card in recording_db.list_location_options(session_id=SESSION_ID)
        if card.card_state == "ready"
    ]
    assert ready_names == ["Wynwood", "South Pointe", "Vizcaya"]


class PhotoCachePlaces:
    """Stand-in for `PlaceResolutionService` that holds photo results by landmark id."""

    def __init__(self, *, cached: dict[str, str | None] | None = None) -> None:
        """Start with the photo results the test already stored.

        Args:
            cached: Landmark id to stored URL. A None URL is a stored miss.
        """
        self.cached = dict(cached or {})

    def get_poi_photo(self, *, poi_id: str) -> CachedPlacePhoto | None:
        """Return the stored result, or None when the landmark was never looked up.

        Args:
            poi_id: The `caches.poi` id.
        """
        if poi_id not in self.cached:
            return None
        return CachedPlacePhoto(photo_url=self.cached[poi_id])

    def set_poi_photo(self, *, poi_id: str, photo_url: str | None) -> None:
        """Store the result for this landmark.

        Args:
            poi_id: The `caches.poi` id.
            photo_url: The thumbnail URL, or None for a miss.
        """
        self.cached[poi_id] = photo_url


class CountingPhotos:
    """Stand-in for `LocationPhotoLookupService` that counts lookups."""

    def __init__(self, *, photo_url: str | None, error: Exception | None = None) -> None:
        """Set the answer, or the error to raise.

        Args:
            photo_url: What every lookup returns.
            error: Raised by every lookup when set.
        """
        self.photo_url = photo_url
        self.error = error
        self.lookup_count = 0

    def photo_for_place(self, *, latitude: float, longitude: float, place_name: str) -> str | None:
        """Count the call and return the answer.

        Args:
            latitude: Unused.
            longitude: Unused.
            place_name: Unused.
        """
        del latitude, longitude, place_name
        self.lookup_count += 1
        if self.error is not None:
            raise self.error
        return self.photo_url


def _photo_location_service(
    *, places: PhotoCachePlaces, photos: CountingPhotos
) -> PlanLocationService:
    """Build a location service that only needs the photo collaborators."""
    return PlanLocationService(
        db_service=cast(Any, object()),
        location_candidate_service=cast(Any, object()),
        place_resolution_service=cast(Any, places),
        location_photo_lookup_service=cast(Any, photos),
    )


def _cache_poi_photo(*, location_service: PlanLocationService, poi_id: str) -> None:
    """Call `_cache_poi_photo` for the Vizcaya place with fixed coordinates."""
    location_service._cache_poi_photo(
        poi_id=poi_id, latitude=25.78, longitude=-80.18, place_name="Vizcaya"
    )


def test_photo_lookup_result_is_stored_on_the_landmark() -> None:
    """A cache miss calls Commons once and stores the URL for the next search."""
    places = PhotoCachePlaces()
    photos = CountingPhotos(photo_url="https://example.test/a.jpg")
    location_service = _photo_location_service(places=places, photos=photos)

    _cache_poi_photo(location_service=location_service, poi_id="poi-1")
    _cache_poi_photo(location_service=location_service, poi_id="poi-1")

    assert places.cached == {"poi-1": "https://example.test/a.jpg"}
    assert photos.lookup_count == 1


def test_stored_photo_miss_skips_the_lookup() -> None:
    """A stored miss is kept without asking Commons again."""
    places = PhotoCachePlaces(cached={"poi-1": None})
    photos = CountingPhotos(photo_url="https://example.test/a.jpg")
    location_service = _photo_location_service(places=places, photos=photos)

    _cache_poi_photo(location_service=location_service, poi_id="poi-1")

    assert places.cached == {"poi-1": None}
    assert photos.lookup_count == 0


def test_found_nothing_is_stored_as_a_miss() -> None:
    """A lookup with no photo is stored, so the next search does not repeat it."""
    places = PhotoCachePlaces()
    photos = CountingPhotos(photo_url=None)
    location_service = _photo_location_service(places=places, photos=photos)

    _cache_poi_photo(location_service=location_service, poi_id="poi-1")

    assert places.cached == {"poi-1": None}


def test_failed_lookup_is_not_stored() -> None:
    """A Commons error is not raised and leaves the cache empty so the next search retries."""
    places = PhotoCachePlaces()
    photos = CountingPhotos(photo_url=None, error=RuntimeError("commons down"))
    location_service = _photo_location_service(places=places, photos=photos)

    _cache_poi_photo(location_service=location_service, poi_id="poi-1")

    assert places.cached == {}


def test_city_card_points_at_its_own_place_and_shows_that_place_photo() -> None:
    """A city plan's card stores the `caches.poi` row its name resolved to.

    The plan names no landmark, so the schedule's `poi_id` is None. The card
    must still point at its own place, because the approved location is
    built from it, and the card's photo is the one stored on that place's row.
    """
    recording_db = CitySearchDb()
    candidates = ScriptedCandidates(batches=[[_candidate("Perez Art Museum")]])
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AcceptingPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(
            Any, CountingPhotos(photo_url="https://example.test/perez.jpg")
        ),
    )

    location_service._fill_city_slots(plan=_city_plan(), session=_session())

    ready_cards = [
        card
        for card in recording_db.list_location_options(session_id=SESSION_ID)
        if card.card_state == "ready"
    ]
    first_card = ready_cards[0]
    assert first_card.poi_id == "poi-Perez Art Museum"
    assert first_card.scouted_for_poi_id is None
    assert first_card.location_option_name == "Perez Art Museum"
    assert first_card.photo_url == "https://example.test/perez.jpg"


class HeroPlaces(PhotoCachePlaces):
    """Stand-in for `PlaceResolutionService` that holds Miami, one landmark, and photo results."""

    def __init__(self, *, poi_photo_url: str | None = None) -> None:
        """Start with a Miami row and no stored photos.

        Args:
            poi_photo_url: The stored photo on the landmark row, or None.
        """
        super().__init__()
        self.city_photos: dict[str, str | None] = {}
        self.stored_city = _miami()
        self.stored_poi = CachedPoi(
            poi_id="poi-1",
            poi_name="Vizcaya",
            locality_id="city-1",
            latitude=25.74,
            longitude=-80.21,
            provider="nominatim",
            retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
            photo_url=poi_photo_url,
        )

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Return the Miami row.

        Args:
            locality_id: `city-1` finds the row.
        """
        if locality_id != self.stored_city.locality_id:
            return None
        return self.stored_city.model_copy(
            update={"photo_url": self.city_photos.get(locality_id)}
        )

    def get_poi(self, *, poi_id: str) -> CachedPoi | None:
        """Return the landmark row.

        Args:
            poi_id: `poi-1` finds the row.
        """
        return self.stored_poi if poi_id == self.stored_poi.poi_id else None

    def get_locality_photo(self, *, locality_id: str) -> CachedPlacePhoto | None:
        """Return the stored city result, or None when never looked up.

        Args:
            locality_id: The `caches.locality` id.
        """
        if locality_id not in self.city_photos:
            return None
        return CachedPlacePhoto(photo_url=self.city_photos[locality_id])

    def set_locality_photo(self, *, locality_id: str, photo_url: str | None) -> None:
        """Store the result for this city.

        Args:
            locality_id: The `caches.locality` id.
            photo_url: The thumbnail URL, or None for a miss.
        """
        self.city_photos[locality_id] = photo_url


class CityPhotos(CountingPhotos):
    """Counts city lookups as well as place lookups."""

    def __init__(self, *, photo_url: str | None, error: Exception | None = None) -> None:
        """Set the answer for both kinds of lookup.

        Args:
            photo_url: What every lookup returns.
            error: Raised by every lookup when set.
        """
        super().__init__(photo_url=photo_url, error=error)
        self.city_lookup_count = 0

    def photo_for_city(self, *, latitude: float, longitude: float, city_name: str) -> str | None:
        """Count the call and return the answer.

        Args:
            latitude: Unused.
            longitude: Unused.
            city_name: Unused.
        """
        del latitude, longitude, city_name
        self.city_lookup_count += 1
        if self.error is not None:
            raise self.error
        return self.photo_url


def _hero_location_service(
    *, places: HeroPlaces, photos: CityPhotos, db: Any = None
) -> PlanLocationService:
    """Build a location service for the hero photo methods."""
    return PlanLocationService(
        db_service=cast(Any, db or CitySearchDb()),
        location_candidate_service=cast(Any, object()),
        place_resolution_service=cast(Any, places),
        location_photo_lookup_service=cast(Any, photos),
    )


def test_cache_hero_photos_stores_the_city_photo_once() -> None:
    """The city photo is looked up on the first confirm and reused after that."""
    places = HeroPlaces()
    photos = CityPhotos(photo_url="https://example.test/miami.jpg")
    location_service = _hero_location_service(places=places, photos=photos)

    location_service.cache_hero_photos(plan=_city_plan())
    location_service.cache_hero_photos(plan=_city_plan())

    assert places.city_photos == {"city-1": "https://example.test/miami.jpg"}
    assert photos.city_lookup_count == 1
    assert photos.lookup_count == 0


def test_cache_hero_photos_stores_a_city_with_no_photo_as_a_miss() -> None:
    """A city with no photo is stored as a miss so the next confirm does not repeat the lookup."""
    places = HeroPlaces()
    photos = CityPhotos(photo_url=None)
    location_service = _hero_location_service(places=places, photos=photos)

    location_service.cache_hero_photos(plan=_city_plan())
    location_service.cache_hero_photos(plan=_city_plan())

    assert places.city_photos == {"city-1": None}
    assert photos.city_lookup_count == 1


def test_cache_hero_photos_survives_a_failed_city_lookup() -> None:
    """A Commons error is not raised and nothing is stored, so the next call retries."""
    places = HeroPlaces()
    photos = CityPhotos(photo_url=None, error=RuntimeError("commons down"))
    location_service = _hero_location_service(places=places, photos=photos)

    location_service.cache_hero_photos(plan=_city_plan())

    assert places.city_photos == {}


def test_cache_hero_photos_also_stores_the_landmark_photo() -> None:
    """A landmark plan stores the landmark's photo too, so the toggle works at once."""
    places = HeroPlaces()
    photos = CityPhotos(photo_url="https://example.test/photo.jpg")
    location_service = _hero_location_service(places=places, photos=photos)
    landmark_plan = _city_plan().model_copy(update={"poi_id": "poi-1"})

    location_service.cache_hero_photos(plan=landmark_plan)

    assert places.cached == {"poi-1": "https://example.test/photo.jpg"}
    assert photos.lookup_count == 1


def test_a_ready_card_of_the_session_is_open_for_approval() -> None:
    """A ready, current card of the session passes the check and is not changed by it.

    The check only reads: `planner.approve_location_option` makes the change.
    """
    ready_card = _ready_card(location_option_id="card-1", position=1, name="Vizcaya")
    db = CitySearchDb(stored_cards=[ready_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    location_service.require_card_open_for_approval(
        plan=_city_plan(),
        session_id=SESSION_ID,
        location_option_id="card-1",
    )

    assert ready_card.selection_status == "pending"


def test_a_card_scouted_for_an_earlier_city_cannot_be_approved() -> None:
    """A card found for a city the plan no longer has is outdated, not a choice.

    The plan moved to Paris. The New York card still sits in the session, dimmed,
    and approving it would pair a Paris shoot with a New York place.
    """
    new_york_card = _ready_card(location_option_id="card-1", position=1, name="High Line")
    new_york_card.scouted_for_locality_id = "city-new-york"
    db = CitySearchDb(stored_cards=[new_york_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    with pytest.raises(LocationOptionRejected):
        location_service.require_card_open_for_approval(
            plan=_city_plan(),
            session_id=SESSION_ID,
            location_option_id="card-1",
        )

    assert new_york_card.selection_status == "pending"


def test_a_card_of_another_session_cannot_be_approved_from_this_session() -> None:
    """Each session acts only on its own set of cards."""
    other_session_card = _ready_card(
        location_option_id="card-1",
        position=1,
        name="Vizcaya",
        session_id=OTHER_SESSION_ID,
    )
    db = CitySearchDb(stored_cards=[other_session_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    with pytest.raises(LocationOptionRejected):
        location_service.require_card_open_for_approval(
            plan=_city_plan(),
            session_id=SESSION_ID,
            location_option_id="card-1",
        )


def test_a_session_cannot_approve_a_second_card() -> None:
    """Once a card is approved in a session, that session's other cards are finished."""
    approved_card = _ready_card(location_option_id="card-1", position=1, name="Vizcaya")
    approved_card.selection_status = "approved"
    other_card = _ready_card(location_option_id="card-2", position=2, name="Bayside")
    db = CitySearchDb(stored_cards=[approved_card, other_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    with pytest.raises(LocationOptionRejected):
        location_service.require_card_open_for_approval(
            plan=_city_plan(),
            session_id=SESSION_ID,
            location_option_id="card-2",
        )

    assert other_card.selection_status == "pending"


def test_another_session_can_still_approve_after_one_session_approved() -> None:
    """Whoever approves last wins: a second session's card is still open."""
    first_session_card = _ready_card(location_option_id="card-1", position=1, name="Vizcaya")
    first_session_card.selection_status = "approved"
    second_session_card = _ready_card(
        location_option_id="card-2",
        position=1,
        name="Bayside",
        session_id=OTHER_SESSION_ID,
    )
    db = CitySearchDb(stored_cards=[first_session_card, second_session_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    location_service.require_card_open_for_approval(
        plan=_city_plan(),
        session_id=OTHER_SESSION_ID,
        location_option_id="card-2",
    )


def test_a_new_session_never_offers_a_place_another_session_showed_or_rejected() -> None:
    """Every session of the plan shares one list of places already shown or rejected.

    One session showed Bayside and the user rejected South Pointe in another. A
    new session's first search is told to avoid both, and cards of a different
    city are not held against it.
    """
    rejected_elsewhere = _ready_card(
        location_option_id="card-1",
        position=1,
        name="South Pointe",
        session_id=OTHER_SESSION_ID,
    )
    rejected_elsewhere.selection_status = "rejected"
    shown_elsewhere = _ready_card(
        location_option_id="card-2",
        position=2,
        name="Bayside",
        session_id=OTHER_SESSION_ID,
    )
    paris_card = _ready_card(
        location_option_id="card-3",
        position=3,
        name="Louvre",
        session_id=OTHER_SESSION_ID,
    )
    paris_card.scouted_for_locality_id = "city-paris"
    recording_db = CitySearchDb(stored_cards=[rejected_elsewhere, shown_elsewhere, paris_card])
    candidates = ScriptedCandidates(
        batches=[[_candidate("Perez Art Museum"), _candidate("Vizcaya"), _candidate("Wynwood")]]
    )
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, AcceptingPlaces(stored_pois=recording_db.stored_pois)),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service._fill_city_slots(plan=_city_plan(), session=_session())

    assert set(candidates.rejected_names_per_call[0]) == {"South Pointe", "Bayside"}


def test_list_location_cards_marks_cards_of_an_earlier_city_outdated() -> None:
    """The screen dims a card whose city or landmark the plan no longer has."""
    current_card = _ready_card(location_option_id="card-1", position=1, name="Vizcaya")
    old_card = _ready_card(location_option_id="card-2", position=2, name="High Line")
    old_card.scouted_for_locality_id = "city-new-york"
    db = CitySearchDb(stored_cards=[current_card, old_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )

    cards = location_service.list_location_cards(plan=_city_plan(), session_id=SESSION_ID)

    assert [card.is_outdated for card in cards] == [False, True]


class BoroughFilingPlaces(AcceptingPlaces):
    """Stand-in that files each suggested name in the borough the test gives it.

    Pier 1 and Domino Park are in Brooklyn, the High Line is in Manhattan, and
    "Unfiled Spot" has no borough at all, as some geocoder answers do.
    """

    BOROUGH_BY_PLACE_NAME: dict[str, str | None] = {
        "Pier 1": "Brooklyn",
        "Domino Park": "Brooklyn",
        "Washington Street": "Brooklyn",
        "High Line": "Manhattan",
        "Unfiled Spot": None,
    }

    def __init__(self, *, stored_pois: dict[str, CachedPoi]) -> None:
        """Share the place rows and start with no recorded borough lookups.

        Args:
            stored_pois: The fake database's place rows, keyed by `poi_id`.
        """
        super().__init__(stored_pois=stored_pois)
        self.requested_sublocalities: list[str | None] = []

    def resolve(
        self,
        *,
        place_name: str,
        sublocality: str | None,
        locality: str,
    ) -> ResolvedPlace:
        """Store the place with its borough on the `caches.poi` row and return it.

        Args:
            place_name: The suggested name.
            sublocality: The plan's borough, recorded so the test can check
                it reached the lookup.
            locality: Unused.

        Returns:
            The resolved place, filed in its borough.
        """
        self.requested_sublocalities.append(sublocality)
        resolved_place = super().resolve(
            place_name=place_name,
            sublocality=sublocality,
            locality=locality,
        )
        place_borough = self.BOROUGH_BY_PLACE_NAME[place_name]
        stored_poi = self.stored_pois[resolved_place.poi_id or ""]
        self.stored_pois[stored_poi.poi_id] = stored_poi.model_copy(
            update={"sublocality": place_borough}
        )
        return resolved_place.model_copy(update={"sublocality": place_borough})


def _brooklyn_plan() -> Plan:
    """Return a city plan in New York whose schedule names the borough Brooklyn."""
    plan = _city_plan()
    plan.shoot_schedule = ShootSchedule(
        subject="architecture",
        time_of_day="sunset",
        sublocality="Brooklyn",
        locality="New York",
    )
    return plan


def test_a_place_outside_the_named_borough_is_refused() -> None:
    """A Brooklyn plan keeps only places the geocoder files in Brooklyn.

    The High Line is in Manhattan, well inside the 60 km city radius, and is
    still refused. A place filed in no borough is refused too, because
    nothing says it is in Brooklyn. The kept cards record Brooklyn as the
    borough they were scouted for, and show the place's own borough.
    """
    recording_db = CitySearchDb()
    places = BoroughFilingPlaces(stored_pois=recording_db.stored_pois)
    candidates = ScriptedCandidates(
        batches=[
            [_candidate("High Line"), _candidate("Pier 1"), _candidate("Unfiled Spot")],
            [_candidate("Domino Park"), _candidate("Washington Street")],
        ]
    )
    location_service = PlanLocationService(
        db_service=cast(Any, recording_db),
        location_candidate_service=cast(Any, candidates),
        place_resolution_service=cast(Any, places),
        location_photo_lookup_service=cast(Any, SilentPhotos()),
    )

    location_service._fill_city_slots(plan=_brooklyn_plan(), session=_session())

    ready_cards = [
        card
        for card in recording_db.list_location_options(session_id=SESSION_ID)
        if card.card_state == "ready"
    ]
    assert [card.location_option_name for card in ready_cards] == [
        "Pier 1",
        "Domino Park",
        "Washington Street",
    ]
    assert {card.scouted_for_sublocality for card in ready_cards} == {"Brooklyn"}
    assert {card.sublocality for card in ready_cards} == {"Brooklyn"}
    assert set(places.requested_sublocalities) == {"Brooklyn"}
    assert "High Line" in candidates.rejected_names_per_call[1]


def test_list_location_cards_marks_cards_of_an_earlier_borough_outdated() -> None:
    """A card found in Brooklyn is outdated once the schedule says Queens.

    The city is New York in both, so comparing only the city would keep the
    Brooklyn card usable. A borough written in other letters is the same
    borough.
    """
    brooklyn_card = _ready_card(location_option_id="card-1", position=1, name="Pier 1")
    brooklyn_card.scouted_for_sublocality = "Brooklyn"
    lowercase_brooklyn_card = _ready_card(
        location_option_id="card-2", position=2, name="Domino Park"
    )
    lowercase_brooklyn_card.scouted_for_sublocality = "brooklyn"
    db = CitySearchDb(stored_cards=[brooklyn_card, lowercase_brooklyn_card])
    location_service = _hero_location_service(
        places=HeroPlaces(), photos=CityPhotos(photo_url=None), db=db
    )
    queens_plan = _brooklyn_plan()
    queens_plan.shoot_schedule = ShootSchedule(
        subject="architecture", sublocality="Queens", locality="New York"
    )

    cards_for_brooklyn = location_service.list_location_cards(
        plan=_brooklyn_plan(), session_id=SESSION_ID
    )
    cards_for_queens = location_service.list_location_cards(
        plan=queens_plan, session_id=SESSION_ID
    )

    assert [card.is_outdated for card in cards_for_brooklyn] == [False, False]
    assert [card.is_outdated for card in cards_for_queens] == [True, True]
