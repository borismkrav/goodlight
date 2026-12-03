"""Shared models in `schemas`: the shapes of data the whole app agrees on.

These are pure Pydantic models with no I/O. They describe the schedule Claude
extracts from a shoot sentence (`ShootSchedule`, and `SubmitShootScheduleInput`
with the plan title), a geocoder match and the cached locality or landmark it
becomes (`PlaceAddress`, `PlaceViewport`, `PlaceMatch`, `CachedLocality`,
`CachedPoi`, `ResolvedPlace`), the location cards of a draft
(`LocationCandidate`, `LocationOption`, `LocationOptionCard`), the place the user approved (`ShootLocation`), one
stored pairing of a schedule with a location in a plan's history
(`ShootScheduleLocationEntry`), a schedule version Claude proposed in a session
(`ShootScheduleProposal`), and the persisted `Plan`. `Session` is one session with
Claude, owned by a plan or by a person. `SessionMessage` is one stored turn of a
session. `SessionDetail` is one session as the session screen renders it: the session row, its
stored turns, the token sums and USD cost, and either the plan with its
proposals and location cards, for a session of a plan, or its gear cards
(`GearProposal`, defined with the other gear models), for a session with no
plan. Validation rules that
must hold regardless of who produced the data, such as a schedule naming its
day only one way, live here.
"""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from backend.schemas.gear_models import GearProposal
from backend.schemas.sun_models import SunWindowEventKind

WeekdayName = Literal[
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]
WeekdayOccurrence = Literal["this", "next"]
# The geocoders a cached place can come from. `caches.locality` and
# `caches.poi` check the same list, so a new geocoder is added in both places.
PlaceProvider = Literal["nominatim", "photon"]
# Which picture a plan's hero shows: the city's photo, the chosen location's
# photo, the picture the person uploaded, or the default placeholder. The check
# `ck_plan_photo_display_mode` in `R__planner.plan.sql` checks the same list, so a
# new choice is added in both.
PhotoDisplayMode = Literal["city", "location", "custom", "default"]
# How the session screen draws a stored turn. `text` is an ordinary bubble.
MessageKind = Literal[
    "text",
    "shoot_schedule_confirmed",
    "location_options_intro",
    "shoot_schedule_proposal",
    "choice_options",
    "new_session_scout_offer",
    "gear_proposals",
]
# A plan title, with surrounding spaces removed. A title that is blank after
# that is rejected, so it never replaces the stored name.
PlanName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
# A session title, with surrounding spaces removed. A title that is blank
# after that is rejected, so it never replaces the stored name.
SessionName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
# The stage a plan is in. `shoot_schedule` is the user giving or correcting the
# date, time, subject, and city. `location_scouting` is the schedule confirmed
# and a location being picked, including while the card search runs.
# `draft_submitted` is location cards ready for the user. `approved` and
# `failed` are the ends. The step inside `shoot_schedule` is
# `ShootScheduleStatus`, not part of this value.
PlanStatus = Literal[
    "shoot_schedule",
    "location_scouting",
    "draft_submitted",
    "approved",
    "failed",
]
# Where one version of the shoot schedule is in its own workflow. `started` is
# the row before extraction runs. `gathering_schedule` is Claude waiting for
# the user's answer. `schedule_collected` is every group filled and the user
# not yet confirming. `proposed` is a version Claude proposed in a session, waiting
# for the user to press Approve on its card. `confirmed` is the user's
# confirmation or approval. `rejected` is a version that was never confirmed
# and was replaced by a restore. `failed` is a version whose extraction stopped.
ShootScheduleStatus = Literal[
    "started",
    "gathering_schedule",
    "schedule_collected",
    "proposed",
    "confirmed",
    "rejected",
    "failed",
]


class ClientClock(BaseModel):
    """The visitor's current time and timezone, as the browser reports them.

    The extraction prompt shows these to Claude so "tomorrow", "Saturday",
    or "Christmas" can become a calendar date. The server's own clock is not
    the visitor's, and a model has no clock of its own.

    Attributes:
        local_time: The browser's current time with its UTC offset.
        timezone_name: The browser's IANA timezone, such as `America/New_York`.
    """

    local_time: datetime
    timezone_name: str = Field(min_length=1, max_length=64)

    @field_validator("local_time")
    @classmethod
    def local_time_has_an_offset(cls, local_time: datetime) -> datetime:
        """Reject a time with no UTC offset, because its date would be a guess.

        Args:
            local_time: The value the browser sent.

        Returns:
            The same time.

        Raises:
            ValueError: The time has no UTC offset.
        """
        if local_time.tzinfo is None:
            raise ValueError("local_time needs a UTC offset")
        return local_time


class RelativeDay(BaseModel):
    """A day named relative to today, stored until a city timezone is known.

    Claude copies one shape from the sentence and does not pick a calendar
    date. `offset_days` is a count from today in the destination city: 0 is
    today, 1 is tomorrow, 2 is in two days. `weekday` and `occurrence` name
    a weekday. `this` is the next time that weekday happens, including
    today. `next` is seven days after that. A later step turns the shape
    into `shoot_date` once the city timezone is known, because that city's
    date can differ from the server's date.

    Attributes:
        offset_days: Days after today, when the user counted days.
        weekday: The weekday they named.
        occurrence: `this` or `next` for that weekday.
    """

    offset_days: int | None = Field(default=None, ge=0, le=366)
    weekday: WeekdayName | None = None
    occurrence: WeekdayOccurrence | None = None

    @model_validator(mode="after")
    def one_relative_shape(self) -> Self:
        """Reject a relative day that is not one complete shape.

        A day count and a weekday together would be two dates. A weekday
        without `this` or `next` would not say which week. The extraction
        call sends this error back so Claude can send one shape.

        Returns:
            This relative day when it is one complete shape.

        Raises:
            ValueError: Both shapes are set, or the weekday shape is incomplete.
        """
        has_offset = self.offset_days is not None
        has_weekday = self.weekday is not None
        has_occurrence = self.occurrence is not None
        if has_offset and (has_weekday or has_occurrence):
            raise ValueError("relative_day is a day count or a weekday, not both")
        if has_offset:
            return self
        if has_weekday and has_occurrence:
            return self
        raise ValueError(
            "relative_day needs offset_days, or both weekday and occurrence"
        )


# The furthest a shoot may start before, or end after, the sun event it
# follows. Four hours covers "an hour around sunset" with plenty of room, and a
# larger number is more likely a mistake than a request.
MAX_SUN_WINDOW_OFFSET_MINUTES = 240

# The longest a shoot that follows the sun may run when the user gives its
# length. Twelve hours is a full day of work, and a larger number is more
# likely a mistake than a request.
MAX_SUN_WINDOW_LENGTH_MINUTES = 720

# The point `SunWindow.end_offset_minutes` is counted from: the end of the sun
# event, or the moment the shoot starts. `clock_time` means the end is not
# counted from anything: it is the clock time the user stated, kept in
# `ShootSchedule.window_end_local`.
SunWindowEndReference = Literal["event_end", "shoot_start", "clock_time"]


