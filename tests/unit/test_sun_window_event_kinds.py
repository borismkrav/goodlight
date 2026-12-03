"""Checks that a shoot window can follow every sun event Astral reports.

`SunEventKind` lists the events `look_up_sun_events_for_dates` returns, and
`SunWindowEventKind` lists the events a `SunWindow` may follow. The second
list is written out in full, because a union of two lists would use up one of
the API's 16 union parameters, so nothing but a test keeps the two in step.
"""

from typing import get_args

from backend.schemas.sun_models import SunEventKind, SunWindowEventKind


def test_a_sun_window_can_follow_every_event_astral_reports() -> None:
    """A new `SunEventKind` that is missing from `SunWindowEventKind` could never be followed."""
    sun_event_kinds = set(get_args(SunEventKind))
    sun_window_event_kinds = set(get_args(SunWindowEventKind))

    assert sun_event_kinds <= sun_window_event_kinds


def test_the_only_extra_window_events_are_golden_hour_and_blue_hour() -> None:
    """The two extra names stand for "the user did not say morning or evening"."""
    sun_event_kinds = set(get_args(SunEventKind))
    sun_window_event_kinds = set(get_args(SunWindowEventKind))

    assert sun_window_event_kinds - sun_event_kinds == {"golden_hour", "blue_hour"}
