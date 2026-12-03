"""Checks `ShootScheduleService.apply_schedule_change`, the merge a schedule change goes through.

The first-schedule collection and the plan session's `propose_schedule_change`
tool both merge the fields Claude states onto the stored schedule, look the place
up, resolve the day, and work out the clock times of a window that follows the
sun. These tests call the method directly with the place fake from
`plan_service_support`, so they open no network and no database.
"""

from datetime import date, time
from typing import cast

from backend.agent.agent_service import AgentService
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.shoot_schedule_service import (
    AppliedScheduleChange,
    ShootScheduleService,
    _submit_shoot_schedule_tool_result_text,
)
from backend.schemas.models import (
    AddressSuggestion,
    CachedLocality,
    PlaceAddress,
    RelativeDay,
    ShootSchedule,
    SunWindow,
)
from backend.user.agent_archetype_service import AgentArchetypeService
from tests.unit.agent_archetype_service_fake import FakeAgentArchetypeService
from tests.unit.plan_service_support import (
    FIXED_NOW,
    RESOLVED_TOMORROW,
    RecordingPlaceResolution,
)


def _service_with(*, place_resolution: RecordingPlaceResolution) -> ShootScheduleService:
    """Build a schedule service that never calls Claude and resolves places with the fake."""
    return ShootScheduleService(
        agent_service=cast(AgentService, object()),
        place_resolution_service=cast(PlaceResolutionService, place_resolution),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
        clock=lambda: FIXED_NOW,
    )


def _stored_lisbon_schedule() -> ShootSchedule:
    """Return a complete schedule for a landmark in Lisbon, as the plan stores it."""
    return ShootSchedule(
        subject="architecture",
        place_name="Belém Tower",
        locality="Lisbon",
        administrative_area_level_1="Lisbon",
        country="Portugal",
        shoot_date=RESOLVED_TOMORROW,
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )


def _stored_dumbo_schedule() -> ShootSchedule:
    """Return a complete schedule for a landmark in DUMBO, Brooklyn, as the plan stores it."""
    return ShootSchedule(
        subject="architecture",
        place_name="Washington Street",
        neighborhood="DUMBO",
        sublocality="Brooklyn",
        locality="New York",
        administrative_area_level_1="New York",
        country="United States",
        shoot_date=RESOLVED_TOMORROW,
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )


def test_a_change_keeps_every_field_it_does_not_state() -> None:
    """A null field on the change leaves the stored value, so only the time moves."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(
            window_start_local=time(hour=17), window_end_local=time(hour=19)
        ),
    )

    assert applied_change.shoot_schedule.window_start_local == time(hour=17)
    assert applied_change.shoot_schedule.window_end_local == time(hour=19)
    assert applied_change.shoot_schedule.place_name == "Belém Tower"
    assert applied_change.locality_id == "city-1"
    assert applied_change.poi_id == "poi-1"
    assert applied_change.missing_schedule_groups == []
    assert place_resolution.calls == []


def test_a_named_day_becomes_a_date_in_the_stored_citys_timezone() -> None:
    """A relative day is resolved with the clock, so the stored schedule has a calendar date."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(relative_day=RelativeDay(offset_days=2)),
    )

    assert applied_change.shoot_schedule.relative_day is None
    assert applied_change.shoot_schedule.shoot_date is not None
    assert applied_change.shoot_schedule.shoot_date > RESOLVED_TOMORROW


def test_a_different_city_drops_the_old_citys_landmark_state_and_country() -> None:
    """The place lookup for Porto must not also search for Belém Tower."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(locality="Porto"),
    )

    assert place_resolution.calls == [("Porto", None)]
    assert applied_change.shoot_schedule.place_name is None
    assert applied_change.poi_id is None


def test_the_same_city_in_other_letters_keeps_the_landmark() -> None:
    """Restating the city is not a move, so the landmark and region stay."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(locality="LISBON"),
    )

    assert place_resolution.calls == [("LISBON", "Belém Tower")]
    assert applied_change.shoot_schedule.place_name == "Belém Tower"