class SunWindow(BaseModel):
    """A shoot window tied to one sun event, stored until the place and the day are known.

    A user can say "30 minutes before evening golden hour, end 30 minutes
    after" before the day of the shoot is known, and golden hour moves with
    the day and the city. So Claude copies the request into this shape, and
    `resolve_sun_window` in `backend/plan/sun_window.py` turns it into
    `window_start_local` and `window_end_local` once both are known. It stays
    on the schedule after that, so a later change of day or city works the
    clock times out again. Claude never does the arithmetic.

    A user states where the shoot ends in one of two ways, so
    `end_offset_from` says which point `end_offset_minutes` is counted from.
    "End 30 minutes after golden hour" counts from `event_end`. "Start 30
    minutes before golden hour and shoot for 2 hours" counts from
    `shoot_start`. Storing the second sentence as an offset from the event's
    end would need the length of golden hour on that day, which only the sun
    calculation knows. "Start 30 minutes before golden hour and finish by 9
    a.m." ends at a clock time, so `end_offset_from` is `clock_time`: the
    end is the `window_end_local` the user stated, `end_offset_minutes` is 0,
    and only the start is worked out from the sun.

    A user can also say "golden hour" without saying morning or evening.
    Claude then records `golden_hour` (or `blue_hour`) as the event. The
    window is kept with its offsets, and `leaves_morning_or_evening_open` is
    true until the user answers and Claude records the specific event, so
    the user is asked only that one question and not for the hours.

    Attributes:
        sun_event: The sun event the window follows, such as
            `evening_golden_hour` or `sunset`, or `golden_hour` or
            `blue_hour` when the user did not say morning or evening.
        start_offset_minutes: Minutes from the start of that event to the
            shoot start. Negative is before the event, 0 is at its start.
        end_offset_minutes: Minutes from the point named by `end_offset_from`
            to the shoot end. After `event_end`, 0 is the end of the event and
            a negative number is before it. After `shoot_start`, it is the
            length of the shoot. With `clock_time` it is always 0, because
            the end is `window_end_local`. Sunrise and sunset are single
            moments, so `event_end` is that moment, except in a window with
            no length of its own (`covers_the_light_around_sunrise_or_sunset`).
        end_offset_from: `event_end`, `shoot_start`, or `clock_time`. Claude
            always sends it, because the strict tool schema lists every field
            as required.
    """

    sun_event: SunWindowEventKind
    start_offset_minutes: int = Field(
        ge=-MAX_SUN_WINDOW_OFFSET_MINUTES, le=MAX_SUN_WINDOW_OFFSET_MINUTES
    )
    end_offset_minutes: int = Field(
        ge=-MAX_SUN_WINDOW_LENGTH_MINUTES, le=MAX_SUN_WINDOW_LENGTH_MINUTES
    )
    end_offset_from: SunWindowEndReference

    @property
    def leaves_morning_or_evening_open(self) -> bool:
        """True when the event is `golden_hour` or `blue_hour`, with no morning or evening.

        Such a window has no time yet, because Astral knows the morning and the
        evening event of a day, and not "golden hour" alone. Guessing one would
        plan the shoot in the wrong light, so the window waits for the user.
        """
        return self.sun_event in ("golden_hour", "blue_hour")

    @property
    def covers_the_light_around_sunrise_or_sunset(self) -> bool:
        """True for a bare "sunrise shoot" or "sunset shoot": the light around the moment.

        A person who books a sunrise shoot means morning blue hour through
        morning golden hour, not the instant the sun crosses the horizon. Such a
        request is copied as the event with offsets 0 and 0 from `event_end`,
        which, counted from the moment, is a window of no length: "sunrise to
        golden hour" was stored as 07:09 to 07:09 and every screen read it as
        24 hours. Only this shape is widened. A window with its own offsets or
        length, such as "an hour around sunset", still counts from the moment,
        so windows already stored keep their times.
        """
        is_sunrise_or_sunset = self.sun_event in ("sunrise", "sunset")
        has_no_length_of_its_own = (
            self.start_offset_minutes == 0
            and self.end_offset_minutes == 0
            and self.end_offset_from == "event_end"
        )
        return is_sunrise_or_sunset and has_no_length_of_its_own

    @property
    def ends_at_clock_time(self) -> bool:
        """True when the shoot end is a stated clock time and not a sun-based point.

        Callers use this to keep `ShootSchedule.window_end_local` when the
        window's clock times are worked out, because for this window that
        field holds what the user said and is not a result.
        """
        return self.end_offset_from == "clock_time"

    @model_validator(mode="after")
    def end_offset_stays_in_range_of_its_reference(self) -> Self:
        """Reject an end offset that is too large for the point it counts from.

        Four hours before or after the event is a plausible request, and
        twelve hours after the event is a mistake. Twelve hours of shoot
        length is plausible, and a shoot that ends before it starts is a
        mistake. One field holds both kinds of number, so the range depends
        on `end_offset_from`. A `clock_time` end takes its time from
        `window_end_local`, so any other number here would be ignored and
        mislead the next reader.

        Returns:
            This window when its end offset is in range.

        Raises:
            ValueError: The end is a `clock_time` and the offset is not 0, or
                the offset is more than four hours from the event end, or the
                shoot length is not between 1 minute and 12 hours.
        """
        if self.end_offset_from == "clock_time":
            if self.end_offset_minutes != 0:
                raise ValueError(
                    "end_offset_minutes must be 0 when end_offset_from is "
                    "clock_time, because the end is window_end_local"
                )
            return self
        if self.end_offset_from == "event_end":
            if abs(self.end_offset_minutes) > MAX_SUN_WINDOW_OFFSET_MINUTES:
                raise ValueError(
                    "end_offset_minutes from event_end must be within "
                    f"{MAX_SUN_WINDOW_OFFSET_MINUTES} minutes"
                )
            return self
        if not 1 <= self.end_offset_minutes <= MAX_SUN_WINDOW_LENGTH_MINUTES:
            raise ValueError(
                "end_offset_minutes from shoot_start is the shoot length, "
                f"between 1 and {MAX_SUN_WINDOW_LENGTH_MINUTES} minutes"
            )
        return self


