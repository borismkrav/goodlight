"""Checks which `ShootSchedule` groups are still missing, and how a reply merges.

Location cards must not be built while subject, place, day, or time is
empty. A later reply fills a null field and replaces a field the user stated
again. A null on the new extraction leaves the stored value in place. These
rules are the `ShootSchedule` methods `missing_groups`, `merge`, and
`names_a_place`, so these tests build the model and call them.
"""

from datetime import date, time

from backend.schemas.models import RelativeDay, ShootSchedule, SunWindow


def test_missing_groups_skip_a_resolved_place_and_a_clock_window() -> None:
    """Subject is the only gap when the place is resolved and the day and window are set.

    Both clock fields fill the time group. `relative_day` fills the day
    group, so `shoot_date` can stay null.
    """
    shoot_schedule = ShootSchedule(
        locality="Lisbon",
        relative_day=RelativeDay(offset_days=1),
        window_start_local=time(hour=14),
        window_end_local=time(hour=17),
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=True)

    assert missing_schedule_groups == ["subject"]


def test_time_of_day_alone_leaves_the_time_group_missing() -> None:
    """A word such as "afternoon" does not give the hours of the shoot.

    Later steps need a start and an end, so the planner must ask for them.
    """
    shoot_schedule = ShootSchedule(
        subject="male portrait",
        locality="Paris",
        relative_day=RelativeDay(offset_days=1),
        time_of_day="afternoon",
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=True)

    assert missing_schedule_groups == ["time"]


def test_missing_groups_include_place_until_it_is_resolved() -> None:
    """A city string is not a resolved place.

    The geocoder has to return a city row before the place group is filled.
    A name alone can still match more than one city.
    """
    shoot_schedule = ShootSchedule(
        subject="architecture",
        locality="Lisbon",
        shoot_date=date(year=2026, month=10, day=5),
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=False)

    assert missing_schedule_groups == ["place"]


def test_clock_window_fills_the_time_group() -> None:
    """Both clock fields fill the time group.

    One clock field is not enough, because a window needs a start and an end.
    """
    shoot_schedule = ShootSchedule(
        subject="architecture",
        relative_day=RelativeDay(offset_days=0),
        window_start_local=time(hour=16),
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=True)

    assert missing_schedule_groups == ["time"]


def test_merge_fills_nulls_and_replaces_a_restated_value() -> None:
    """A new subject fills a null, and a new city replaces the stored city.

    A null `relative_day` on the reply leaves the stored day in place, so the
    user does not have to repeat a schedule detail they already gave.
    """
    stored = ShootSchedule(
        locality="Lisbon",
        relative_day=RelativeDay(offset_days=1),
        time_of_day="golden_hour",
    )
    extracted = ShootSchedule(subject="architecture", locality="Porto")

    merged = stored.merge(extracted=extracted)

    assert merged == ShootSchedule(
        subject="architecture",
        locality="Porto",
        relative_day=RelativeDay(offset_days=1),
        time_of_day="golden_hour",
    )


def test_merge_replaces_a_calendar_date_with_a_relative_day() -> None:
    """A later relative day replaces the stored calendar date.

    The two fields name one day. Leaving the old date in place would keep
    the day the user just corrected.
    """
    stored = ShootSchedule(shoot_date=date(year=2026, month=10, day=5))
    extracted = ShootSchedule(relative_day=RelativeDay(weekday="saturday", occurrence="this"))

    merged = stored.merge(extracted=extracted)

    assert merged.shoot_date is None
    assert merged.relative_day == RelativeDay(weekday="saturday", occurrence="this")


def test_names_a_place_needs_a_city_or_a_landmark() -> None:
    """A subject alone does not name a place, a city or a landmark does.

    The geocoder lookup runs only when this is true, so a reply such as
    "architecture" must not trigger it.
    """
    assert ShootSchedule(subject="architecture").names_a_place is False
    assert ShootSchedule(locality="Lisbon").names_a_place is True
    assert ShootSchedule(place_name="Belém Tower").names_a_place is True


def test_a_sun_window_that_names_its_event_fills_the_time_group() -> None:
    """"30 min before evening golden hour, for 2 hours" says when to shoot, so time is not asked."""
    shoot_schedule = ShootSchedule(
        subject="architecture",
        relative_day=RelativeDay(offset_days=0),
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=120,
            end_offset_from="shoot_start",
        ),
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=True)

    assert missing_schedule_groups == []