def test_a_landmark_the_change_states_is_kept_with_the_new_city() -> None:
    """A change that names both a city and a landmark gets both looked up together."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(locality="Paris", place_name="Eiffel Tower"),
    )

    assert place_resolution.calls == [("Paris", "Eiffel Tower")]


def test_a_place_that_is_not_found_is_reported_and_the_ids_are_empty() -> None:
    """The caller refuses a proposal when the named place cannot be resolved."""
    service = _service_with(
        place_resolution=RecordingPlaceResolution(unresolved_cities={"Atlantis"})
    )

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(locality="Atlantis"),
    )

    assert applied_change.named_place_was_not_found is True
    assert applied_change.locality_id is None
    assert "place" in applied_change.missing_schedule_groups


def test_a_different_city_drops_the_old_borough_and_neighborhood() -> None:
    """Moving from DUMBO, Brooklyn to Miami does not keep Brooklyn on the Miami plan."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_dumbo_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(locality="Miami"),
    )

    assert place_resolution.calls == [("Miami", None)]
    assert applied_change.shoot_schedule.sublocality is None
    assert applied_change.shoot_schedule.neighborhood is None
    assert applied_change.shoot_schedule.place_name is None


def test_a_different_borough_keeps_the_city_and_drops_the_landmark() -> None:
    """Moving from Brooklyn to Queens stays in New York and drops the DUMBO landmark.

    The landmark and the neighborhood were inside Brooklyn, so looking them up
    in Queens would fail. The city is still right, so it stays.
    """
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_dumbo_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(sublocality="Queens"),
    )

    assert place_resolution.calls == [("New York", None)]
    assert applied_change.shoot_schedule.sublocality == "Queens"
    assert applied_change.shoot_schedule.neighborhood is None
    assert applied_change.shoot_schedule.place_name is None
    assert applied_change.shoot_schedule.locality == "New York"


def test_a_borough_alone_counts_as_a_named_place() -> None:
    """A message that only says "Brooklyn" is looked up, and the borough stays on the schedule.

    The fake resolves to a cached city with no borough, as a cached locality
    row would, so the schedule keeps the borough the user named.
    """
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=None,
        stored_locality_id=None,
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(sublocality="Brooklyn"),
    )

    assert place_resolution.calls == [(None, None)]
    assert applied_change.locality_id == "city-1"
    assert applied_change.shoot_schedule.sublocality == "Brooklyn"
    assert applied_change.named_place_was_not_found is False


def test_removing_the_landmark_keeps_the_city_and_drops_the_landmarks_area() -> None:
    """A change with `removes_place_name` and no area keeps the stored city and drops the landmark.

    A null `place_name` alone would keep the landmark, so the plan could never
    be scouted again in the same city. The landmark's neighborhood and borough
    go with it, so a search is not narrowed to the area around the landmark the
    user moved away from. No lookup runs, because the city is already stored.
    """
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_dumbo_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(),
        removes_place_name=True,
    )

    assert place_resolution.calls == []
    assert applied_change.poi_id is None
    assert applied_change.locality_id == "city-1"
    assert applied_change.shoot_schedule.place_name is None
    assert applied_change.shoot_schedule.neighborhood is None
    assert applied_change.shoot_schedule.sublocality is None
    assert applied_change.shoot_schedule.locality == "New York"
    assert applied_change.missing_schedule_groups == []