class ShootSchedule(BaseModel):
    """Schedule copied from the user's shoot sentence.

    `ShootScheduleService` asks Claude to fill this from each user message
    before any location lookup. Every field is optional because the sentence may omit it. A null
    means the user did not say it, so a later step can ask instead of
    searching for a place or a time the model invented. `shoot_date` is a
    calendar date the user stated. `relative_day` keeps a day count or a
    weekday so this model does not turn that phrase into a date before a
    timezone is known. `window_start_local` and `window_end_local` are clock
    times the user stated, with no timezone, and both are required before
    planning. `time_of_day` keeps a word such as "sunset" that is not a clock
    time. It helps the question for the missing hours and the location
    search, and it does not replace the clock window. `sun_window` keeps a
    window tied to a sun event, such as "30 minutes before golden hour", and
    the clock fields are worked out from it once the place and the day are
    known. When that window ends at a clock time ("finish by 9 a.m."),
    `window_end_local` is the stated end and only the start is worked out.
    `window_starts_next_day` is true when that worked-out start falls on the
    day after `shoot_date`: near the Arctic in summer, sunset on the evening of
    21 June is at 00:02 on 22 June. The clock times carry no date, so without
    it that window would read as 00:02 on 21 June, a day early. Claude never
    sets it: it is left out of the tool's schema, and only `resolve_sun_window`
    sets it. `backend/plan/shoot_window.py` turns the three fields into the
    window's real start and end.

    The place fields use Google's address component names, from the most
    specific to the least: `place_name` is a spot such as Brooklyn Bridge,
    `neighborhood` is a named area such as DUMBO, `sublocality` is a borough
    or district such as Brooklyn, `locality` is the city or town,
    `administrative_area_level_1` is the state or province, and `country`.
    Keeping Brooklyn in `sublocality` instead of `locality` is what lets the
    place lookup find it inside New York City.

    The rules about this schedule live here too. `merge` combines the schedule
    from two messages, `names_a_place` says whether any place level
    was stated, and `missing_groups` says which of the four groups
    (subject, place, day, time) are still empty. Keeping them on the model
    means `ShootScheduleService` does not need a separate object to answer
    questions about a `ShootSchedule`.
    """

    subject: str | None = None
    place_name: str | None = None
    neighborhood: str | None = None
    sublocality: str | None = None
    locality: str | None = None
    administrative_area_level_1: str | None = None
    country: str | None = None
    shoot_date: date | None = None
    relative_day: RelativeDay | None = None
    window_start_local: time | None = None
    window_end_local: time | None = None
    window_starts_next_day: SkipJsonSchema[bool] = False
    time_of_day: (
        Literal["morning", "afternoon", "golden_hour", "sunset", "night"] | None
    ) = None
    sun_window: SunWindow | None = None

    @field_validator(
        "subject",
        "place_name",
        "neighborhood",
        "sublocality",
        "locality",
        "administrative_area_level_1",
        "country",
        mode="before",
    )
    @classmethod
    def blank_text_is_missing(cls, value: object) -> object:
        """Treat a blank string as a missing schedule detail.

        Claude sometimes sends "" for a field the sentence did not mention.
        A later search would treat that as a real city or subject. Null is
        the same meaning as "the user did not say this."
        """
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @property
    def names_a_place(self) -> bool:
        """True when the user stated a landmark, a neighborhood, a sublocality, or a locality.

        The place group is resolved by a geocoder lookup, and that lookup
        has nothing to search for until one of these fields is set. A state
        or a country alone is not a place to shoot, so those two fields do
        not count.
        """
        place_levels = (
            self.place_name,
            self.neighborhood,
            self.sublocality,
            self.locality,
        )
        stated_place_levels = [
            place_level for place_level in place_levels if place_level is not None
        ]
        return len(stated_place_levels) > 0

    @property
    def false_flags_to_leave_out(self) -> set[str]:
        """Name the true-or-false fields that are false, for a dump of only the stated details.

        A schedule is written for Claude and stored in session text with
        `exclude_none=True`, so a detail the user never gave is left out.
        `window_starts_next_day` is never null, so that option keeps it even
        when it is false and says nothing. Passing this set as `exclude` leaves
        it out until it is true, when Claude needs to know the start is after
        midnight.
        """
        if self.window_starts_next_day:
            return set()
        return {"window_starts_next_day"}

    @property
    def sun_window_leaves_morning_or_evening_open(self) -> bool:
        """True when the schedule has a `sun_window` that says only golden hour or blue hour.

        `ShootScheduleService` and `PlanService` both use this to tell the user
        to answer "morning or evening?" and not to be asked for clock times.
        A schedule with no `sun_window` returns False.
        """
        return (
            self.sun_window is not None
            and self.sun_window.leaves_morning_or_evening_open
        )

    @model_validator(mode="after")
    def one_day_field(self) -> Self:
        """Reject schedule that carry both a calendar date and a relative day.

        The two fields are two ways to name one day. Keeping both would
        leave the later date step unsure which one the user meant.

        Returns:
            This schedule when at most one day field is set.

        Raises:
            ValueError: `shoot_date` and `relative_day` are both set.
        """
        if self.shoot_date is not None and self.relative_day is not None:
            raise ValueError("send shoot_date or relative_day, not both")
        return self

    def merge(self, *, extracted: Self) -> Self:
        """Apply the schedule from a later message on top of these stored schedule.

        A non-null field on `extracted` replaces the stored value, so the
        user can correct a locality they already gave. A null field on
        `extracted` leaves the stored value, so a reply that only adds the
        subject does not wipe the locality from the previous message. A newly
        stated day replaces the other day field, so "this Saturday" does
        not stay beside a calendar date from an earlier message.

        The clock window and `sun_window` are two ways to state the time. A
        newly stated `sun_window` wins: the stored clock times are removed and
        worked out again after the merge, so a clock time sent beside it is
        not kept. Removing them matters when the new window is only
        `golden_hour`, which has no time yet: the old clock times would
        otherwise stay and hide that the user still has to say morning or
        evening. A newly stated clock time with no `sun_window` removes the
        stored one, because the user now wants that clock time and not a
        window that follows the sun.

        A `sun_window` that ends at a clock time is the one exception, because
        its end is the user's `window_end_local`. A new window of that kind
        keeps the end sent beside it, or the stored end when none was sent.
        A later message that only changes the end, such as "finish by 10
        instead", keeps the stored window and replaces just the end, because
        the start still follows the sun.

        `window_starts_next_day` belongs to the start time. It is never copied
        from `extracted`, because Claude does not send it. It is reset to
        false whenever the merge replaces or clears the start, because a
        typed start is on the shoot date and a new sun window's start is
        worked out again, which sets it once more when needed.

        Args:
            extracted: The schedule Claude copied from the latest user message.

        Returns:
            One `ShootSchedule` with both messages applied.
        """
        stated_values = {
            field_name: getattr(extracted, field_name)
            for field_name in type(extracted).model_fields
            if getattr(extracted, field_name) is not None
            and field_name != "window_starts_next_day"
        }
        merged_schedule = self.model_copy(update=stated_values)
        if extracted.shoot_date is not None:
            merged_schedule.relative_day = None
        elif extracted.relative_day is not None:
            merged_schedule.shoot_date = None
        states_a_clock_time = (
            extracted.window_start_local is not None
            or extracted.window_end_local is not None
        )
        stored_window_ends_at_clock_time = (
            self.sun_window is not None and self.sun_window.ends_at_clock_time
        )
        only_the_end_is_restated = (
            stored_window_ends_at_clock_time and extracted.window_start_local is None
        )
        if (
            extracted.sun_window is None
            and states_a_clock_time
            and not only_the_end_is_restated
        ):
            merged_schedule.sun_window = None
        if extracted.sun_window is not None:
            merged_schedule.window_start_local = None
            if not extracted.sun_window.ends_at_clock_time:
                merged_schedule.window_end_local = None
        start_was_replaced_or_cleared = (
            extracted.window_start_local is not None or extracted.sun_window is not None
        )
        if start_was_replaced_or_cleared:
            merged_schedule.window_starts_next_day = False
        return merged_schedule

    @property
    def time_is_known(self) -> bool:
        """True when the schedule has a complete shoot window, as clock times or as a sun window.

        `missing_groups` and `ShootScheduleService` both ask this, so one rule
        says when the time group is filled. A window needs a start and an end:
        both clock fields, or a `sun_window` that names a specific event. A
        `sun_window` whose event is only `golden_hour` or `blue_hour` does not
        count, because it does not say morning or evening. A `sun_window` that
        ends at a clock time counts only while `window_end_local` is set,
        because that field is the end.
        """
        clock_window_is_known = (
            self.window_start_local is not None and self.window_end_local is not None
        )
        sun_window_is_known = (
            self.sun_window is not None
            and not self.sun_window.leaves_morning_or_evening_open
            and (
                not self.sun_window.ends_at_clock_time
                or self.window_end_local is not None
            )
        )
        return clock_window_is_known or sun_window_is_known

    def missing_groups(self, *, place_is_resolved: bool) -> list[str]:
        """Return the schedule groups that are still empty, in a stable order.

        Subject must be set. Place counts only when `place_is_resolved` is
        true, which means a `caches.locality` row is stored for the plan. A
        locality string alone is not enough, because it can still be the
        wrong place until the geocoder result is stored. Day is `shoot_date`
        or `relative_day`. Time is both clock fields, `window_start_local` and
        `window_end_local`, or a `sun_window`. A `sun_window` fills it even
        before the day is known, so the user is not asked for clock times
        they already described; its clock times are worked out as soon as
        the place and the day are known. A `sun_window` that ends at a clock
        time fills it only while `window_end_local` is set, because that
        field is the end. A `sun_window` whose event is only
        `golden_hour` or `blue_hour` does not fill it, because it does not say
        which part of the day, so the user is asked morning or evening. A word
        such as "afternoon" in `time_of_day` does not fill the time group,
        because later steps need the hours of the shoot, and "afternoon" does
        not give them. One clock field does not fill it either, because a
        window needs a start and an end. Planning may start only when this
        list is empty.

        Args:
            place_is_resolved: True when a `caches.locality` row is stored
                for this plan.

        Returns:
            The missing group names. An empty list means planning may start.
        """
        missing_schedule_groups: list[str] = []
        if self.subject is None:
            missing_schedule_groups.append("subject")
        if not place_is_resolved:
            missing_schedule_groups.append("place")
        day_is_known = self.shoot_date is not None or self.relative_day is not None
        if not day_is_known:
            missing_schedule_groups.append("day")
        if not self.time_is_known:
            missing_schedule_groups.append("time")
        return missing_schedule_groups


