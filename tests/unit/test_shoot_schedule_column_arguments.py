"""Checks how `build_shoot_schedule_column_arguments` spreads a schedule into stored-function arguments.

`planner.shoot_schedule` stores each `ShootSchedule` field as its own column,
and `planner.update_plan` and `planner.insert_shoot_schedule_proposal` take one
argument per column. These tests pin the argument names and the way the
nested `relative_day` becomes three arguments and `sun_window` four, because a
wrong name would only fail when Postgres rejects the call.
"""

from datetime import date, time

from backend.plan.plan_service import build_shoot_schedule_column_arguments
from backend.schemas.models import RelativeDay, ShootSchedule, SunWindow


def test_every_schedule_field_becomes_the_argument_with_its_column_name() -> None:
    """A full schedule fills each column argument, and `relative_day` and `sun_window` stay null."""
    shoot_schedule = ShootSchedule(
        subject="architecture",
        place_name="Belém Tower",
        neighborhood="Belém",
        sublocality="Santa Maria de Belém",
        locality="Lisbon",
        administrative_area_level_1="Lisbon",
        country="Portugal",
        shoot_date=date(year=2026, month=10, day=8),
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
        time_of_day="sunset",
    )

    column_arguments = build_shoot_schedule_column_arguments(
        shoot_schedule=shoot_schedule
    )

    assert column_arguments == {
        "_subject": "architecture",
        "_place_name": "Belém Tower",
        "_neighborhood": "Belém",
        "_sublocality": "Santa Maria de Belém",
        "_locality": "Lisbon",
        "_administrative_area_level_1": "Lisbon",
        "_country": "Portugal",
        "_shoot_date": date(year=2026, month=10, day=8),
        "_relative_day_offset_days": None,
        "_relative_day_weekday": None,
        "_relative_day_occurrence": None,
        "_window_start_local": time(hour=16),
        "_window_end_local": time(hour=18),
        "_window_starts_next_day": False,
        "_time_of_day": "sunset",
        "_sun_window_event": None,
        "_sun_window_start_offset_minutes": None,
        "_sun_window_end_offset_minutes": None,
        "_sun_window_end_offset_from": None,
    }


def test_a_relative_day_becomes_the_three_relative_day_arguments() -> None:
    """"Next Saturday" is stored as a weekday and an occurrence, with no day count."""
    shoot_schedule = ShootSchedule(
        relative_day=RelativeDay(weekday="saturday", occurrence="next"),
    )

    column_arguments = build_shoot_schedule_column_arguments(
        shoot_schedule=shoot_schedule
    )

    assert column_arguments["_relative_day_offset_days"] is None
    assert column_arguments["_relative_day_weekday"] == "saturday"
    assert column_arguments["_relative_day_occurrence"] == "next"
    assert column_arguments["_shoot_date"] is None


def test_a_sun_window_becomes_the_four_sun_window_arguments() -> None:
    """"30 min before evening golden hour, end 30 min after" is stored as an event, two offsets, and where the end offset counts from."""
    shoot_schedule = ShootSchedule(
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=30,
            end_offset_from="event_end",
        ),
    )

    column_arguments = build_shoot_schedule_column_arguments(
        shoot_schedule=shoot_schedule
    )

    assert column_arguments["_sun_window_event"] == "evening_golden_hour"
    assert column_arguments["_sun_window_start_offset_minutes"] == -30
    assert column_arguments["_sun_window_end_offset_minutes"] == 30
    assert column_arguments["_sun_window_end_offset_from"] == "event_end"


def test_a_sun_window_with_a_shoot_length_counts_its_end_from_the_shoot_start() -> None:
    """"30 min before evening golden hour, for 2 hours" is stored as 120 minutes counted from the shoot start."""
    shoot_schedule = ShootSchedule(
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=120,
            end_offset_from="shoot_start",
        ),
    )

    column_arguments = build_shoot_schedule_column_arguments(
        shoot_schedule=shoot_schedule
    )

    assert column_arguments["_sun_window_start_offset_minutes"] == -30
    assert column_arguments["_sun_window_end_offset_minutes"] == 120
    assert column_arguments["_sun_window_end_offset_from"] == "shoot_start"


def test_no_schedule_writes_every_column_as_null() -> None:
    """Before extraction stores anything, every schedule column is written as null.

    The one exception is `_window_starts_next_day`, a column that is never
    null: it is false.
    """
    column_arguments = build_shoot_schedule_column_arguments(shoot_schedule=None)

    assert len(column_arguments) == 19
    assert column_arguments.pop("_window_starts_next_day") is False
    for argument_value in column_arguments.values():
        assert argument_value is None