def test_removing_the_landmark_keeps_a_neighborhood_the_change_states() -> None:
    """Asking for somewhere else in DUMBO drops the landmark and keeps the neighborhood the user named."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_dumbo_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(neighborhood="DUMBO"),
        removes_place_name=True,
    )

    assert place_resolution.calls == [("New York", None)]
    assert applied_change.poi_id is None
    assert applied_change.shoot_schedule.place_name is None
    assert applied_change.shoot_schedule.neighborhood == "DUMBO"


def test_a_picked_address_replaces_the_stored_landmark_and_its_area() -> None:
    """An address with no neighborhood does not inherit the neighborhood of the place it replaces.

    The merge keeps a stored value wherever the change is null. The picked
    address is in the same city and has no neighborhood or borough, so without
    the drop the new schedule would still say DUMBO, Brooklyn.
    """
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_dumbo_schedule(),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(
            place_name="Grand Central Terminal", locality="New York"
        ),
        picked_address=AddressSuggestion(
            place_name="Grand Central Terminal",
            formatted_address="89 East 42nd Street, New York, New York 10017, United States",
            latitude=40.7527,
            longitude=-73.9772,
            provider_place_id="W1",
            address=PlaceAddress(
                locality="New York",
                administrative_area_level_1="New York",
                country="United States",
                country_code="US",
            ),
        ),
    )

    assert applied_change.shoot_schedule.place_name == "Grand Central Terminal"
    assert applied_change.shoot_schedule.neighborhood is None
    assert applied_change.shoot_schedule.sublocality is None
    assert applied_change.shoot_schedule.locality == "New York"


def test_removing_a_landmark_on_a_plan_without_one_changes_no_area() -> None:
    """A city plan has no landmark to drop, so its borough stays."""
    place_resolution = RecordingPlaceResolution()
    service = _service_with(place_resolution=place_resolution)
    brooklyn_schedule = _stored_dumbo_schedule().model_copy(
        update={"place_name": None, "neighborhood": None}
    )

    applied_change = service.apply_schedule_change(
        stored_schedule=brooklyn_schedule,
        stored_locality_id="city-1",
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(subject="skyline"),
        removes_place_name=True,
    )

    assert applied_change.shoot_schedule.sublocality == "Brooklyn"
    assert applied_change.shoot_schedule.subject == "skyline"


GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE = SunWindow(
    sun_event="evening_golden_hour",
    start_offset_minutes=-30,
    end_offset_minutes=30,
    end_offset_from="event_end",
)


def test_a_sun_window_before_the_day_is_known_leaves_only_the_day_missing() -> None:
    """"Lisbon, 30 min before evening golden hour, end 30 min after" does not ask for clock times.

    This is the first message of a plan: the day is not known yet, so the
    golden hour has no time, but the user already said when to shoot.
    """
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=None,
        stored_locality_id=None,
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(
            subject="architecture",
            locality="Lisbon",
            time_of_day="golden_hour",
            sun_window=GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE,
        ),
    )

    assert applied_change.missing_schedule_groups == ["day"]
    assert applied_change.shoot_schedule.window_start_local is None
    assert applied_change.shoot_schedule.sun_window == GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE


def test_naming_the_day_later_works_out_the_clock_times_from_the_sun() -> None:
    """The reply "tomorrow" turns the stored sun window into 18:03 to 19:55 in Lisbon."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=ShootSchedule(
            subject="architecture",
            locality="Lisbon",
            sun_window=GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE,
        ),
        stored_locality_id="city-1",
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(relative_day=RelativeDay(offset_days=1)),
    )

    assert applied_change.missing_schedule_groups == []
    assert applied_change.shoot_schedule.shoot_date == RESOLVED_TOMORROW
    assert applied_change.shoot_schedule.window_start_local == time(hour=18, minute=3)
    assert applied_change.shoot_schedule.window_end_local == time(hour=19, minute=55)


def test_a_new_day_moves_a_window_that_follows_the_sun() -> None:
    """Golden hour is earlier in December, so the stored October clock times are replaced."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule().model_copy(
            update={
                "window_start_local": time(hour=18, minute=3),
                "window_end_local": time(hour=19, minute=55),
                "sun_window": GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE,
            }
        ),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(shoot_date=date(year=2026, month=12, day=21)),
    )

    assert applied_change.shoot_schedule.window_start_local == time(hour=16, minute=7)
    assert applied_change.shoot_schedule.window_end_local == time(hour=18, minute=7)


def test_a_clock_time_replaces_a_window_that_follows_the_sun() -> None:
    """"Make it 5 to 7 pm" means fixed clock times, so the sun window is removed."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule().model_copy(
            update={"sun_window": GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE}
        ),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(
            window_start_local=time(hour=17), window_end_local=time(hour=19)
        ),
    )

    assert applied_change.shoot_schedule.sun_window is None
    assert applied_change.shoot_schedule.window_start_local == time(hour=17)
    assert applied_change.shoot_schedule.window_end_local == time(hour=19)


GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY = SunWindow(
    sun_event="golden_hour",
    start_offset_minutes=-30,
    end_offset_minutes=120,
    end_offset_from="shoot_start",
)