class ShootScheduleChange(ShootSchedule):
    """A change to a confirmed shoot schedule, as `propose_schedule_change` and an `offer_choices` option send it.

    Every `ShootSchedule` field means "set this value", and a null field keeps
    the current value, so a null `place_name` cannot remove a landmark the plan
    already names. `removes_place_name` says that instead. A user who asks for
    "somewhere else in Miami" on a plan that names Vizcaya keeps Miami and
    loses Vizcaya, so the plan can be scouted again.

    Attributes:
        removes_place_name: True when the user wants other places instead of
            the landmark the schedule names. The city stays. The landmark's
            neighborhood and borough stay only when the change states them.
    """

    removes_place_name: bool = False

    def schedule_fields(self) -> ShootSchedule:
        """Return the change without `removes_place_name`, as the `ShootSchedule` that `merge` reads.

        `merge` copies every non-null field of the model it is given, so
        passing this model itself would copy `removes_place_name` onto the
        stored schedule.
        """
        return ShootSchedule.model_validate(
            obj=self.model_dump(exclude={"removes_place_name"})
        )


class PlaceAddress(BaseModel):
    """The levels of one geocoder address, named after Google's address component types.

    Each geocoder names address levels its own way: Nominatim calls Brooklyn
    a `suburb` and Google calls it a `sublocality`. Each geocoder class
    translates its answer into this one shape, so `PlaceResolutionService`
    reads the same field names whichever geocoder answered. Every field is
    optional because an address can skip a level: Singapore has no state.

    Attributes:
        country: The country name, such as United States.
        country_code: The two-letter country code, in uppercase.
        administrative_area_level_1: The state or province, such as New York.
        administrative_area_level_2: The county, such as Kings County.
        locality: The city or town, such as New York.
        sublocality: A borough or district inside the locality, such as Brooklyn.
        neighborhood: A named area inside the sublocality, such as DUMBO.
        route: The street name.
        street_number: The house number on the street.
        postal_code: The postal or ZIP code.
    """

    country: str | None = None
    country_code: str | None = None
    administrative_area_level_1: str | None = None
    administrative_area_level_2: str | None = None
    locality: str | None = None
    sublocality: str | None = None
    neighborhood: str | None = None
    route: str | None = None
    street_number: str | None = None
    postal_code: str | None = None


class PlaceViewport(BaseModel):
    """The rectangle a place covers on the map.

    A later search for spots inside a park or a neighborhood can limit itself
    to this rectangle instead of a radius around one point. `low` is the
    south-west corner and `high` is the north-east corner, the names Google
    uses for a viewport.

    Attributes:
        low_latitude: Latitude of the south edge.
        low_longitude: Longitude of the west edge.
        high_latitude: Latitude of the north edge.
        high_longitude: Longitude of the east edge.
    """

    low_latitude: float
    low_longitude: float
    high_latitude: float
    high_longitude: float


class PlaceMatch(BaseModel):
    """One place a geocoder returned for a name the user typed.

    A geocoder is the service that turns a place name into coordinates and an
    address. The geocoder class fills this model, so a geocoder object never
    leaves that class and the rest of the application does not depend on one
    geocoder's field names.

    Attributes:
        provider: Which geocoder answered.
        provider_place_id: That geocoder's id for the place, such as
            `way/56469108` from Nominatim, or None when
            the answer had none.
        display_name: The geocoder's name for the place, such as Brooklyn
            Bridge Park, or None when the place has no name of its own.
        formatted_address: The full address as one line of text.
        importance: The geocoder's ranking number. A higher number is the
            match the geocoder considers more significant.
        latitude: The latitude of the place's point.
        longitude: The longitude of the place's point.
        viewport: The rectangle the place covers, or None when the geocoder
            gave none.
        place_types: The geocoder's own words for what the place is, such as
            `man_made` and `bridge` from Nominatim.
        address: The address levels, translated into Google's names.
    """

    provider: PlaceProvider
    provider_place_id: str | None = None
    display_name: str | None = None
    formatted_address: str | None = None
    importance: float
    latitude: float
    longitude: float
    viewport: PlaceViewport | None = None
    place_types: list[str] = Field(default_factory=list)
    address: PlaceAddress


class AddressSuggestion(BaseModel):
    """One address offered while a person types the place of a shoot.

    The Enter Location box on the plan Overview lists these. When the person
    picks one, the screen sends the whole suggestion back, and
    `PlaceResolutionService.store_picked_place` stores it, so the server does
    not have to search a second time for what the person already chose.

    Attributes:
        place_name: What the place is called: a landmark's name, or the house
            number and street for a plain address such as `3251 South Miami
            Avenue`.
        formatted_address: The full address as one line of text.
        latitude: The latitude of the place's point.
        longitude: The longitude of the place's point.
        provider_place_id: The geocoder's id for the place, such as
            `W56469108` from Photon, or None when the answer had none.
        address: The address levels, in Google's names.
    """

    place_name: str
    formatted_address: str
    latitude: float
    longitude: float
    provider_place_id: str | None = None
    address: PlaceAddress

    def build_schedule_place_fields(self) -> ShootSchedule:
        """Return a schedule that holds only this suggestion's place levels.

        The schedule's place fields use the same names as the address levels.
        `ShootScheduleService.apply_schedule_change` merges this schedule onto
        the stored one, so the merged schedule names the place the person
        picked and not the one they typed earlier.

        Returns:
            A schedule with the place name and the address levels set, and
            every other field null.
        """
        return ShootSchedule(
            place_name=self.place_name,
            neighborhood=self.address.neighborhood,
            sublocality=self.address.sublocality,
            locality=self.address.locality,
            administrative_area_level_1=self.address.administrative_area_level_1,
            country=self.address.country,
        )

    def build_place_match(self) -> PlaceMatch:
        """Turn the suggestion into the `PlaceMatch` that `store_picked_place` stores.

        Photon is the only source of suggestions, so the match says `photon`.
        `importance` is required on a match because geocoder results are
        ranked, but a picked suggestion is never ranked against others, so it
        is 1.0.

        Returns:
            A match with this suggestion's name, address, and point.
        """
        return PlaceMatch(
            provider="photon",
            provider_place_id=self.provider_place_id,
            display_name=self.place_name,
            formatted_address=self.formatted_address,
            importance=1.0,
            latitude=self.latitude,
            longitude=self.longitude,
            address=self.address,
        )