def test_a_sun_window_with_no_morning_or_evening_leaves_the_time_group_missing() -> None:
    """"30 min before golden hour, for 2 hours" has offsets but no part of the day, so time is asked."""
    shoot_schedule = ShootSchedule(
        subject="architecture",
        relative_day=RelativeDay(offset_days=0),
        sun_window=SunWindow(
            sun_event="golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=120,
            end_offset_from="shoot_start",
        ),
    )

    missing_schedule_groups = shoot_schedule.missing_groups(place_is_resolved=True)

    assert missing_schedule_groups == ["time"]


def test_a_new_sun_window_removes_the_stored_clock_times() -> None:
    """Stored 16:00 to 18:00 would hide that "golden hour" still needs morning or evening."""
    stored_schedule = ShootSchedule(
        subject="architecture",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )
    golden_hour_window = SunWindow(
        sun_event="golden_hour",
        start_offset_minutes=-30,
        end_offset_minutes=120,
        end_offset_from="shoot_start",
    )

    merged_schedule = stored_schedule.merge(
        extracted=ShootSchedule(sun_window=golden_hour_window)
    )

    assert merged_schedule.window_start_local is None
    assert merged_schedule.window_end_local is None
    assert merged_schedule.sun_window == golden_hour_window


MORNING_GOLDEN_HOUR_FINISHED_BY_A_CLOCK_TIME = SunWindow(
    sun_event="morning_golden_hour",
    start_offset_minutes=-30,
    end_offset_minutes=0,
    end_offset_from="clock_time",
)


def test_a_sun_window_ending_at_a_clock_time_fills_time_only_with_that_end() -> None:
    """"30 min before morning golden hour, finished by 9" is complete once 09:00 is stored."""
    schedule_without_end = ShootSchedule(
        subject="portraits",
        relative_day=RelativeDay(offset_days=0),
        sun_window=MORNING_GOLDEN_HOUR_FINISHED_BY_A_CLOCK_TIME,
    )
    schedule_with_end = schedule_without_end.model_copy(
        update={"window_end_local": time(hour=9)}
    )

    assert schedule_without_end.missing_groups(place_is_resolved=True) == ["time"]
    assert schedule_with_end.missing_groups(place_is_resolved=True) == []


def test_a_sun_window_ending_at_a_clock_time_keeps_the_end_sent_beside_it() -> None:
    """The merge clears the stored times for a new sun window, except the stated end."""
    stored_schedule = ShootSchedule(
        subject="portraits",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )

    merged_schedule = stored_schedule.merge(
        extracted=ShootSchedule(
            window_end_local=time(hour=9),
            sun_window=MORNING_GOLDEN_HOUR_FINISHED_BY_A_CLOCK_TIME,
        )
    )

    assert merged_schedule.window_start_local is None
    assert merged_schedule.window_end_local == time(hour=9)


def test_restating_only_the_end_keeps_a_sun_window_that_ends_at_a_clock_time() -> None:
    """"Finish by 10 instead" changes the end and leaves the start following the sun."""
    stored_schedule = ShootSchedule(
        subject="portraits",
        window_start_local=time(hour=6, minute=20),
        window_end_local=time(hour=9),
        sun_window=MORNING_GOLDEN_HOUR_FINISHED_BY_A_CLOCK_TIME,
    )

    merged_schedule = stored_schedule.merge(
        extracted=ShootSchedule(window_end_local=time(hour=10))
    )

    assert merged_schedule.sun_window == MORNING_GOLDEN_HOUR_FINISHED_BY_A_CLOCK_TIME
    assert merged_schedule.window_end_local == time(hour=10)


def test_merge_keeps_the_next_day_start_when_the_start_is_not_changed() -> None:
    """A reply that only adds a subject leaves a sunset-after-midnight start where it is."""
    stored = ShootSchedule(
        shoot_date=date(year=2027, month=6, day=21),
        window_start_local=time(hour=0, minute=2),
        window_end_local=time(hour=0, minute=32),
        window_starts_next_day=True,
    )

    merged = stored.merge(extracted=ShootSchedule(subject="portraits"))

    assert merged.window_starts_next_day is True


def test_merge_resets_the_next_day_start_when_the_person_types_a_start() -> None:
    """A typed start is on the shoot date, so the marker from the old sunset no longer applies."""
    stored = ShootSchedule(
        shoot_date=date(year=2027, month=6, day=21),
        window_start_local=time(hour=0, minute=2),
        window_end_local=time(hour=0, minute=32),
        window_starts_next_day=True,
    )

    merged = stored.merge(
        extracted=ShootSchedule(
            window_start_local=time(hour=21), window_end_local=time(hour=23)
        )
    )

    assert merged.window_starts_next_day is False