def test_golden_hour_with_no_morning_or_evening_leaves_only_the_time_missing() -> None:
    """"Lisbon tomorrow, 30 min before golden hour, for 2 hours" asks only morning or evening."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=None,
        stored_locality_id=None,
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(
            subject="architecture",
            locality="Lisbon",
            relative_day=RelativeDay(offset_days=1),
            sun_window=GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY,
        ),
    )

    assert applied_change.missing_schedule_groups == ["time"]
    assert applied_change.shoot_schedule.window_start_local is None
    assert (
        applied_change.shoot_schedule.sun_window
        == GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY
    )


def test_answering_evening_completes_the_window_and_works_out_the_clock_times() -> None:
    """The reply "evening" sends the whole window again with the specific event, giving 18:03 to 20:03."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=ShootSchedule(
            subject="architecture",
            locality="Lisbon",
            relative_day=RelativeDay(offset_days=1),
            sun_window=GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY,
        ),
        stored_locality_id="city-1",
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(
            sun_window=SunWindow(
                sun_event="evening_golden_hour",
                start_offset_minutes=-30,
                end_offset_minutes=120,
                end_offset_from="shoot_start",
            )
        ),
    )

    assert applied_change.missing_schedule_groups == []
    assert applied_change.shoot_schedule.window_start_local == time(hour=18, minute=3)
    assert applied_change.shoot_schedule.window_end_local == time(hour=20, minute=3)


def test_golden_hour_with_no_morning_or_evening_replaces_stored_clock_times() -> None:
    """A plan at 16:00 to 18:00 that is changed to "golden hour" no longer keeps 16:00 to 18:00."""
    service = _service_with(place_resolution=RecordingPlaceResolution())

    applied_change = service.apply_schedule_change(
        stored_schedule=_stored_lisbon_schedule().model_copy(
            update={
                "window_start_local": time(hour=16),
                "window_end_local": time(hour=18),
            }
        ),
        stored_locality_id="city-1",
        stored_poi_id="poi-1",
        extracted_schedule=ShootSchedule(
            sun_window=GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY
        ),
    )

    assert applied_change.missing_schedule_groups == ["time"]
    assert applied_change.shoot_schedule.window_start_local is None
    assert applied_change.shoot_schedule.window_end_local is None


def _apply_a_reply_that_leaves_the_time_to_the_assistant(
    *, stored_schedule: ShootSchedule, person_left_time_to_assistant: bool = True
) -> AppliedScheduleChange:
    """Apply "you pick the time" to a stored Lisbon schedule that names the day and the subject."""
    service = _service_with(place_resolution=RecordingPlaceResolution())
    return service.apply_schedule_change(
        stored_schedule=stored_schedule,
        stored_locality_id="city-1",
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(),
        person_left_time_to_assistant=person_left_time_to_assistant,
    )


def _lisbon_schedule_without_a_time() -> ShootSchedule:
    """Return a Lisbon schedule that has a subject and a day and no time at all."""
    return ShootSchedule(
        subject="family portraits",
        locality="Lisbon",
        shoot_date=RESOLVED_TOMORROW,
    )


def test_a_person_who_leaves_the_time_to_the_assistant_gets_the_evening_golden_hour() -> None:
    """"You pick" ends the time question with 30 minutes either side of the evening golden hour."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_lisbon_schedule_without_a_time()
    )

    assert applied_change.chose_default_window is True
    assert applied_change.shoot_schedule.sun_window == GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE
    assert applied_change.shoot_schedule.window_start_local == time(hour=18, minute=3)
    assert applied_change.shoot_schedule.window_end_local == time(hour=19, minute=55)
    assert applied_change.missing_schedule_groups == []


def test_the_time_stays_missing_when_the_person_did_not_leave_it_to_the_assistant() -> None:
    """Without the flag the schedule still lacks a time, so the person is asked."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_lisbon_schedule_without_a_time(),
        person_left_time_to_assistant=False,
    )

    assert applied_change.chose_default_window is False
    assert applied_change.shoot_schedule.sun_window is None
    assert applied_change.missing_schedule_groups == ["time"]