class CachedLocality(BaseModel):
    """One locality row in `caches.locality`.

    A locality is a city or a town. The row is written the first time a
    place resolves to this locality. Later requests read `timezone_name` from
    here instead of computing it again. `country_code` is the two-letter code,
    stored in uppercase. `formatted_address`, the viewport, `place_types`, and
    `provider_place_id` describe the geocoder's answer for the locality itself,
    and are null when the row was created from a landmark's address.
    `photo_url` is the locality's stored reference photo, or null when no
    photo was found or none was looked up yet. The plan screen shows it as is.
    """

    locality_id: str
    locality: str
    administrative_area_level_2: str | None = None
    administrative_area_level_1: str | None = None
    country: str
    country_code: str
    formatted_address: str | None = None
    latitude: float
    longitude: float
    viewport_low_latitude: float | None = None
    viewport_low_longitude: float | None = None
    viewport_high_latitude: float | None = None
    viewport_high_longitude: float | None = None
    place_types: list[str] = Field(default_factory=list)
    provider: PlaceProvider
    provider_place_id: str | None = None
    retrieved_at: datetime
    timezone_name: str
    photo_url: str | None = None


class CachedPoi(BaseModel):
    """One landmark row in `caches.poi`.

    A poi (point of interest) is a named place such as a bridge, a park, or a
    neighborhood. `locality_id` points at the `caches.locality` row for the
    locality on that landmark's address, so the landmark and the locality are
    stored once and reused together. `poi_name` is the name that was searched
    for, and `display_name` is the geocoder's name for the place. The address
    fields are the levels below the locality, plus the county, because a
    county can sit inside a locality. `photo_url` is the landmark's stored
    reference photo, or null when none was found or none was looked up yet.
    """

    poi_id: str
    poi_name: str
    locality_id: str
    display_name: str | None = None
    formatted_address: str | None = None
    administrative_area_level_2: str | None = None
    sublocality: str | None = None
    neighborhood: str | None = None
    route: str | None = None
    street_number: str | None = None
    postal_code: str | None = None
    latitude: float
    longitude: float
    viewport_low_latitude: float | None = None
    viewport_low_longitude: float | None = None
    viewport_high_latitude: float | None = None
    viewport_high_longitude: float | None = None
    place_types: list[str] = Field(default_factory=list)
    provider: PlaceProvider
    provider_place_id: str | None = None
    retrieved_at: datetime
    photo_url: str | None = None


class CachedPlacePhoto(BaseModel):
    """The cached photo lookup result for one landmark or one locality.

    `caches.get_poi_photo` and `caches.get_locality_photo` return a row only
    while the lookup is fresh.
    A null `photo_url` is a stored miss: the lookup ran and found no photo,
    so the caller does not ask Wikimedia Commons again yet.
    """

    photo_url: str | None = None


class ResolvedPlace(BaseModel):
    """The one locality, and optional landmark, chosen for a user's place name.

    `locality_id` and `poi_id` are the cache rows. `poi_id` is null when the
    user named a locality and not a landmark. Latitude and longitude are the
    landmark point when `poi_id` is set, and the locality point otherwise.
    The other fields are the stored address and timezone, copied here so the
    caller can fill `ShootSchedule` without reading the cache again.
    `sublocality` and `neighborhood` come from the landmark row, or from the
    geocoder's answer when an area such as Brooklyn was looked up. They are
    None when a cached locality row answered, because that row stores no
    borough or neighborhood.
    """

    locality_id: str
    poi_id: str | None = None
    locality: str
    sublocality: str | None = None
    neighborhood: str | None = None
    administrative_area_level_1: str | None = None
    country: str
    country_code: str
    latitude: float
    longitude: float
    timezone_name: str


class LocationCandidate(BaseModel):
    """One place name Claude suggested before the city check.

    `PlanLocationService` asks Claude for this shape, then asks
    `PlaceResolutionService` whether the name lands in the plan's city.
    The three bullets stay with the candidate so a confirmed card can keep
    them without a second model call.

    Attributes:
        name: The place name Claude suggested.
        label: A short tag such as Brutalist or Coastal.
        match_bullets: Three reasons this place fits the shoot schedule.
    """

    name: str
    label: str
    match_bullets: list[str] = Field(min_length=3, max_length=3)


class LocationOption(BaseModel):
    """One saved location card for a plan, as the view `planner.location_options` returns it.

    The table `planner.location_option` stores only `poi_id` for the card's
    place. The view joins that place's name, borough, neighborhood,
    coordinates, and photo from `caches.poi`, so they are filled when the card
    is read and are not arguments when it is written. The API card leaves the
    coordinates off. An unresolved slot has no place and shows a replay control when the search
    could not fill the slot.

    Attributes:
        location_option_id: The row id.
        plan_id: The plan that owns this card.
        session_id: The session the card was scouted in. Each session has its
            own set of cards.
        scouted_for_locality_id: The locality of the schedule the card was
            scouted for, or null when that schedule had no resolved locality.
        scouted_for_sublocality: The borough that schedule named, or null.
        scouted_for_neighborhood: The neighborhood that schedule named, or null.
        scouted_for_poi_id: The landmark of that schedule, or null for a city
            plan.
        poi_id: The `caches.poi` row of the card's own place, or null when
            unresolved.
        position: Slot index from 1, left to right on the screen.
        location_option_name: The place's name from `caches.poi`, or null when unresolved.
        sublocality: The place's borough from `caches.poi`, or null.
        neighborhood: The place's neighborhood from `caches.poi`, or null.
        label: A short tag, or null when unresolved.
        match_bullets: Three reasons this place fits, empty when unresolved.
        photo_url: The place's Commons thumbnail URL from `caches.poi`, or null
            when none was found.
        latitude: The place's latitude from `caches.poi`, or null when unresolved.
        longitude: The place's longitude from `caches.poi`, or null when unresolved.
        selection_status: pending, approved, or rejected for a ready card.
        card_state: ready when confirmed, unresolved when the search could not fill the slot.
    """

    location_option_id: str
    plan_id: UUID
    session_id: UUID
    scouted_for_locality_id: str | None = None
    scouted_for_sublocality: str | None = None
    scouted_for_neighborhood: str | None = None
    scouted_for_poi_id: str | None = None
    poi_id: str | None = None
    position: int
    location_option_name: str | None = None
    sublocality: str | None = None
    neighborhood: str | None = None
    label: str | None = None
    match_bullets: list[str] = Field(default_factory=list)
    photo_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    selection_status: Literal["pending", "approved", "rejected"] | None = None
    card_state: Literal["ready", "unresolved"]


class LocationOptionCard(BaseModel):
    """One location card the session screen can render.

    Coordinates stay out of this model so the browser never receives them.
    Rejected rows are filtered before this model is built.

    Attributes:
        location_option_id: The row id used by approve, reject, and retry.
        position: Slot index from 1.
        location_option_name: The confirmed place name, or null when unresolved.
        sublocality: The place's borough, such as Brooklyn, or null. The card
            shows it under the name.
        neighborhood: The place's neighborhood, such as DUMBO, or null.
        label: A short tag, or null when unresolved.
        match_bullets: Three reasons this place fits, empty when unresolved.
        photo_url: A Commons thumbnail URL, or null when none was found.
        selection_status: pending or approved for a ready card.
        card_state: ready when confirmed, unresolved when the search could not fill the slot.
        is_outdated: True when the plan's schedule now names a different city,
            borough, neighborhood, or landmark than the one this card was
            scouted for, so the card can no longer be approved or rejected.
    """

    location_option_id: str
    position: int
    location_option_name: str | None = None
    sublocality: str | None = None
    neighborhood: str | None = None
    label: str | None = None
    match_bullets: list[str] = Field(default_factory=list)
    photo_url: str | None = None
    selection_status: Literal["pending", "approved"] | None = None
    card_state: Literal["ready", "unresolved"]
    is_outdated: bool = False


