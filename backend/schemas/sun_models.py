"""Sun event models read by the plan's sun chart.

The shape of one day's Astral events lives here, apart from the chart code, so
another reader of the same events can share it without importing the chart.
Every time is timezone-aware and in the timezone passed to
`look_up_sun_events_for_dates`. An event that does not happen on a date, such
as sunset in the midnight sun, is reported with the reason (`MissingSunEvent`),
so a screen or the assistant can say why it is missing instead of showing an
empty list.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SunEventKind = Literal[
    "sunrise",
    "sunset",
    "morning_golden_hour",
    "evening_golden_hour",
    "morning_blue_hour",
    "evening_blue_hour",
]

# The sun events a shoot window (`SunWindow`) can follow: every `SunEventKind`,
# plus `golden_hour` and `blue_hour` for a user who did not say morning or
# evening. Those two never come from Astral and have no time, so the window is
# recorded and the user is asked which one they mean. It is one flat list and
# not `SunEventKind | Literal[...]`, because the strict tool schema counts a
# union of two lists as a union parameter, and the API allows 16 in total.
SunWindowEventKind = Literal[
    "sunrise",
    "sunset",
    "morning_golden_hour",
    "evening_golden_hour",
    "morning_blue_hour",
    "evening_blue_hour",
    "golden_hour",
    "blue_hour",
]


class SunEvent(BaseModel):
    """One named moment or period of a day that matters to a photographer.

    Sunrise and sunset are single moments, so `end` is null for them. Golden
    hour and blue hour are periods with a `start` and an `end`. The start and
    end follow Astral's own definitions of those periods.

    Attributes:
        kind: Which event this is.
        label: A short name a screen or the model can read.
        start: When the event begins, or the moment itself.
        end: When the period ends, or null for a single moment.
    """

    kind: SunEventKind
    label: str
    start: datetime
    end: datetime | None


class MissingSunEvent(BaseModel):
    """A sun event that does not happen on the searched dates, with the reason.

    Astral cannot give a time for an event the sun never produces: no sunrise
    in the polar night, no sunset in the midnight sun. Without a reason the
    screen shows an empty list and the assistant guesses why, so the reason is
    written once, where the sun is measured.

    Attributes:
        kind: Which event is missing.
        label: A short name a screen or the model can read.
        reason: One sentence that says why, such as "There is no sunset on this
            date: the sun stays above the horizon all day (midnight sun)."
    """

    kind: SunEventKind
    label: str
    reason: str


class SunEventLookup(BaseModel):
    """The sun events found on one or more dates, and the ones that never happen.

    Attributes:
        events: Every event found, earliest first.
        missing_events: Each event that happens on none of the searched dates,
            with its reason. An event found on one date and not on another is
            not listed here.
    """

    events: list[SunEvent]
    missing_events: list[MissingSunEvent]