def test_a_person_who_said_morning_and_left_the_rest_to_the_assistant_gets_the_morning_light() -> None:
    """The recorded "morning" decides which golden hour is chosen."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_lisbon_schedule_without_a_time().model_copy(
            update={"time_of_day": "morning"}
        )
    )

    assert applied_change.chose_default_window is True
    assert applied_change.shoot_schedule.sun_window is not None
    assert applied_change.shoot_schedule.sun_window.sun_event == "morning_golden_hour"


def test_a_golden_hour_with_no_part_of_the_day_keeps_its_offsets_and_gets_the_evening() -> None:
    """"Golden hour for two hours, you pick morning or evening" keeps the two hours."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_lisbon_schedule_without_a_time().model_copy(
            update={"sun_window": GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY}
        )
    )

    assert applied_change.chose_default_window is True
    assert applied_change.shoot_schedule.sun_window == (
        GOLDEN_HOUR_FOR_TWO_HOURS_WITH_NO_PART_OF_THE_DAY.model_copy(
            update={"sun_event": "evening_golden_hour"}
        )
    )


def test_a_start_time_the_person_gave_is_not_replaced_by_the_chosen_window() -> None:
    """"Start at 4, you pick the end" keeps the 4 o'clock start and asks about the end."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_lisbon_schedule_without_a_time().model_copy(
            update={"window_start_local": time(hour=16)}
        )
    )

    assert applied_change.chose_default_window is False
    assert applied_change.shoot_schedule.window_start_local == time(hour=16)
    assert applied_change.shoot_schedule.sun_window is None
    assert applied_change.missing_schedule_groups == ["time"]


def test_a_known_time_is_not_replaced_when_the_person_also_says_you_pick() -> None:
    """A complete window stays as it is, and the person is not told a time was chosen."""
    applied_change = _apply_a_reply_that_leaves_the_time_to_the_assistant(
        stored_schedule=_stored_lisbon_schedule()
    )

    assert applied_change.chose_default_window is False
    assert applied_change.shoot_schedule.window_start_local == time(hour=16)
    assert applied_change.shoot_schedule.sun_window is None


class _SvalbardPlaceResolution(RecordingPlaceResolution):
    """A place fake whose cached city is Longyearbyen, where the sun does not set at midsummer."""

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Return Lisbon's row moved to Longyearbyen's coordinates and timezone."""
        lisbon_locality = super().get_locality(locality_id=locality_id)
        if lisbon_locality is None:
            return None
        return lisbon_locality.model_copy(
            update={
                "latitude": 78.22,
                "longitude": 15.65,
                "timezone_name": "Arctic/Longyearbyen",
            }
        )


def test_a_sun_event_that_does_not_happen_gives_the_assistant_the_reason() -> None:
    """Following the evening golden hour at midsummer on Svalbard drops the window and says why.

    The reason reaches the tool result, so the question can tell the person
    about the midnight sun and ask for clock times, instead of the model
    inventing a cause such as "no window is registered".
    """
    service = _service_with(place_resolution=_SvalbardPlaceResolution())
    stored_schedule = ShootSchedule(
        subject="landscape",
        locality="Longyearbyen",
        shoot_date=date(year=2027, month=6, day=21),
    )

    applied_change = service.apply_schedule_change(
        stored_schedule=stored_schedule,
        stored_locality_id="city-1",
        stored_poi_id=None,
        extracted_schedule=ShootSchedule(
            sun_window=SunWindow(
                sun_event="evening_golden_hour",
                start_offset_minutes=0,
                end_offset_minutes=0,
                end_offset_from="event_end",
            )
        ),
    )
    tool_result_text = _submit_shoot_schedule_tool_result_text(
        shoot_schedule=applied_change.shoot_schedule,
        missing_schedule_groups=applied_change.missing_schedule_groups,
        named_place_was_not_found=False,
        ambiguous_place_descriptions=[],
        sun_window_unavailable_reason=applied_change.sun_window_unavailable_reason,
    )

    assert applied_change.missing_schedule_groups == ["time"]
    assert applied_change.sun_window_unavailable_reason is not None
    assert "There is no evening golden hour on this date" in tool_result_text
    assert "ask for clock times instead" in tool_result_text