class ShootLocation(BaseModel):
    """One place the user picked, as the view `planner.shoot_locations` returns it.

    The row is created when the user approves a location card, or a schedule
    change that names a landmark. The table `planner.shoot_location` stores
    only `poi_id`, the place's `caches.poi` row, and the card's label. The view
    joins the place's name, borough, neighborhood, coordinates, and photo from
    that row, which is never deleted, so the location stays readable after a later search
    replaces the cards. A plan can hold several of these over time, because
    the user can scout again after approving one. The one the plan shows is on
    its current pairing.

    Attributes:
        shoot_location_id: The id the database generated.
        plan_id: The plan the location belongs to.
        poi_id: The `caches.poi` row of the place.
        location_name: The place's name from `caches.poi`.
        sublocality: The place's borough from `caches.poi`, or null.
        neighborhood: The place's neighborhood from `caches.poi`, or null.
        formatted_address: The place's full address as one line, from
            `caches.poi`, or null when the geocoder gave none.
        label: The card's short tag, or null.
        latitude: The place's latitude from `caches.poi`.
        longitude: The place's longitude from `caches.poi`.
        photo_url: The place's Commons thumbnail URL from `caches.poi`, or null
            when none was found.
        created_at: When the row was inserted.
    """

    shoot_location_id: UUID
    plan_id: UUID
    poi_id: str
    location_name: str
    sublocality: str | None = None
    neighborhood: str | None = None
    formatted_address: str | None = None
    label: str | None = None
    latitude: float
    longitude: float
    photo_url: str | None = None
    created_at: datetime


DEFAULT_PLAN_NAME = "Untitled"


class ShootScheduleSubmission(ShootSchedule):
    """The arguments Claude sends to `submit_shoot_schedule` on a reply, not a stored schedule.

    A person can answer "what time?" with "you pick" or "whatever is prettiest".
    The sentence then states no time, and asking again would loop. Claude
    cannot tell the application to choose a window through the schedule
    fields, because the application owns that choice (`ShootScheduleService`
    picks the window). `person_left_time_to_assistant` is how Claude reports the
    person's words. It is a fact about one message, so it is not part of
    `ShootSchedule` and is never written into the stored schedule JSON.

    Attributes:
        person_left_time_to_assistant: True when the person said the assistant
            should choose the time. False when they gave a time, asked about
            the time, or did not mention it.
    """

    person_left_time_to_assistant: bool = False


class SubmitShootScheduleInput(ShootScheduleSubmission):
    """The arguments Claude sends to `submit_shoot_schedule`, including the title.

    The first message is extracted before a plan exists. `plan_name` is
    the short title from that message. It is stored on `planner.plan`.
    The schedule stored in `shoot_schedule` are built without this field, so the
    title is not written into the schedule JSON.
    """

    plan_name: PlanName


class Session(BaseModel):
    """One row from `planner.session`: a session with Claude.

    A session owns the stored turns that point at its `session_id`, rows of
    `planner.message`. Every session is the same kind of session: it belongs to a
    person, and it also belongs to a plan once one is started from it. A plan
    can have several sessions, so a turn is stored under the session and not under
    the plan.

    Attributes:
        session_id: The id the database generated.
        plan_id: The plan the session belongs to, or None while the
            session is not about a plan.
        plan_name: Not a column. The name of the plan in `plan_id`, which the
            list functions and `planner.get_person_session` join in, so the session
            rail can say which plan a session is about. None for a session with no
            plan, and on a row built any other way.
        person_id: The person the session belongs to. Always set.
        session_name: The title the screen shows. A new session starts as
            `New Session`, Claude names it after the first exchange, and the
            user can rename it.
        is_archived: True after the user archives the session. The turns stay
            stored, and a new user message is rejected while this is true.
        created_at: When the row was inserted.
        cost_usd: Not a column. The list functions and
            `planner.get_person_session` fill it from
            `planner.get_session_token_usage` so the session list can show what each
            session cost. It is 0 on a row built any other way.
    """

    session_id: UUID
    plan_id: UUID | None = None
    plan_name: str | None = None
    person_id: UUID
    session_name: str
    is_archived: bool = False
    created_at: datetime
    cost_usd: Decimal = Decimal(0)


class Plan(BaseModel):
    """One plan as the screen shows it: the plan plus its current schedule and location.

    This is one row of `planner.plans_with_current_pairing`. That view joins the
    `planner.plan` columns to the plan's `current` schedule version, location,
    and pairing, so a plan that was changed after confirmation always shows its
    newest state here. The earlier versions are rows in the database and are
    read through `ShootScheduleLocationEntry`.

    Three fields say where the plan is. Read them together:

    - `plan_status` is the stage: `shoot_schedule` (the user is giving or
      correcting the schedule), `location_scouting` (the schedule is confirmed
      and a location is being picked), `draft_submitted` (location cards are
      ready), `approved`, or `failed`.
    - `shoot_schedule_status` is the step of the current schedule version, which
      matters at the `shoot_schedule` stage: `started` (the row was inserted
      before extraction ran, so a crash still leaves the request),
      `gathering_schedule` (Claude asked a question and a reply is accepted),
      `schedule_collected` (every group is filled, the user has not confirmed),
      then `confirmed`, `rejected` (never confirmed, replaced by a restore), or
      `failed`.
    - `location_search_in_progress` is true while location cards are being
      built, so the screen can show that cards are on the way.

    Attributes:
        plan_id: The id the database generated.
        person_id: The person the plan belongs to.
        created_at: When the plan was inserted.
        user_request: The first request, in the user's words.
        plan_name: A short title. It starts as `Untitled`, the database
            default, and extraction replaces it with the title Claude takes
            from the first message.
        plan_status: The stage, as described above.
        shoot_schedule_id: The current schedule version.
        shoot_schedule_status: The step of the current schedule version.
        shoot_schedule: The current version's schedule, null until extraction
            finishes.
        based_on_shoot_schedule_id: The version the current one replaced when
            the user approved a schedule proposal, or None for the plan's
            first version.
        shoot_schedule_location_id: The current pairing of a schedule version
            and a location.
        shoot_location: The place on the current pairing, or None while
            scouting is still required.
        location_approved_at: When the user approved that place, or None.
        schedule_confirmed_at: When the user confirmed the current schedule
            version, or None.
        follow_up_question: The text of the last assistant turn while the
            schedule is `gathering_schedule`. It is not stored on the row.
            `PlanService` fills it when it returns a plan for one session.
        schedule_follow_ups_asked: How many times Claude asked for a missing
            schedule detail. When `MAX_SHOOT_SCHEDULE_FOLLOW_UPS` is a number,
            asking stops at that count, and `None` keeps asking.
        locality_id: The cached destination locality, set once a geocoder
            result is stored.
        poi_id: The cached landmark, or None when the user named a locality
            and not a landmark.
        failure_reason: Why a `failed` plan stopped.
        schedule_failure_reason: Why the current schedule version failed.
        scouting_failure_reason: Why the card search for the current pairing
            failed.
        location_search_in_progress: True while cards are being built.
        is_archived: True after the user archives the plan. A new user message
            is rejected while it is true.
        is_past: True once the shoot window has ended in the shoot city's
            timezone, or once the shoot day has ended when no end time is
            known. The view computes it on every read, so it is never written;
            a plan with no date or no city is never past. The plans screen
            hides past plans unless "Show past" is on. A past plan is
            read-only, like an archived one: a new user message is rejected.
        photo_display_mode: Which hero photo the screen shows, `city`,
            `location`, `custom` (the picture the person uploaded), or `default`
            (the placeholder, no photo).
        custom_image_updated_at: When the person last uploaded a custom hero
            picture, or None when the plan has none. The view reads it from
            `planner.plan_custom_image`, which keeps the picture's bytes.
        ripple_shots: True when moving or resizing a scheduled shot on the
            Shoot Day chart also shifts the later shots in its row (the same location). False
            (the default for a new plan) makes the screen ask first. It is a
            per-plan setting, so one plan's choice never changes another's.
        description_json: The rich-text editor state of the plan's optional
            description, or None while the plan has none. The screen draws it
            under the hero photo and the PDF prints it on the cover page.
        description_text: The same description as plain text, which Claude
            reads through `get_plan_description`. An empty string when the plan
            has no description.
        description_revision: Goes up by one on every description save. The
            description editor sends back the revision it opened, so a save
            from an out-of-date browser tab is refused instead of replacing a
            newer description.
        place_formatted_address: The full address of the landmark the schedule
            names, read from `caches.poi` by `planner.plans_with_current_pairing`,
            or null when the schedule names no landmark. It lets the Overview
            show the address before a location is approved.
        city_photo_url: The city's hero photo, read from the cached locality
            by `planner.plans_with_current_pairing`. Null while the schedule is
            still being collected.
        place_photo_url: The landmark's, or the approved location's, hero
            photo, read by the same view. Null while the schedule is still
            being collected.
        custom_image_url: The address the browser loads the custom hero
            picture from, or None when the plan has none. It is computed from
            `custom_image_updated_at`.
        sessions: Not a column. `PlanService` fills it from
            `planner.list_plan_sessions`, oldest first, so the screen knows
            which `session_id` to open.
    """

    plan_id: UUID
    person_id: UUID
    created_at: datetime
    user_request: str
    plan_name: str = DEFAULT_PLAN_NAME
    plan_status: PlanStatus
    shoot_schedule_id: UUID
    shoot_schedule_status: ShootScheduleStatus
    shoot_schedule: ShootSchedule | None = None
    based_on_shoot_schedule_id: UUID | None = None
    shoot_schedule_location_id: UUID
    shoot_location: ShootLocation | None = None
    location_approved_at: datetime | None = None
    schedule_confirmed_at: datetime | None = None
    follow_up_question: str | None = None
    schedule_follow_ups_asked: int = 0
    locality_id: str | None = None
    poi_id: str | None = None
    place_formatted_address: str | None = None
    failure_reason: str | None = None
    schedule_failure_reason: str | None = None
    scouting_failure_reason: str | None = None
    location_search_in_progress: bool = False
    is_archived: bool = False
    is_past: bool = False
    photo_display_mode: PhotoDisplayMode = "city"
    custom_image_updated_at: datetime | None = None
    ripple_shots: bool = False
    description_json: dict[str, Any] | None = None
    description_text: str = ""
    description_revision: int = 1
    city_photo_url: str | None = None
    place_photo_url: str | None = None
    sessions: list[Session] = Field(default_factory=list)

    @computed_field
    @property
    def custom_image_url(self) -> str | None:
        """Build the address the hero's `<img>` tag loads, or None without a picture.

        This is the path of `GET /api/plans/{plan_id}/custom-image` with the
        time the picture was stored, in milliseconds, as the `v` value, because
        that route tells the browser to cache the image for a year. A new upload
        changes the time, so the browser fetches the new bytes. The `/api`
        prefix is the one `backend/main.py` mounts every router under.
        """
        if self.custom_image_updated_at is None:
            return None
        image_version_ms = int(self.custom_image_updated_at.timestamp() * 1000)
        return f"/api/plans/{self.plan_id}/custom-image?v={image_version_ms}"


class ChoiceOptionInput(BaseModel):
    """One option Claude passes to the `offer_choices` tool.

    An option does one of two things when the user presses Apply. With a
    `schedule_change`, it saves that change to the shoot schedule at once.
    With a `reply_text`, it sends that sentence as the user's next message.
    Exactly one of the two is set.

    Attributes:
        chip_label: The short name on the chip, such as `Earlier`.
        content: The body of the card, as plain text.
        reply_text: The sentence sent as the user's message when Apply is
            pressed, written in the user's voice. None for a schedule option.
        schedule_change: The schedule fields this option changes, with every
            other field null, and `removes_place_name`, as in
            `propose_schedule_change`. None for an option that only sends a
            sentence.
    """

    chip_label: str = Field(min_length=1, max_length=30)
    content: str = Field(min_length=1, max_length=300)
    reply_text: str | None = Field(default=None, min_length=1, max_length=300)
    schedule_change: ShootScheduleChange | None = None

    @model_validator(mode="after")
    def one_action(self) -> Self:
        """Reject an option that has both actions, or neither.

        The tool call sends this error back so Claude can fix the option.
        """
        has_reply_text = self.reply_text is not None
        has_schedule_change = self.schedule_change is not None
        if has_reply_text == has_schedule_change:
            raise ValueError("Give each option either reply_text or schedule_change, not both and not neither.")
        return self


class ChoiceOfferInput(BaseModel):
    """The arguments of the `offer_choices` tool.

    Attributes:
        title: A small heading above the cards, or None for no heading.
        options: Two to four options to pick from.
    """

    title: str | None = Field(default=None, max_length=80)
    options: list[ChoiceOptionInput] = Field(min_length=2, max_length=4)


class ChoiceOption(BaseModel):
    """One option as stored in a `choice_options` session turn.

    The session draws it as a card with a chip, a body, and an Apply button.
    A schedule option has already been checked and stored as a `proposed`
    schedule version, so Apply approves that `proposed_shoot_schedule_id`
    without another card. A reply option has a `reply_text` that Apply sends
    as a user message.

    Attributes:
        chip_label: The short name on the chip, such as `Earlier`.
        content: The body of the card, as plain text.
        reply_text: The sentence Apply sends, or None for a schedule option.
        proposed_shoot_schedule_id: The proposed schedule version Apply
            approves, or None for a reply option.
    """

    chip_label: str
    content: str
    reply_text: str | None = None
    proposed_shoot_schedule_id: UUID | None = None


class ChoiceOffer(BaseModel):
    """The payload of a `choice_options` session turn.

    Attributes:
        title: A small heading above the cards, or None for no heading.
        options: The options to pick from.
    """

    title: str | None = None
    options: list[ChoiceOption]


class NewSessionScoutOffer(BaseModel):
    """The payload of a `new_session_scout_offer` session turn.

    A session holds one set of location cards, so a new search the user asks for
    in a session that already has cards cannot run there. The session shows a button
    instead. Pressing it opens a new session and runs the search in it, steered by
    the user's words, so the user decides when the new session opens.

    Attributes:
        user_request: What the user asked the new location to be like, in their
            words, such as "a cool architectural location".
    """

    user_request: str


class ShootScheduleProposal(BaseModel):
    """A schedule version Claude proposed in a session, as its proposal card shows it.

    A message in a session never changes a plan's schedule. Claude proposes a
    change with the `propose_schedule_change` tool, and the application stores
    the complete schedule the user would get as a `planner.shoot_schedule` row
    with status `proposed`. The session draws a card from that row. Pressing
    Approve changes the same row to `confirmed` and makes it the plan's current
    version, so the schedule on the card is never copied and the card always
    shows exactly what Approve saved. This model is one row of the view
    `planner.shoot_schedules`, read by `planner.list_shoot_schedule_proposals`.

    Attributes:
        shoot_schedule_id: The id of the proposed schedule version. The session
            message that places the card carries it in its payload as
            `proposed_shoot_schedule_id`.
        proposed_in_session_id: The session the card appears in.
        shoot_schedule: The complete schedule that Approve saves: the schedule
            that was current when Claude proposed, with the change applied.
        locality_id: The cached destination locality of that schedule.
        poi_id: The cached landmark, or None when the schedule names a locality.
        shoot_schedule_status: `proposed` while the card waits for Approve, and
            `confirmed` once the user approved it.
        created_at: When the proposal was stored.
        confirmed_at: When the user approved it, or None.
    """

    shoot_schedule_id: UUID
    proposed_in_session_id: UUID
    shoot_schedule: ShootSchedule
    locality_id: str
    poi_id: str | None = None
    shoot_schedule_status: ShootScheduleStatus
    created_at: datetime
    confirmed_at: datetime | None = None


class ShootScheduleLocationEntry(BaseModel):
    """One pairing of a plan's history, with its schedule and location.

    A row of `planner.shoot_schedule_locations_with_details`. The history list
    shows one entry for each schedule the user confirmed and the place that
    went with it, so the user can bring an earlier version back.

    Attributes:
        shoot_schedule_location_id: The id of the pairing, which a restore names.
        plan_id: The plan the pairing belongs to.
        plan_association: `current` for the version the plan shows now, or
            `previous` for every earlier one.
        location_approved_at: When the user approved the location on this
            pairing, or None when no location was approved.
        stage: The plan stage this pairing belongs to: `approved` when its
            location was approved, `draft_submitted` when it has location cards
            but no approval, and `location_scouting` otherwise. The screen uses
            it to keep showing the last confirmed version while the user edits.
        created_at: When the pairing was inserted.
        shoot_schedule_id: The schedule version of the pairing.
        shoot_schedule_status: That version's own status.
        shoot_schedule: That version's schedule, or None.
        locality_id: The cached destination locality of that version, or None.
        poi_id: The cached landmark of that version, or None.
        schedule_confirmed_at: When the user confirmed that version, or None.
        based_on_shoot_schedule_id: The version it was copied from, or None.
        shoot_location: The place on the pairing, or None while scouting is
            still required for it.
    """

    shoot_schedule_location_id: UUID
    plan_id: UUID
    plan_association: Literal["current", "previous"]
    location_approved_at: datetime | None = None
    stage: Literal["location_scouting", "draft_submitted", "approved"]
    created_at: datetime
    shoot_schedule_id: UUID
    shoot_schedule_status: ShootScheduleStatus
    shoot_schedule: ShootSchedule | None = None
    locality_id: str | None = None
    poi_id: str | None = None
    schedule_confirmed_at: datetime | None = None
    based_on_shoot_schedule_id: UUID | None = None
    shoot_location: ShootLocation | None = None


class StoredMessage(BaseModel):
    """The row `planner.insert_message` returns: the id of the turn it stored.

    The caller built the turn and already holds its content, so the stored
    function does not return the content back.

    Attributes:
        message_id: The id the database generated. Ids only grow, so it is
            also the order of the turns.
    """

    message_id: int


class DeletedPlan(BaseModel):
    """The row `planner.delete_plan` returns: the id of the plan it deleted.

    The plans screen answers a delete with no body, so the stored function
    does not read the plan back before it deletes it.

    Attributes:
        plan_id: The plan that was deleted.
    """

    plan_id: UUID


class SessionMessage(BaseModel):
    """One stored turn from `planner.message`.

    Every session, whether it is about a plan or about nothing yet, stores its
    turns in that one table, so one model reads them all. The
    `session_id` column is not a field here, because the caller already knows
    which session it asked for.

    The session screen reads these rows. `message_id` is generated by the
    database and only grows, so it is also the order of the turns in the
    session. `content` is the string or the list of blocks that was sent to
    Claude. `input_tokens`, `output_tokens`, and `agent_model_id` are set
    together on an assistant turn from one API call, and empty together when
    the turn is not an API call: a user turn, or an assistant sentence the
    application wrote. The model id is kept because Bedrock prices models
    differently, so a token total needs to know which model produced the
    counts. `is_visible_to_user` is false for a turn the application wrote to
    steer Claude, such as a location search request or a tool result. The
    session screen loads only the visible turns. `created_at` is when the turn
    was stored, so the screen can show a time on the bubble.

    `message_kind` tells the session screen how to draw the turn: `text` is an
    ordinary bubble, and each other kind has its own layout.
    `message_payload` holds the structured data that layout needs (for
    `shoot_schedule_confirmed`, the confirmed `ShootSchedule` as JSON, and for
    `shoot_schedule_proposal`, the `proposed_shoot_schedule_id` whose row the
    card reads, for
    `choice_options`, the `ChoiceOffer` as JSON, for `new_session_scout_offer`,
    the `NewSessionScoutOffer` as JSON, and for `gear_proposals`, the
    `gear_proposal_ids` whose rows the gear cards read). Neither
    field is sent to Claude, which receives only `message_role` and
    `content`.
    """

    message_id: int
    message_role: Literal["user", "assistant"]
    content: str | list[dict[str, Any]]
    input_tokens: int | None = None
    output_tokens: int | None = None
    agent_model_id: str | None = None
    is_visible_to_user: bool
    message_kind: MessageKind = "text"
    message_payload: dict[str, Any] | None = None
    created_at: datetime


class TokenUsage(BaseModel):
    """Token totals and USD cost for one session.

    `planner.get_session_token_usage` adds the token columns and the `cost_usd`
    column of the session's rows in `planner.message`. A row with a null model
    id stores null counts and a null cost, so it adds nothing. That is a user
    turn, or an assistant sentence the application wrote. Each row's
    `cost_usd` is calculated by the database from the prices stored on that
    row when the call was saved, so a later price change does not alter an
    old session, and two calls that used different models or price periods
    keep the rate each was billed at. `input_tokens` is the whole prompt
    Claude read: the tokens that were not cached, the tokens written to the
    prompt cache, and the tokens read from it. The three have different
    prices, and `cost_usd` uses each one.
    """

    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class SessionDetail(BaseModel):
    """One session as the session screen shows it, with or without a plan.

    Every route that returns a session returns this one shape: reading a session,
    sending a message, starting a plan, and every button on a card. A session
    that is not about a plan has `plan` set to None and empty plan card lists.
    One shape means the screen never has to ask which kind of session it holds,
    and a session that starts a plan in the middle of a message comes back with
    its plan filled in, in the same reply.

    Attributes:
        session: The stored session row. `session.plan_id` is None
            while the session is not about a plan.
        plan: The plan the session belongs to, or None for a session with no plan.
            `Plan` is the planning row and holds none of the fields below.
        messages: Every turn the person can see, oldest first.
        token_usage: Input tokens, output tokens, and USD cost of the session.
        shoot_schedule_proposals: The schedule changes proposed in this session,
            so the screen can draw each proposal card from the row its session
            message points at. Empty for a session with no plan.
        location_options: This session's visible location cards, without
            rejected cards and without coordinates. Empty for a session with no
            plan.
        gear_proposals: The gear cards shown in this session, so the screen can
            draw each card from the row its session message points at. Empty for
            a plan's session, where gear cannot be saved yet.
    """

    session: Session
    plan: Plan | None = None
    messages: list[SessionMessage]
    token_usage: TokenUsage
    shoot_schedule_proposals: list[ShootScheduleProposal] = Field(default_factory=list)
    location_options: list[LocationOptionCard] = Field(default_factory=list)
    gear_proposals: list[GearProposal] = Field(default_factory=list)
