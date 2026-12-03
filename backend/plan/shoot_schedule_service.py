"""Collect the shoot schedule for one plan, and ask a question when a group is still missing.

The shoot schedule has four groups: subject, place, day, and time.
`ShootScheduleService` fills them from the user's messages while the plan is
at the `shoot_schedule` stage: the plan's first request, and the replies to
follow-up questions. After the schedule is confirmed, a change goes through the
`propose_schedule_change` tool of the plan session, or through the pencils on the
Overview tab (`PlanService.edit_shoot_schedule`). Both call
`apply_schedule_change` here to merge the change and resolve the place and the
day the same way, and both ask `window_has_ended` whether the new window is
already over before they save it.

`collect_shoot_schedule` is the entry point. For one user message it:

1. asks Claude to copy the schedule from the message (`extract_schedule`), which
   sends the sentence through `AgentService.send` with one tool,
   `submit_shoot_schedule`, and validates the arguments as `ShootSchedule`;
2. merges that schedule onto the schedule already stored, so a later message
   only has to state what changed, resolves the place and the shoot date, and
   works out the clock times of a window tied to the sun
   (`apply_schedule_change`). When the person leaves the time to the
   assistant ("you pick"), the window is chosen here and not asked for again;
3. asks Claude for one question when a group is still empty
   (`ask_for_missing_schedule`), in the voice of the personality the plan's
   person picked;
4. returns the plan with the schedule's next status (`shoot_schedule_status`).

It does not save the plan. `PlanService` is the only class that writes a plan's
rows, so one place decides when a row changes. `PlanService` also opens and
reloads the `AgentSession` and passes it in, so the message sequence keeps
counting across the whole session.
"""

from collections.abc import Callable
from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from backend.agent.agent_service import (
    AgentSession,
    AgentService,
    ReplyEffort,
    ToolCallRejected,
    extract_agent_text_from,
)
from backend.base_service import BaseService
from backend.place.place_names import place_names_match
from backend.place.place_resolution_service import (
    PlaceNameIsAmbiguous,
    PlaceResolutionService,
)
from backend.plan.plan_failure_reason import failure_reason_for_follow_up_limit
from backend.plan.shoot_date import resolve_shoot_date
from backend.plan.shoot_window import read_shoot_window
from backend.plan.sun_window import ResolvedSunWindow, resolve_sun_window
from backend.schemas.models import (
    DEFAULT_PLAN_NAME,
    AddressSuggestion,
    ClientClock,
    Plan,
    ResolvedPlace,
    ShootSchedule,
    ShootScheduleSubmission,
    SubmitShootScheduleInput,
    SunWindow,
)
from backend.schemas.sun_models import SunWindowEventKind
from backend.user.agent_archetype_service import (
    AgentArchetypeService,
    build_agent_voice_instruction,
)

# How many times Claude may ask the user for a missing shoot schedule before the
# plan is marked failed. None means there is no limit.
MAX_SHOOT_SCHEDULE_FOLLOW_UPS: int | None = 15

# Both caps hold the model's thinking as well as the reply. At 800 the thinking
# alone filled the schedule call, so all five attempts were cut off before the
# tool call was written and the plan failed.
MAX_EXTRACTION_OUTPUT_TOKENS = 4000
MAX_EXTRACTION_ATTEMPTS = 5
# Copying the date, time, and place out of a message, and writing one question
# about what is missing, need only a short think.
SCHEDULE_REPLY_EFFORT: ReplyEffort = "low"

SUBMIT_SHOOT_SCHEDULE_TOOL_NAME = "submit_shoot_schedule"
MAX_QUESTION_OUTPUT_TOKENS = 2000
# What the person is told when the landmark they named is not on the map but its
# city is, so the plan goes on with the city.
UNFOUND_PLACE_MESSAGE = (
    "I couldn't find {place_name} on the map, so I'm planning around {area_name} "
    "for now. Use Set location on the plan page to pin the exact spot."
)
# How many times the follow-up question is requested before the application
# writes the sentence itself. One retry covers an occasional empty reply.
MAX_QUESTION_ATTEMPTS = 2
QUESTION_NOT_WRITTEN_MESSAGE = "I didn't catch that, try again."
SCHEDULE_ACCEPTED_MESSAGE = "Shoot schedule accepted. Plan the shoot from this schedule."
# The window used when the person leaves the time to the assistant and says
# nothing else about it: from 30 minutes before the golden hour starts to 30
# minutes after it ends. Golden hour is the soft, warm light around sunrise
# and sunset, the usual choice for portraits and landscapes.
DEFAULT_WINDOW_START_OFFSET_MINUTES = -30
DEFAULT_WINDOW_END_OFFSET_MINUTES = 30
# How each sun event reads in the sentence that tells the person which light
# was chosen for them. Each description says what the light does for the photos,
# because that is the reason the person would want it.
CHOSEN_LIGHT_DESCRIPTION_BY_SUN_EVENT = {
    "morning_golden_hour": (
        "the morning golden hour, when the low sun gives skin a warm glow "
        "and long soft shadows, with few people around"
    ),
    "evening_golden_hour": (
        "the evening golden hour, when the low sun gives skin a warm glow "
        "and long soft shadows instead of harsh midday ones"
    ),
    "morning_blue_hour": (
        "the morning blue hour, when the sky turns a calm deep blue "
        "and the city is quiet and still lit"
    ),
    "evening_blue_hour": (
        "the evening blue hour, when the sky turns a deep blue "
        "and street lights and windows glow against it"
    ),
}
# The sun event that fits a kind of hour in a part of the day.
SUN_EVENT_BY_KIND_OF_HOUR_AND_PART_OF_DAY: dict[tuple[str, str], SunWindowEventKind] = {
    ("golden_hour", "morning"): "morning_golden_hour",
    ("golden_hour", "evening"): "evening_golden_hour",
    ("blue_hour", "morning"): "morning_blue_hour",
    ("blue_hour", "evening"): "evening_blue_hour",
}
CHOSEN_TIME_MESSAGE = (
    "You left the time to me, so I chose {light_description}. The confirmation "
    "card shows the clock times, and you can change them before you confirm."
)
ASK_FOR_MISSING_SCHEDULE_SYSTEM_PROMPT = """Write one question that asks the user for the missing shoot schedule named in the latest tool result.
Ask only for those items. Do not ask for a schedule detail that is not named there.
The tool result also lists the schedule already recorded. Do not ask the user to repeat or confirm a recorded value.
When a missing item is partly recorded, ask only for the part that is not there.
For example, when window_start_local is recorded and time is still missing, ask when the shoot should end or how long it should run.
The time group needs a start and an end clock time, or a sun_window. When a sun_window with a specific event is recorded, time is not missing: its clock times are worked out from the sun once the place and the day are known, so do not ask for them. The exception is a sun_window with end_offset_from clock_time and no window_end_local: ask only when the shoot should end.
When the missing time is explained as a sun window with no morning or evening, ask only whether they mean the morning or the evening one. The offsets and the shoot length are already recorded, so do not ask for hours or for how long the shoot should be.
When time is missing and only a word such as time_of_day is recorded, ask for the hours the shoot should start and end, or whether the shoot should follow the sun, such as from 30 minutes before evening golden hour to 30 minutes after it. Mention the recorded word in the question so the user knows why you are asking.
When the day is missing because the user named a day of the month on a weekday it does not fall on, such as "Sunday the 21st" in a month where the 21st is a Saturday, say so and ask which day they mean. Work the weekdays out from the current date and time you were given. Never say you cannot see the date.
Do not plan the shoot. Reply with the question only.
{agent_voice_instruction}
"""

# What each `ShootSchedule` field means and how to fill it. The first-schedule
# extraction and the `propose_schedule_change` tool of the plan session both show
# this to Claude, so a field means the same thing in both.
SHOOT_SCHEDULE_FIELD_GUIDE = """subject is what they want to photograph.
place_name is a specific spot they named, such as a bridge, a park, a building, or a street.
When they name a spot inside a park or a natural area and name no city or town, such as "the Paradise trailhead in Mount Rainier National Park, Washington", keep that area in place_name after a comma: "Paradise trailhead, Mount Rainier National Park". With no town, the map would otherwise take a spot with the same name anywhere in the state. When they also name a city or town, such as "Bethesda Fountain in Central Park, New York", leave the park out of place_name: the city already narrows the search, and the map does not find a spot named together with its city park.
neighborhood is a named area they named inside a borough or a city, such as DUMBO or Shoreditch.
sublocality is a borough or district they named inside a city, such as Brooklyn or Manhattan.
locality is the city or town they named, such as New York or Lisbon. Put a borough in sublocality, not in locality.
administrative_area_level_1 is the state or province they named. country is the country they named.
shoot_date is a calendar day they named: a date, or a holiday or event such as Christmas or New Year's Eve. Give it as YYYY-MM-DD.
For a holiday, work the date out from the current date and time you were given. Use its next occurrence on or after today, in that occurrence's year.
When they name a day of the month with no month, such as "the 21st", the month is the current one when they say "this month" and the next one when they say "next month". Work it out from the current date and time you were given and give shoot_date as YYYY-MM-DD. When they also named a weekday and that date is not on that weekday, leave shoot_date and relative_day null, so the user is asked which day they mean. With no month named at all, leave shoot_date null.
relative_day is set when they named a day by a count or a weekday, with no date and no holiday. Fill one shape. Do not turn it into shoot_date.
offset_days is a count of days from today: today is 0, tomorrow is 1, in two days is 2. Leave weekday and occurrence null.
weekday and occurrence are set when they named a weekday.
weekday is monday, tuesday, wednesday, thursday, friday, saturday, or sunday.
occurrence is this or next. this is the coming weekday, including today.
next is the weekday after this one. Leave offset_days null.
Leave shoot_date and relative_day null when they did not name a day.
window_start_local and window_end_local are clock times they stated, as HH:MM:SS, with no timezone.
When they give a start time and a length, such as "from 2pm for three hours", set window_end_local to the start plus that length.
time_of_day is morning, afternoon, golden_hour, sunset, or night only when they used that kind of word. Do not turn that word into window_start_local or window_end_local.
sun_window is set when they tie the start of the shoot to one sun event instead of a clock time. Leave window_start_local null then: it is worked out from the sun once the place and the day are known. When they tie the end to the sun event too, or give a length, leave window_end_local null as well. When they give the end as a clock time, such as "finish by 9am", set window_end_local to it and set end_offset_from to clock_time.
sun_event is morning_golden_hour, evening_golden_hour, morning_blue_hour, evening_blue_hour, sunrise, sunset, golden_hour, or blue_hour.
start_offset_minutes is the minutes from the start of that event to the shoot start: negative is before it, 0 is at its start.
end_offset_minutes is the minutes from the point end_offset_from names to the shoot end. From event_end, positive is after the event and 0 is at its end. Sunrise and sunset are moments, so the start offset and an event_end offset both count from that moment. A plain sunrise or sunset shoot, with no offsets and no length, is sunrise or sunset with 0, 0, and event_end: the application widens it to the light around the moment, from morning blue hour to the end of morning golden hour, or from evening golden hour to the end of evening blue hour.
end_offset_from says which point end_offset_minutes is counted from. Use event_end when they tie the end to the sun event, such as "end 30 min after golden hour". Use shoot_start when they give the end as a length, such as "for 2 hours" or "finish 2 hours later": end_offset_minutes is then the length of the shoot, and you never work out when the event ends. Use clock_time when they give the end as a clock time: end_offset_minutes is then 0 and the end itself goes in window_end_local.
For example, "30 min before evening golden hour, end 30 min after" is evening_golden_hour with start_offset_minutes -30, end_offset_minutes 30, and end_offset_from event_end. "During golden hour tonight" is evening_golden_hour with 0, 0, and event_end. "An hour around sunset" is sunset with -30, 30, and event_end. "A sunrise shoot" and "sunrise to golden hour" are sunrise with 0, 0, and event_end. "Start 30 min before evening golden hour and shoot for 2 hours" is evening_golden_hour with start_offset_minutes -30, end_offset_minutes 120, and end_offset_from shoot_start. "30 min before morning golden hour, finished by 9am" is morning_golden_hour with start_offset_minutes -30, end_offset_minutes 0, end_offset_from clock_time, and window_end_local 09:00:00.
When they say golden hour or blue hour without saying morning or evening, and nothing else in the sentence says which, send golden_hour or blue_hour as the sun_event, with the offsets and end_offset_from they gave. Never pick morning or evening for them: the user is asked which one they mean.
A sun_window follows one sun event only. When they tie the start to one event and the end to another, such as "from golden hour until 30 minutes after sunset", do not mix the events: follow the start event, and give the end as a length (end_offset_from shoot_start) or as a clock time. When you reply to the person, say that a window follows one sun event, so the end is a length or a clock time they should check.
Do not guess a place, a date, or a time. A holiday's date, worked out from the current date, is not a guess.
"""

SHOOT_SCHEDULE_SYSTEM_PROMPT = (
    """Extract shoot schedule from the user's sentence by calling submit_shoot_schedule.
Copy only what the sentence states. Leave every other field null.
person_left_time_to_assistant is true when the person says you should choose the time, such as "you pick", "whatever is prettiest", or "I don't mind". It is false when they give a time, ask a question about the time, or do not mention it. When it is true, leave every time field null: the application picks the window, and you never work out a time yourself.
"""
    + SHOOT_SCHEDULE_FIELD_GUIDE
)

RECORDED_SCHEDULE_PROMPT = """The shoot schedule recorded so far is {recorded_schedule_json}.
When the sentence changes a recorded value, send the new value. Work out a relative change from the recorded value.
For example, when window_start_local is 16:00:00 and window_end_local is 18:00:00, "move it an hour later" sets window_start_local to 17:00:00 and window_end_local to 19:00:00. "Make it a day earlier" moves shoot_date back one day.
Send only the fields the sentence changes or adds. Leave every other field null, so the recorded values stay.
When the recorded sun_window has sun_event golden_hour or blue_hour and the sentence says morning or evening, send the whole sun_window again: the specific sun_event, such as evening_golden_hour, with the recorded start_offset_minutes, end_offset_minutes, and end_offset_from. A sun_window replaces the recorded one as a whole, so leaving an offset out would lose it.
"""


class ExtractedShootSchedule(BaseModel):
    """The schedule from one accepted `submit_shoot_schedule` call.

    `tool_use_id` is the id the next user turn must answer. The Messages API
    rejects the next request when that id has no `tool_result`. The caller
    writes the result after it knows whether the schedule is complete enough
    to plan.

    Attributes:
        shoot_schedule: The validated schedule. Unstated fields are null.
        tool_use_id: The id on the accepted tool block.
        plan_name: The title from the first message, or None when this
            call was not asked for one.
        person_left_time_to_assistant: True when the person said the
            assistant should choose the time. It is not part of the schedule,
            so it is kept here and not stored with the plan.
    """

    shoot_schedule: ShootSchedule
    tool_use_id: str
    plan_name: str | None = None
    person_left_time_to_assistant: bool = False


class ChosenPlace(BaseModel):
    """The place a plan points at after one message.

    Attributes:
        locality_id: The cached locality, or None when no place is stored.
        poi_id: The cached landmark, or None.
        timezone_name: The locality's IANA timezone, or None when no locality
            is stored or the day does not need one.
        shoot_schedule: The schedule with the stored place levels applied.
        ambiguous_place_descriptions: The places the named place could be,
            such as "Belém, Pará, Brazil" and "Belém, Lisbon, Portugal", when
            the lookup could not tell which one the user means. Empty
            otherwise.
        unfound_place_name: The landmark that was not found when the plan went
            on with its city instead, or None. The schedule no longer names it.
    """

    locality_id: str | None
    poi_id: str | None
    timezone_name: str | None
    shoot_schedule: ShootSchedule
    ambiguous_place_descriptions: list[str] = []
    unfound_place_name: str | None = None


class AppliedScheduleChange(BaseModel):
    """A schedule after a change was merged on, with its place, day, and sun window resolved.

    Both `collect_shoot_schedule` and the plan session's `propose_schedule_change`
    tool need the same steps after Claude states a change: merge it onto the
    stored schedule, look the place up, turn a named day into a date, and turn
    a window tied to the sun into clock times. This is what those steps
    produce, so the two callers do not each repeat them.

    Attributes:
        shoot_schedule: The merged schedule, with the stored place levels, the
            resolved date, and the clock times worked out from its sun window.
        locality_id: The cached locality, or None when no place is stored.
        poi_id: The cached landmark, or None.
        missing_schedule_groups: The groups still empty. Empty means the
            schedule is complete.
        named_place_was_not_found: True when the schedule names a place and the
            geocoder returned no match for it.
        ambiguous_place_descriptions: The places the named place could be,
            when the lookup found several different places that rank about
            the same. Empty otherwise. The caller asks the user to choose.
        unfound_place_name: The landmark that was not found when the schedule
            went on with its city instead, or None. The caller tells the user.
        chose_default_window: True when the person left the time to the
            assistant and this change set the default sun window. The caller
            tells the user which light was chosen.
        sun_window_unavailable_reason: Why the sun event the person asked to
            follow does not happen on the shoot date (the midnight sun, the
            polar night), or None. The window was cleared, so the caller tells
            the assistant the reason and the question explains it.
    """

    shoot_schedule: ShootSchedule
    locality_id: str | None
    poi_id: str | None
    missing_schedule_groups: list[str]
    named_place_was_not_found: bool
    ambiguous_place_descriptions: list[str] = []
    unfound_place_name: str | None = None
    chose_default_window: bool = False
    sun_window_unavailable_reason: str | None = None


class ShootScheduleRejected(ToolCallRejected):
    """Raised when Claude does not return a valid `ShootSchedule` within `MAX_EXTRACTION_ATTEMPTS`.

    `PlanService` stores this as a failed plan. The message is the
    validation error or the reason the tool was missing, so the row says
    what the model returned.
    """


def _most_specific_area_name_of(*, shoot_schedule: ShootSchedule) -> str:
    """Return the narrowest area the schedule names, such as "Dayton", to say what the plan goes on with.

    Used in the sentence that tells the person their landmark was not found.
    The city is the usual answer. A neighborhood or borough is used when the
    person named one, because that is the area they asked for.

    Args:
        shoot_schedule: The schedule after the landmark was dropped.

    Returns:
        The neighborhood, else the borough, else the city, else an empty string.
    """
    return (
        shoot_schedule.neighborhood
        or shoot_schedule.sublocality
        or shoot_schedule.locality
        or ""
    )


def _build_chosen_time_message(*, shoot_schedule: ShootSchedule) -> str:
    """Build the sentence that tells the person which light the assistant chose for them.

    The person did not name a time, so they could not know what was picked.
    The sentence names the light in plain words and says where the clock times
    show, so the person can change them before they confirm.

    Args:
        shoot_schedule: The schedule whose `sun_window` was just chosen.

    Returns:
        The visible assistant sentence.
    """
    assert shoot_schedule.sun_window is not None
    light_description = CHOSEN_LIGHT_DESCRIPTION_BY_SUN_EVENT[shoot_schedule.sun_window.sun_event]
    return CHOSEN_TIME_MESSAGE.format(light_description=light_description)


def _time_can_be_left_to_the_assistant(*, shoot_schedule: ShootSchedule) -> bool:
    """Say whether the assistant may choose the window for a schedule whose time is not known.

    The assistant chooses only when the person has given no clock time and no
    specific sun event. A stored start time with no end means the person
    wants that start, and a window chosen here would replace it. A sun window
    for a specific event with no end is a start the person asked for too. A
    window that says only "golden hour" (no morning or evening) is open, so
    the assistant picks the missing part.

    Args:
        shoot_schedule: The schedule after the latest message was merged on.

    Returns:
        True when the time is missing and nothing the person said would be replaced.
    """
    if shoot_schedule.time_is_known:
        return False
    person_gave_a_clock_time = (
        shoot_schedule.window_start_local is not None
        or shoot_schedule.window_end_local is not None
    )
    if person_gave_a_clock_time:
        return False
    return (
        shoot_schedule.sun_window is None
        or shoot_schedule.sun_window.leaves_morning_or_evening_open
    )


def _build_window_chosen_for_the_person(*, shoot_schedule: ShootSchedule) -> SunWindow:
    """Build the sun window the assistant picks when the person leaves the time to it.

    A person who said "morning" earlier gets the morning light, and anyone
    else gets the evening light. When the person already said "golden hour" or
    "blue hour" with no morning or evening, the window keeps the offsets they
    gave and only the missing morning or evening is chosen. Otherwise the
    window runs from `DEFAULT_WINDOW_START_OFFSET_MINUTES` to
    `DEFAULT_WINDOW_END_OFFSET_MINUTES` around the golden hour.

    Args:
        shoot_schedule: The schedule that passed
            `_time_can_be_left_to_the_assistant`.

    Returns:
        The window to store. `resolve_sun_window` turns it into clock times
        once the place and the day are known.
    """
    part_of_day = "morning" if shoot_schedule.time_of_day == "morning" else "evening"
    open_sun_window = shoot_schedule.sun_window
    if open_sun_window is None:
        return SunWindow(
            sun_event=SUN_EVENT_BY_KIND_OF_HOUR_AND_PART_OF_DAY[("golden_hour", part_of_day)],
            start_offset_minutes=DEFAULT_WINDOW_START_OFFSET_MINUTES,
            end_offset_minutes=DEFAULT_WINDOW_END_OFFSET_MINUTES,
            end_offset_from="event_end",
        )
    kind_of_hour = "blue_hour" if open_sun_window.sun_event == "blue_hour" else "golden_hour"
    chosen_sun_event = SUN_EVENT_BY_KIND_OF_HOUR_AND_PART_OF_DAY[(kind_of_hour, part_of_day)]
    return open_sun_window.model_copy(update={"sun_event": chosen_sun_event})


def _states_a_different_value(
    *, stored_value: str | None, extracted_value: str | None
) -> bool:
    """Say whether a change names a place level that differs from the stored one.

    Both values must be set: a change that leaves the level null keeps the
    stored value, and a stored null has nothing to replace. Case and accents
    are ignored (`place_names_match`), because Claude copies the user's
    spelling: "Belem" after a stored "Belém" is the same area.

    Args:
        stored_value: The value stored so far, or None.
        extracted_value: The value the latest message states, or None.

    Returns:
        True when both are set and they differ.
    """
    if stored_value is None or extracted_value is None:
        return False
    return not place_names_match(
        first_place_name=stored_value, second_place_name=extracted_value
    )


def _without_place_details_inside_a_replaced_area(
    *, stored_schedule: ShootSchedule, extracted_schedule: ShootSchedule
) -> ShootSchedule:
    """Drop the stored place levels that sit inside an area the change replaces.

    `ShootSchedule.merge` keeps a stored value wherever the change is null, so
    a change that only says `locality: Boston` would keep the landmark, the
    borough, and the state of the old city. The place lookup would then
    search Boston for that landmark and fail. So the levels inside a replaced
    area are dropped, checked from the widest area to the narrowest:

    - A new locality drops the landmark, the neighborhood, the sublocality,
      the state, and the country, because all of them belonged to the old city.
    - A new sublocality, such as Queens instead of Brooklyn, drops the
      landmark and the neighborhood. The city stays.
    - A new neighborhood drops the landmark.

    A change that names the same area again, or that names no area, keeps
    everything. A level the change states itself is not lost, because the
    merge writes it back afterwards.

    Args:
        stored_schedule: The schedule stored so far.
        extracted_schedule: The fields the latest message changes or adds.

    Returns:
        The stored schedule, with the levels inside a replaced area cleared.
    """
    locality_changed = _states_a_different_value(
        stored_value=stored_schedule.locality,
        extracted_value=extracted_schedule.locality,
    )
    if locality_changed:
        return stored_schedule.model_copy(
            update={
                "place_name": None,
                "neighborhood": None,
                "sublocality": None,
                "administrative_area_level_1": None,
                "country": None,
            }
        )
    sublocality_changed = _states_a_different_value(
        stored_value=stored_schedule.sublocality,
        extracted_value=extracted_schedule.sublocality,
    )
    if sublocality_changed:
        return stored_schedule.model_copy(
            update={"place_name": None, "neighborhood": None}
        )
    neighborhood_changed = _states_a_different_value(
        stored_value=stored_schedule.neighborhood,
        extracted_value=extracted_schedule.neighborhood,
    )
    if neighborhood_changed:
        return stored_schedule.model_copy(update={"place_name": None})
    return stored_schedule


def _without_the_landmark_and_its_area(*, stored_schedule: ShootSchedule) -> ShootSchedule:
    """Drop the stored landmark, and the neighborhood and borough it was found in.

    A schedule change with `removes_place_name` asks for other places than
    the landmark. The landmark lookup also stored the landmark's own
    neighborhood and borough, such as Coconut Grove for Vizcaya, so keeping
    them would search only around the landmark the user moved away from. The
    city stays. A neighborhood or borough the change states is written back
    by the merge that follows.

    Args:
        stored_schedule: The schedule stored so far.

    Returns:
        The stored schedule with `place_name`, `neighborhood`, and
        `sublocality` cleared.
    """
    return stored_schedule.model_copy(
        update={"place_name": None, "neighborhood": None, "sublocality": None}
    )


class ShootScheduleCollectionFailed(Exception):
    """Raised when a step of `collect_shoot_schedule` fails, carrying the schedule gathered so far.

    `ShootScheduleService` does not save the plan, so without this exception the
    schedule merged and resolved before the failure would be lost.
    `PlanService` stores `plan` as `failed`, then raises `original_error`
    again, so the caller sees the error that actually happened.

    Attributes:
        plan: The plan with every schedule value merged and resolved before the failure.
        original_error: The exception the step raised.
    """

    def __init__(self, *, plan: Plan, original_error: Exception) -> None:
        """Keep the partly collected plan and the error that stopped collection.

        Args:
            plan: The plan with the schedule gathered before the failure.
            original_error: The exception the step raised.
        """
        self.plan = plan
        self.original_error = original_error
        super().__init__(str(original_error))


class ShootScheduleService(BaseService):
    """Collect the shoot schedule, resolve the place, and ask for missing groups.

    `collect_shoot_schedule` is the call `PlanService` makes for each user
    message. Extraction and the follow-up question are model calls through
    `AgentService`. The place lookup is the other collaborator passed in, and
    `AgentArchetypeService` supplies the voice of the follow-up question.
    The returned plan's `shoot_schedule_status` is `gathering_schedule` when a
    group is still empty, `schedule_collected` when every group is filled, or
    `failed` (together with the plan's `failed` stage) when the follow-up limit
    is used up. `PlanService` saves it.
    """

    def __init__(
        self,
        *,
        agent_service: AgentService,
        place_resolution_service: PlaceResolutionService,
        agent_archetype_service: AgentArchetypeService,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Store the collaborators used while a message is turned into a schedule.

        Nothing is contacted here. `extract_schedule` and `ask_for_missing_schedule`
        call `send`, which mints the Bedrock token for that call. The place
        resolver and `resolve_shoot_date` run only from `collect_shoot_schedule`,
        after the model has copied the schedule from the latest message. `clock`
        supplies the instant `resolve_shoot_date` uses, so a test can pin the
        date.

        Args:
            agent_service: Sends each model call and appends the tool result.
            place_resolution_service: Resolves a locality, an area, or a
                landmark into a cached place, and reads the stored locality
                timezone.
            agent_archetype_service: Reads the personality the plan's person
                picked, so the follow-up question speaks in their voice.
            clock: Returns the current instant. When omitted, the clock is
                UTC now.
        """
        self._agent_service = agent_service
        self._place_resolution_service = place_resolution_service
        self._agent_archetype_service = agent_archetype_service
        super().__init__(clock=clock)

    def collect_shoot_schedule(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        user_message: str | None,
        client_clock: ClientClock | None = None,
    ) -> Plan:
        """Merge the latest user message into the plan's stored shoot schedule.

        `PlanService.create_plan` calls this with the first request, and each
        later message at the `shoot_schedule` stage calls it again. One call
        reads the schedule details from the
        latest message only and merges them onto `plan.shoot_schedule`, the
        running schedule for the whole session. In order, it:

        1. Has Claude copy `ShootSchedule` out of the message
           (`extract_schedule`). The stored schedule is passed along, so Claude
           can work out a relative change such as "an hour later" and send back
           only the fields that changed. While the plan is still `Untitled`,
           that call also returns a title.
        2. Merges that schedule onto the stored schedule, looks the place up
           when this message names one (and keeps the place already on the plan
           otherwise), and resolves the date in the destination city's
           timezone (`apply_schedule_change`). When a named landmark is not
           on the map but its city is, the plan goes on with the city and the
           person is told in a visible sentence (`UNFOUND_PLACE_MESSAGE`),
           because asking for the same landmark again would repeat until the
           follow-up limit and fail the plan. When the person left the time to
           the assistant, a sun window is chosen for them and a visible
           sentence says which light was chosen (`CHOSEN_TIME_MESSAGE`),
           because asking for the time again would repeat the same question.
        3. Answers Claude's `tool_use` with a `tool_result`. The API rejects
           the next request without it. The text says to plan, or lists the
           groups still empty so the next call asks about only those. The
           visible sentences of step 2 are stored after it, because the
           `tool_result` must follow the `tool_use` directly.
        4. Asks one question when a group is missing and returns the plan with
           the schedule `gathering_schedule`. When
           `MAX_SHOOT_SCHEDULE_FOLLOW_UPS` has been reached it returns the plan
           as `failed`, with the schedule `failed`, instead. When every group
           is filled it returns the schedule as `schedule_collected`, and
           location cards wait for the user to confirm the schedule. The plan
           stage stays `shoot_schedule` in all of these cases except `failed`.

        Nothing is saved here. `PlanService` saves the returned plan, so the
        stored schedule status never says `gathering_schedule` before Claude's
        question is stored. The plan passed in is not changed.

        Args:
            plan: The stored plan, including the schedule from earlier messages.
            session: The plan's Claude message list.
            user_message: The request or the reply in the user's words. None
                when the user's words are already the last user turn in `session`,
                as when a plan is started from a general session and the person's
                request was stored before the plan existed. Nothing is appended
                then, so the sentence is not stored twice.
            client_clock: The visitor's current time and timezone, which
                Claude uses to turn a named day into a date. When None, the
                service clock in UTC is used.

        Returns:
            The plan to save. `follow_up_question` is set when the schedule
            status is `gathering_schedule`.

        Raises:
            ShootScheduleCollectionFailed: Extraction, resolution, or the
                question call raised. The original error is on the exception.
        """
        try:
            plan_needs_a_name = plan.plan_name == DEFAULT_PLAN_NAME
            extracted_shoot_schedule = self.extract_schedule(
                session=session,
                user_request=user_message,
                request_plan_name=plan_needs_a_name,
                client_clock=client_clock,
                recorded_schedule=plan.shoot_schedule,
            )
            plan = plan.model_copy()
            if plan_needs_a_name and extracted_shoot_schedule.plan_name is not None:
                plan.plan_name = extracted_shoot_schedule.plan_name
            applied_change = self.apply_schedule_change(
                stored_schedule=plan.shoot_schedule,
                stored_locality_id=plan.locality_id,
                stored_poi_id=plan.poi_id,
                extracted_schedule=extracted_shoot_schedule.shoot_schedule,
                falls_back_to_locality=True,
                person_left_time_to_assistant=extracted_shoot_schedule.person_left_time_to_assistant,
            )
            plan.locality_id = applied_change.locality_id
            plan.poi_id = applied_change.poi_id
            plan.shoot_schedule = applied_change.shoot_schedule
            missing_schedule_groups = applied_change.missing_schedule_groups
            schedule_result_text = _submit_shoot_schedule_tool_result_text(
                shoot_schedule=applied_change.shoot_schedule,
                missing_schedule_groups=missing_schedule_groups,
                named_place_was_not_found=applied_change.named_place_was_not_found,
                ambiguous_place_descriptions=applied_change.ambiguous_place_descriptions,
                unfound_place_name=applied_change.unfound_place_name,
                sun_window_unavailable_reason=applied_change.sun_window_unavailable_reason,
            )
            self._agent_service.append_tool_result(
                session=session,
                tool_use_id=extracted_shoot_schedule.tool_use_id,
                text=schedule_result_text,
            )
            if applied_change.unfound_place_name is not None:
                self._agent_service.append_message(
                    session=session,
                    role="assistant",
                    is_visible_to_user=True,
                    content=UNFOUND_PLACE_MESSAGE.format(
                        place_name=applied_change.unfound_place_name,
                        area_name=_most_specific_area_name_of(
                            shoot_schedule=applied_change.shoot_schedule
                        ),
                    ),
                )
            if applied_change.chose_default_window:
                self._agent_service.append_message(
                    session=session,
                    role="assistant",
                    is_visible_to_user=True,
                    content=_build_chosen_time_message(
                        shoot_schedule=applied_change.shoot_schedule
                    ),
                )
            return self._ask_or_finish_collection(
                plan=plan,
                session=session,
                missing_schedule_groups=missing_schedule_groups,
                schedule_result_text=schedule_result_text,
                client_clock=client_clock,
            )
        except Exception as step_error:
            raise ShootScheduleCollectionFailed(
                plan=plan, original_error=step_error
            ) from step_error

    def collect_picked_location(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        picked_address: AddressSuggestion,
    ) -> Plan:
        """Store a place the person picked by hand on a schedule that is still being collected.

        The geocoder cannot find every place a person names: a park may not be
        in its data, or its record may have no city, and a place without a city
        cannot be stored. When that happens `collect_shoot_schedule` leaves the
        place group empty and asks again, which would repeat forever.
        This method lets the person pick a suggestion instead. It stores that
        suggestion as the place without a name search
        (`apply_schedule_change` with `picked_address`), adds the person's
        choice to the session as a user turn so Claude reads it when the session is
        replayed, and then decides what is next the same way
        `collect_shoot_schedule` does: ask about the groups still empty, or
        mark the schedule collected. No model call extracts anything, because
        the picked suggestion already holds every place field.

        Nothing is saved here. `PlanService` saves the returned plan. The plan
        passed in is not changed.

        Args:
            plan: The stored plan, whose schedule is still being collected.
            session: The plan's Claude message list. It ends in Claude's question
                or in the person's last words, never in an unanswered tool call.
            picked_address: The suggestion the person picked.

        Returns:
            The plan to save, with the place stored and the schedule status
            `gathering_schedule`, `schedule_collected`, or `failed`.

        Raises:
            ShootScheduleCollectionFailed: Resolution or the question call
                raised. The original error is on the exception.
        """
        try:
            plan = plan.model_copy()
            applied_change = self.apply_schedule_change(
                stored_schedule=plan.shoot_schedule,
                stored_locality_id=plan.locality_id,
                stored_poi_id=plan.poi_id,
                extracted_schedule=picked_address.build_schedule_place_fields(),
                picked_address=picked_address,
            )
            plan.locality_id = applied_change.locality_id
            plan.poi_id = applied_change.poi_id
            plan.shoot_schedule = applied_change.shoot_schedule
            missing_schedule_groups = applied_change.missing_schedule_groups
            self._agent_service.append_message(
                session=session,
                role="user",
                is_visible_to_user=True,
                content=f"The location is {picked_address.formatted_address}.",
            )
            return self._ask_or_finish_collection(
                plan=plan,
                session=session,
                missing_schedule_groups=missing_schedule_groups,
                schedule_result_text=_submit_shoot_schedule_tool_result_text(
                    shoot_schedule=applied_change.shoot_schedule,
                    missing_schedule_groups=missing_schedule_groups,
                    named_place_was_not_found=False,
                    ambiguous_place_descriptions=[],
                    sun_window_unavailable_reason=applied_change.sun_window_unavailable_reason,
                ),
                client_clock=None,
            )
        except Exception as step_error:
            raise ShootScheduleCollectionFailed(
                plan=plan, original_error=step_error
            ) from step_error

    def _ask_or_finish_collection(
        self,
        *,
        plan: Plan,
        session: AgentSession,
        missing_schedule_groups: list[str],
        schedule_result_text: str,
        client_clock: ClientClock | None,
    ) -> Plan:
        """Decide the schedule's next status once the latest answer is merged, and ask when a group is empty.

        Both `collect_shoot_schedule` and `collect_picked_location` end here,
        so the follow-up limit and the question are one rule. With no group
        missing, the schedule is `schedule_collected`. With a group missing,
        Claude is asked one question (`ask_for_missing_schedule`) and the
        schedule stays `gathering_schedule`. When
        `MAX_SHOOT_SCHEDULE_FOLLOW_UPS` questions were already asked, the plan
        is `failed` instead, so a person who never answers is not asked forever.

        The question call must follow a user turn that names the missing
        groups. Only the `tool_result` of `submit_shoot_schedule` already does.
        When the session ends on anything else, `schedule_result_text` is
        stored first as a hidden user turn: after a visible sentence the
        application wrote (a landmark that was not found, a time it chose) the
        session ends on an assistant turn, and the model rejects that request
        ("does not support assistant message prefill"), which failed every plan
        whose landmark was not on the map. After a place the person picked, the
        last turn is the person's choice, which names no group.

        Args:
            plan: The plan copy with the merged schedule and place.
            session: The plan's Claude message list.
            missing_schedule_groups: The groups still empty.
            schedule_result_text: The text that names the missing groups and
                the schedule stored so far
                (`_submit_shoot_schedule_tool_result_text`).
            client_clock: The visitor's time and timezone, or None to state the
                service clock in UTC. The question call needs the date to
                explain a day the user named wrongly.

        Returns:
            The same plan, with its statuses and `follow_up_question` set.
        """
        if not missing_schedule_groups:
            plan.shoot_schedule_status = "schedule_collected"
            return plan
        follow_up_limit_is_reached = (
            MAX_SHOOT_SCHEDULE_FOLLOW_UPS is not None
            and plan.schedule_follow_ups_asked >= MAX_SHOOT_SCHEDULE_FOLLOW_UPS
        )
        if follow_up_limit_is_reached:
            follow_up_limit_reason = failure_reason_for_follow_up_limit(
                follow_up_limit=MAX_SHOOT_SCHEDULE_FOLLOW_UPS,
                missing_schedule_groups=missing_schedule_groups,
            )
            plan.plan_status = "failed"
            plan.shoot_schedule_status = "failed"
            plan.failure_reason = follow_up_limit_reason
            plan.schedule_failure_reason = follow_up_limit_reason
            return plan
        if not _session_ends_on_a_schedule_tool_result(session=session):
            self._agent_service.append_message(
                session=session,
                role="user",
                is_visible_to_user=False,
                content=schedule_result_text,
            )
        question_text = self.ask_for_missing_schedule(
            session=session, person_id=plan.person_id, client_clock=client_clock
        )
        plan.shoot_schedule_status = "gathering_schedule"
        plan.schedule_follow_ups_asked += 1
        plan.follow_up_question = question_text
        return plan

    def apply_schedule_change(
        self,
        *,
        stored_schedule: ShootSchedule | None,
        stored_locality_id: str | None,
        stored_poi_id: str | None,
        extracted_schedule: ShootSchedule,
        removes_place_name: bool = False,
        picked_address: AddressSuggestion | None = None,
        falls_back_to_locality: bool = False,
        person_left_time_to_assistant: bool = False,
    ) -> AppliedScheduleChange:
        """Merge a stated change onto a stored schedule and resolve its place, day, and sun window.

        Claude states only the fields a message changes or adds, and every
        other field is null. In order, this method:

        1. Merges the change onto the stored schedule (`ShootSchedule.merge`),
           so a null field keeps the stored value. When the change names a
           different area, the stored levels inside the old area are dropped
           first (`_without_place_details_inside_a_replaced_area`). Otherwise
           a change from Miami to Boston would still carry "Vizcaya" and look
           for it in Boston. When `removes_place_name` is set and a landmark
           is stored, the landmark and its neighborhood and borough are
           dropped too (`_without_the_landmark_and_its_area`), because a null
           `place_name` alone would keep the landmark. A `picked_address`
           drops them as well, whether or not a landmark is stored, because
           the person chose a whole new place. Without that, an address that
           has no neighborhood would keep the neighborhood of the place it
           replaced, such as DUMBO on an address in Midtown.
        2. Chooses the shoot window when the person left the time to the
           assistant, the time is still missing, and no clock time of theirs
           would be replaced (`_time_can_be_left_to_the_assistant`). The
           window is a sun window around the golden hour
           (`_build_window_chosen_for_the_person`). Asking "what time?" again
           cannot help a person who has just said "you pick".
        3. Looks the place up when the change names one, or names only a
           state or a country, and keeps the place already stored otherwise.
           A state or a country alone counts because it is how the user
           answers "which Belém do you mean?". A `picked_address` is stored
           as the answer without a name search. A dropped landmark is not
           kept: the stored city stays and the landmark id becomes None. When
           the name fits several different places, nothing is stored and the
           places are returned in `ambiguous_place_descriptions`.
        4. Turns a named day into a calendar date in the destination
           locality's timezone.
        5. Works out `window_start_local` and `window_end_local` from the
           `sun_window` when the schedule has one and the place and the day
           are known (`_resolve_sun_window_at_locality`). This runs on every
           change, so a new day or city moves a window that follows the sun.
        6. Lists the schedule groups that are still empty.

        Nothing is saved and no model call is made. The caller decides what the
        result means: `collect_shoot_schedule` asks a follow-up question when a
        group is missing, and a schedule proposal is refused in that case.

        Args:
            stored_schedule: The schedule stored so far, or None when nothing
                is stored yet.
            stored_locality_id: The `locality_id` stored with that schedule, if any.
            stored_poi_id: The `poi_id` stored with that schedule, if any.
            extracted_schedule: The fields the latest message changes or adds.
            removes_place_name: True when a schedule change asks for other
                places than the stored landmark. The first schedule collection
                never removes one, so it leaves this False.
            picked_address: The suggestion the person picked in the Enter
                Location box, or None. It is stored with
                `PlaceResolutionService.store_picked_place` instead of being
                searched by name, because the person already chose it and a
                second search could land on a different place with the same
                name. The change must also carry the suggestion's place
                fields, so the merged schedule names the same place.
            falls_back_to_locality: True to go on with the city when the
                named landmark is not found but its city is, instead of
                reporting the place as not found. The first schedule
                collection sets it, because asking for a landmark the map does
                not have would repeat until the follow-up limit and fail the
                plan. A schedule change on a confirmed plan leaves it False,
                so a change never drops the landmark without the person
                knowing.
            person_left_time_to_assistant: True when the person's message said
                the assistant should choose the time. Only the first schedule
                collection sets it. A change on a confirmed plan leaves it
                False, because there the time is already known.

        Returns:
            The merged schedule, the place ids to store, what is missing, and
            whether the window was chosen for the person.
        """
        schedule_to_merge_onto = _without_place_details_inside_a_replaced_area(
            stored_schedule=stored_schedule or ShootSchedule(),
            extracted_schedule=extracted_schedule,
        )
        poi_id_to_keep = stored_poi_id
        replaces_the_stored_place = picked_address is not None
        drops_the_stored_landmark = replaces_the_stored_place or (
            removes_place_name and stored_poi_id is not None
        )
        if drops_the_stored_landmark:
            schedule_to_merge_onto = _without_the_landmark_and_its_area(
                stored_schedule=schedule_to_merge_onto
            )
            poi_id_to_keep = None
        merged_schedule = schedule_to_merge_onto.merge(extracted=extracted_schedule)
        chose_default_window = (
            person_left_time_to_assistant
            and _time_can_be_left_to_the_assistant(shoot_schedule=merged_schedule)
        )
        if chose_default_window:
            merged_schedule = merged_schedule.model_copy(
                update={
                    "sun_window": _build_window_chosen_for_the_person(
                        shoot_schedule=merged_schedule
                    )
                }
            )
        message_states_a_place_level = (
            extracted_schedule.names_a_place
            or extracted_schedule.administrative_area_level_1 is not None
            or extracted_schedule.country is not None
        )
        place = self._resolve_place_when_named(
            stored_locality_id=stored_locality_id,
            stored_poi_id=poi_id_to_keep,
            shoot_schedule=merged_schedule,
            message_named_a_place=message_states_a_place_level,
            picked_address=picked_address,
            falls_back_to_locality=falls_back_to_locality,
        )
        merged_schedule = place.shoot_schedule
        dated_shoot_schedule = resolve_shoot_date(
            shoot_schedule=merged_schedule,
            destination_timezone=place.timezone_name,
            now=self._clock(),
        )
        resolved_sun_window = self._resolve_sun_window_at_locality(
            shoot_schedule=dated_shoot_schedule, locality_id=place.locality_id
        )
        timed_shoot_schedule = resolved_sun_window.shoot_schedule
        place_is_resolved = place.locality_id is not None
        place_is_ambiguous = len(place.ambiguous_place_descriptions) > 0
        return AppliedScheduleChange(
            shoot_schedule=timed_shoot_schedule,
            locality_id=place.locality_id,
            poi_id=place.poi_id,
            missing_schedule_groups=timed_shoot_schedule.missing_groups(
                place_is_resolved=place_is_resolved
            ),
            named_place_was_not_found=(
                merged_schedule.names_a_place
                and not place_is_resolved
                and not place_is_ambiguous
            ),
            ambiguous_place_descriptions=place.ambiguous_place_descriptions,
            unfound_place_name=place.unfound_place_name,
            chose_default_window=chose_default_window,
            sun_window_unavailable_reason=resolved_sun_window.unavailable_reason,
        )

    def window_has_ended(
        self, *, shoot_schedule: ShootSchedule, locality_id: str | None
    ) -> bool:
        """Say whether the schedule's shoot window is already over in the shoot city.

        `planner.plans_with_current_pairing` marks a plan `is_past` once its
        window has ended, and `PlanService._load_open_plan` then treats the plan
        as read-only. A schedule change that moved the shoot into the past would
        therefore lock the plan the moment it was saved, so `PlanService` asks
        this method first and refuses that change. The rule is the same as the
        view's, owned by `ShootWindowTimes` in `shoot_window.py`: the window
        ends at `window_end_local` on the day the window's rule gives (one day
        later when it starts after midnight or runs past midnight), or at the
        end of the shoot date when there is no start or end time. All of it is read in the city's timezone,
        because a 6pm shoot in Tokyo ends at a different instant than a 6pm
        shoot in Miami.

        Args:
            shoot_schedule: The schedule that would be saved.
            locality_id: The cached city the schedule points at, or None.

        Returns:
            True when the window ended before now. False when it has not, and
            also when there is no date or no stored city, because then there is
            no instant to compare against (the view treats it the same way).
        """
        if shoot_schedule.shoot_date is None or locality_id is None:
            return False
        cached_locality = self._place_resolution_service.get_locality(
            locality_id=locality_id
        )
        if cached_locality is None:
            return False
        city_timezone = ZoneInfo(cached_locality.timezone_name)
        shoot_window = read_shoot_window(shoot_schedule=shoot_schedule)
        if shoot_window is None:
            day_after_the_shoot_date = shoot_schedule.shoot_date + timedelta(days=1)
            start_of_next_day = datetime.combine(
                date=day_after_the_shoot_date, time=time.min, tzinfo=city_timezone
            )
            return start_of_next_day < self._clock()
        _, shoot_window_end = shoot_window.build_local_datetimes(
            shoot_date=shoot_schedule.shoot_date, timezone=city_timezone
        )
        return shoot_window_end < self._clock()

    def extract_schedule(
        self,
        *,
        session: AgentSession,
        user_request: str | None,
        request_plan_name: bool = False,
        client_clock: ClientClock | None = None,
        recorded_schedule: ShootSchedule | None = None,
    ) -> ExtractedShootSchedule:
        """Return the `ShootSchedule` Claude copied from `user_request`.

        The call forces the `submit_shoot_schedule` tool, so the reply is
        arguments that match the schema rather than a sentence this service
        would have to parse. Arguments that fail `ShootSchedule` are sent back
        with the validation error, up to `MAX_EXTRACTION_ATTEMPTS` calls in
        total. When the last attempt is still invalid, this raises
        `ShootScheduleRejected` instead of returning a partial object. When
        `request_plan_name` is true, the tool also requires `plan_name`. That is the first message, while
        the row is still `Untitled`. A later reply does not ask again, so a
        title the user already set is left alone. Each attempt goes through
        `AgentService.send`, which stores the response before this method
        reads it. A valid reply is not followed by a `tool_result` here.
        The caller writes that result after it decides whether the schedule is
        complete, because the result text is what tells Claude to plan or to
        ask for what is missing. The Messages API rejects the next call
        when a `tool_use` has no matching `tool_result`.

        Args:
            session: The plan's message list. The sentence is
                appended before the first call, unless `user_request` is None.
            user_request: The shoot request in the user's words, or None when
                the session already ends with the user's words (and, after a
                general session's `create_plan` tool, the answer to that tool
                call), so appending them again would store the request twice.
            request_plan_name: Ask for a title when the stored name is
                still `Untitled`.
            client_clock: The visitor's current time and timezone. The
                prompt states them so a named day becomes a date. When
                None, the service clock in UTC is stated instead.
            recorded_schedule: The schedule stored so far, or None on the
                first message. The prompt states it, so a change such as
                "move it an hour later" can be worked out from the recorded
                times instead of from the session history. Only the changed
                fields come back, and `ShootSchedule.merge` applies them.

        Returns:
            The validated schedule, the tool id the caller must answer, the
            title when one was requested, and whether the person left the
            time to the assistant.

        Raises:
            ShootScheduleRejected: The model did not call the tool, or the
                arguments were still invalid after `MAX_EXTRACTION_ATTEMPTS`
                calls.
        """
        if user_request is not None:
            self._agent_service.append_message(
                session=session,
                role="user",
                is_visible_to_user=True,
                content=user_request,
            )
        submitted_schedule, tool_use_id = self._agent_service.send_forced_tool(
            session=session,
            system=self._shoot_schedule_system_prompt(
                request_plan_name=request_plan_name,
                client_clock=client_clock,
                recorded_schedule=recorded_schedule,
            ),
            tool_name=SUBMIT_SHOOT_SCHEDULE_TOOL_NAME,
            tool_description=_shoot_schedule_tool_description(
                request_plan_name=request_plan_name
            ),
            input_model=SubmitShootScheduleInput if request_plan_name else ShootScheduleSubmission,
            max_tokens=MAX_EXTRACTION_OUTPUT_TOKENS,
            effort=SCHEDULE_REPLY_EFFORT,
            max_attempts=MAX_EXTRACTION_ATTEMPTS,
            rejection_error=ShootScheduleRejected,
        )
        schedule_fields_only = ShootSchedule.model_validate(
            obj=submitted_schedule.model_dump(
                exclude={"plan_name", "person_left_time_to_assistant"}
            )
        )
        plan_name = (
            submitted_schedule.plan_name
            if isinstance(submitted_schedule, SubmitShootScheduleInput)
            else None
        )
        return ExtractedShootSchedule(
            shoot_schedule=schedule_fields_only,
            tool_use_id=tool_use_id,
            plan_name=plan_name,
            person_left_time_to_assistant=submitted_schedule.person_left_time_to_assistant,
        )

    def ask_for_missing_schedule(
        self,
        *,
        session: AgentSession,
        person_id: UUID,
        client_clock: ClientClock | None = None,
    ) -> str:
        """Ask Claude for one question about the schedule groups that are still missing.

        The latest turn already names those groups. This call sends no tools,
        so the reply is a sentence the user can answer. The question is a
        session reply the person reads, so it is written in the personality they
        picked and under the agent name they chose, like every other reply.
        `send` stores each reply as an assistant turn.

        The call also states the current date and time as a trailing system
        message. Without it Claude cannot tell what "this month" means, or that
        "Sunday the 21st" is a Saturday, and answers that it has no date.

        Claude sometimes returns a reply with no text. The call is made again,
        up to `MAX_QUESTION_ATTEMPTS` times in all. When every reply is empty,
        the application stores `QUESTION_NOT_WRITTEN_MESSAGE` as its own
        assistant turn, with no token counts, and returns it as the question.
        The plan then stays open and the user can answer again. Failing the
        plan instead would end it for the user because of one empty reply.

        Args:
            session: The plan's message list, ending in the tool
                result that names the missing groups.
            person_id: The person the plan belongs to, whose agent name and
                personality set the voice.
            client_clock: The visitor's time and timezone, or None to state the
                service clock in UTC.

        Returns:
            The question text from Claude's reply, or
            `QUESTION_NOT_WRITTEN_MESSAGE` when no reply had text.
        """
        person_agent_archetype = self._agent_archetype_service.get_person_agent_archetype(
            person_id=person_id
        )
        question_system_prompt = ASK_FOR_MISSING_SCHEDULE_SYSTEM_PROMPT.format(
            agent_voice_instruction=build_agent_voice_instruction(
                agent_name=person_agent_archetype.agent_name,
                agent_archetype=person_agent_archetype,
            ),
        )
        for _attempt in range(MAX_QUESTION_ATTEMPTS):
            model_response = self._agent_service.send(
                session=session,
                system=question_system_prompt,
                max_tokens=MAX_QUESTION_OUTPUT_TOKENS,
                effort=SCHEDULE_REPLY_EFFORT,
                trailing_system_message=self._build_current_time_line(
                    client_clock=client_clock
                ),
            )
            question_text = extract_agent_text_from(model_response=model_response)
            if question_text is not None:
                return question_text
        self._agent_service.append_message(
            session=session,
            role="assistant",
            is_visible_to_user=True,
            content=QUESTION_NOT_WRITTEN_MESSAGE,
        )
        return QUESTION_NOT_WRITTEN_MESSAGE

    def _shoot_schedule_system_prompt(
        self,
        *,
        request_plan_name: bool,
        client_clock: ClientClock | None,
        recorded_schedule: ShootSchedule | None,
    ) -> str:
        """Return the extraction prompt, with the recorded schedule, the current time, and the title rule.

        When a schedule is already recorded, it is stated first, so a change
        of values, including a relative one, is worked out from it. The last
        lines state the current date, weekday, time, and timezone, so
        Claude can turn "Saturday" or "Christmas" into a date. A later reply
        is not asked for a title. Adding the rule only when the row is still
        `Untitled` keeps that call from inventing a new name.

        Args:
            request_plan_name: True when the stored name is still `Untitled`.
            client_clock: The visitor's time and timezone, or None to state
                the service clock in UTC.
            recorded_schedule: The schedule stored so far, or None when
                nothing is recorded yet. An empty schedule counts as nothing.

        Returns:
            The system prompt for `submit_shoot_schedule`.
        """
        current_time_text = self._describe_current_time(client_clock=client_clock)
        system_prompt = SHOOT_SCHEDULE_SYSTEM_PROMPT
        if recorded_schedule is not None:
            recorded_schedule_json = recorded_schedule.model_dump_json(
                exclude_none=True, exclude=recorded_schedule.false_flags_to_leave_out
            )
            if recorded_schedule_json != "{}":
                system_prompt += RECORDED_SCHEDULE_PROMPT.format(
                    recorded_schedule_json=recorded_schedule_json
                )
        system_prompt = (
            system_prompt
            + "The current date and time is "
            + current_time_text
            + ".\n"
        )
        if request_plan_name:
            system_prompt += "Set plan_name to a short title taken from the user's message.\n"
        return system_prompt

    def _resolve_place_when_named(
        self,
        *,
        stored_locality_id: str | None,
        stored_poi_id: str | None,
        shoot_schedule: ShootSchedule,
        message_named_a_place: bool,
        picked_address: AddressSuggestion | None = None,
        falls_back_to_locality: bool = False,
    ) -> ChosenPlace:
        """Choose the cached locality and landmark the plan should point at.

        A message that does not name a place keeps the locality and landmark
        already on the plan, so a reply such as "architecture" does not look
        anything up. A message that names a place asks
        `PlaceResolutionService`, which reads `caches.locality` and
        `caches.poi` first and calls the geocoder only when the name is not
        stored. The stored locality, state, and country replace the ones
        Claude copied from free text, because that is the spelling the plan
        keeps. The geocoder's sublocality and neighborhood replace Claude's
        only when the lookup returned them; otherwise the schedule keeps what
        the user said, so "Brooklyn" stays on a plan that resolved to the
        cached locality New York. A named place that cannot be found returns
        empty ids, which is how the caller knows the lookup failed. A name
        that fits several different places (`PlaceNameIsAmbiguous`) also
        returns empty ids, with the places listed, so the user is asked which
        one they mean instead of being given one silently. The state and the
        country on the schedule are passed to the lookup, so the user's answer
        to that question narrows it. The plan and `shoot_schedule` are not
        changed.

        Args:
            stored_locality_id: The `locality_id` already on the plan, if any.
            stored_poi_id: The `poi_id` already on the plan, if any.
            shoot_schedule: The merged schedule for this message.
            message_named_a_place: True when this message stated a landmark,
                an area, a state, or a country.
            picked_address: The suggestion the person picked, or None. When it
                is set, it is stored as the resolved place and the geocoder is
                never asked. A suggestion that cannot be stored returns empty
                ids, the same as a name that was not found, and does not fall
                back to a name search that could pick another place.
            falls_back_to_locality: True to search again without the landmark
                when the landmark is not found, so the plan goes on with its
                city. The returned schedule then has no `place_name`, and
                `unfound_place_name` says which landmark was dropped.

        Returns:
            The ids to store, the locality's IANA timezone (None when no
            locality is stored, or when the day is already a calendar date),
            the schedule with the stored place levels applied, and the places
            to choose from when the name was ambiguous.
        """
        stored_place_still_applies = (
            not message_named_a_place and stored_locality_id is not None
        )
        if stored_place_still_applies:
            return ChosenPlace(
                locality_id=stored_locality_id,
                poi_id=stored_poi_id,
                timezone_name=self._stored_locality_timezone_name(
                    locality_id=stored_locality_id, shoot_schedule=shoot_schedule
                ),
                shoot_schedule=shoot_schedule,
            )
        if picked_address is not None:
            picked_place = self._place_resolution_service.store_picked_place(
                match=picked_address.build_place_match(),
                place_name=picked_address.place_name,
            )
            return _choose_resolved_place(
                resolved_place=picked_place,
                shoot_schedule=shoot_schedule,
                unfound_place_name=None,
            )
        try:
            return self._look_up_place_by_name(
                shoot_schedule=shoot_schedule,
                message_named_a_place=message_named_a_place,
                falls_back_to_locality=falls_back_to_locality,
            )
        except PlaceNameIsAmbiguous as ambiguous_place_name:
            return ChosenPlace(
                locality_id=None,
                poi_id=None,
                timezone_name=None,
                shoot_schedule=shoot_schedule,
                ambiguous_place_descriptions=ambiguous_place_name.place_descriptions,
            )

    def _look_up_place_by_name(
        self,
        *,
        shoot_schedule: ShootSchedule,
        message_named_a_place: bool,
        falls_back_to_locality: bool,
    ) -> ChosenPlace:
        """Search for the place the schedule names, then for its area without the landmark when allowed.

        The second search runs only when the first found nothing, the caller
        allows the fallback, and the schedule names a landmark inside an area
        (a city, borough, or neighborhood). Then the plan goes on with the
        area, the returned schedule has no `place_name`, and
        `unfound_place_name` says which landmark was dropped.

        Args:
            shoot_schedule: The merged schedule for this message.
            message_named_a_place: True when this message stated a place.
            falls_back_to_locality: True to search again without the landmark.

        Returns:
            The chosen place, or empty ids when neither search found one.

        Raises:
            PlaceNameIsAmbiguous: A name fits several different places.
        """
        named_place: ResolvedPlace | None = None
        if message_named_a_place and shoot_schedule.names_a_place:
            named_place = self._resolve_schedule_place(
                shoot_schedule=shoot_schedule,
                place_name=shoot_schedule.place_name,
            )
        if named_place is not None:
            return _choose_resolved_place(
                resolved_place=named_place,
                shoot_schedule=shoot_schedule,
                unfound_place_name=None,
            )
        should_retry_without_the_landmark = (
            falls_back_to_locality
            and _names_a_landmark_inside_an_area(shoot_schedule=shoot_schedule)
        )
        if not should_retry_without_the_landmark:
            return _choose_resolved_place(
                resolved_place=None,
                shoot_schedule=shoot_schedule,
                unfound_place_name=None,
            )
        area_place = self._resolve_schedule_place(
            shoot_schedule=shoot_schedule, place_name=None
        )
        if area_place is None:
            return _choose_resolved_place(
                resolved_place=None,
                shoot_schedule=shoot_schedule,
                unfound_place_name=None,
            )
        return _choose_resolved_place(
            resolved_place=area_place,
            shoot_schedule=shoot_schedule.model_copy(update={"place_name": None}),
            unfound_place_name=shoot_schedule.place_name,
        )

    def _resolve_schedule_place(
        self,
        *,
        shoot_schedule: ShootSchedule,
        place_name: str | None,
    ) -> ResolvedPlace | None:
        """Ask `PlaceResolutionService` for a place, using the area levels on the schedule.

        Args:
            shoot_schedule: The schedule whose neighborhood, borough, city,
                state, and country narrow the search.
            place_name: The landmark to look for, or None to look for the
                area itself.

        Returns:
            The stored place, or None when nothing was found.

        Raises:
            PlaceNameIsAmbiguous: The name fits several different places.
        """
        return self._place_resolution_service.resolve(
            place_name=place_name,
            neighborhood=shoot_schedule.neighborhood,
            sublocality=shoot_schedule.sublocality,
            locality=shoot_schedule.locality,
            administrative_area_level_1=shoot_schedule.administrative_area_level_1,
            country=shoot_schedule.country,
        )

    def _stored_locality_timezone_name(
        self, *, locality_id: str, shoot_schedule: ShootSchedule
    ) -> str | None:
        """Return the timezone of the locality already stored on the plan.

        A reply that names a day and not a place does not call the geocoder
        again. The date still has to be computed in that locality's timezone,
        so this reads `caches.locality` through
        `PlaceResolutionService.get_locality`. A day that is already a
        calendar date does not need the lookup.

        Args:
            locality_id: The `locality_id` already stored on the plan.
            shoot_schedule: The merged schedule for this message.

        Returns:
            The IANA timezone, or None when the day does not need one or
            the locality row is missing.
        """
        day_needs_a_timezone = (
            shoot_schedule.relative_day is not None and shoot_schedule.shoot_date is None
        )
        if not day_needs_a_timezone:
            return None
        cached_locality = self._place_resolution_service.get_locality(
            locality_id=locality_id
        )
        if cached_locality is None:
            return None
        return cached_locality.timezone_name

    def _resolve_sun_window_at_locality(
        self, *, shoot_schedule: ShootSchedule, locality_id: str | None
    ) -> ResolvedSunWindow:
        """Work out the clock window of a schedule that follows the sun, at the plan's city.

        `resolve_sun_window` needs the city's coordinates and timezone, which
        live on its `caches.locality` row, so this reads that row through
        `PlaceResolutionService.get_locality`. The city's center is close
        enough: inside one city the sun times differ by seconds. A schedule
        with no `sun_window` or no date does not need the row and is returned
        as it is, and so is one whose city is not stored yet. In that case
        the place group is still missing, and the clock times are worked out
        on the message that resolves the place.

        Args:
            shoot_schedule: The schedule after its place and day were resolved.
            locality_id: The cached city the plan points at, or None.

        Returns:
            The schedule with its clock window set from the sun, or the same
            schedule when it cannot be worked out yet, and the reason when the
            sun event does not happen on the shoot date.
        """
        if shoot_schedule.sun_window is None or shoot_schedule.shoot_date is None:
            return ResolvedSunWindow(shoot_schedule=shoot_schedule)
        if locality_id is None:
            return ResolvedSunWindow(shoot_schedule=shoot_schedule)
        cached_locality = self._place_resolution_service.get_locality(
            locality_id=locality_id
        )
        if cached_locality is None:
            return ResolvedSunWindow(shoot_schedule=shoot_schedule)
        return resolve_sun_window(
            shoot_schedule=shoot_schedule,
            latitude=cached_locality.latitude,
            longitude=cached_locality.longitude,
            timezone_name=cached_locality.timezone_name,
        )


def _shoot_schedule_tool_description(*, request_plan_name: bool) -> str:
    """Return the `submit_shoot_schedule` tool description.

    Args:
        request_plan_name: True when the tool must include a title.

    Returns:
        The description shown to Claude, with the title rule when asked.
    """
    description = (
        "Submit the shoot schedule copied from the user's sentence. "
        "Leave a field null when the sentence does not state it."
    )
    if request_plan_name:
        description += " Set plan_name to a short title taken from the user's message."
    return description


def _session_ends_on_a_schedule_tool_result(*, session: AgentSession) -> bool:
    """Return True when the last stored turn is the `tool_result` that answers `submit_shoot_schedule`.

    That turn already names the missing groups, so the question can follow it
    directly. A user turn with plain text, or any assistant turn, does not.

    Args:
        session: The plan's Claude message list.

    Returns:
        True when the last turn is a user turn that holds a `tool_result` block.
    """
    if not session.messages:
        return False
    last_turn = session.messages[-1]
    if last_turn["role"] != "user" or not isinstance(last_turn["content"], list):
        return False
    return any(
        isinstance(content_block, dict) and content_block.get("type") == "tool_result"
        for content_block in last_turn["content"]
    )


def _submit_shoot_schedule_tool_result_text(
    *,
    shoot_schedule: ShootSchedule,
    missing_schedule_groups: list[str],
    named_place_was_not_found: bool,
    ambiguous_place_descriptions: list[str],
    unfound_place_name: str | None = None,
    sun_window_unavailable_reason: str | None = None,
) -> str:
    """Build the text of the `tool_result` that answers `submit_shoot_schedule`.

    A complete schedule tells Claude to plan. An incomplete one names the
    missing groups so the question call asks only for those, and lists the
    schedule already stored so the question does not ask for a value the
    user gave. A group can be partly filled: "2pm" stores
    `window_start_local` and leaves `window_end_local` empty, so the time
    group is still missing. Without the stored schedule Claude would ask
    the user to repeat the time instead of asking when the shoot ends.
    A place the geocoder could not find is labeled that way, so the
    question asks the user to name the place again. A place name that
    fits several places lists them, so the question asks which one the
    user means, such as "Belém in Lisbon, Portugal, or Belém in Brazil?".
    A sun window that says golden hour or blue hour with no morning or
    evening is labeled that way too, so the question asks only "morning or
    evening?" and not for hours the user already described. A landmark
    that was not found, while its city was, is reported as dropped, so the
    question does not ask for the place again: the person was already told,
    and can pin the spot with Set location. A sun event that does not happen
    on the shoot date, such as the sunset in the midnight sun, is reported
    with its reason, so the question says why the window was dropped and
    asks for clock times, where Claude would otherwise invent the cause.

    Args:
        shoot_schedule: The merged schedule after this message, with the
            geocoder's place levels and the resolved date.
        missing_schedule_groups: The groups still empty. Empty means plan.
        named_place_was_not_found: True when the user named a place and
            the geocoder returned no match for it.
        ambiguous_place_descriptions: The places the named place could
            be, or empty when the name was not ambiguous.
        unfound_place_name: The landmark dropped because only its city was
            found, or None.
        sun_window_unavailable_reason: Why the requested sun event does not
            happen on the shoot date, or None.

    Returns:
        The tool result text.
    """
    if not missing_schedule_groups:
        return SCHEDULE_ACCEPTED_MESSAGE
    schedule_labels: list[str] = []
    for group_name in missing_schedule_groups:
        if (
            group_name == "time"
            and shoot_schedule.sun_window_leaves_morning_or_evening_open
        ):
            schedule_labels.append(
                "time, because the sun window says golden hour or blue hour "
                "without morning or evening, so ask only whether they mean "
                "the morning or the evening one"
            )
        elif group_name != "place":
            schedule_labels.append(group_name)
        elif ambiguous_place_descriptions:
            schedule_labels.append(
                "place, because that name fits several places ("
                + "; ".join(ambiguous_place_descriptions)
                + "), so ask which one they mean"
            )
        elif named_place_was_not_found:
            schedule_labels.append("place, because that place was not found")
        else:
            schedule_labels.append(group_name)
    recorded_schedule_json = shoot_schedule.model_dump_json(
        exclude_none=True, exclude=shoot_schedule.false_flags_to_leave_out
    )
    sun_window_note = ""
    if sun_window_unavailable_reason is not None:
        sun_window_note = (
            f"The sun window was dropped. {sun_window_unavailable_reason} "
            "Tell the person this reason in your question and ask for clock "
            "times instead. "
        )
    unfound_place_note = ""
    if unfound_place_name is not None:
        unfound_place_note = (
            f"The landmark {unfound_place_name} was not found, so the plan uses its "
            "city and the person was told. Do not ask for the place again. "
        )
    return (
        "Shoot schedule recorded. "
        + unfound_place_note
        + sun_window_note
        + "Ask one question for the missing schedule: "
        + ", ".join(schedule_labels)
        + ". Schedule already recorded: "
        + recorded_schedule_json
    )


def _names_a_landmark_inside_an_area(*, shoot_schedule: ShootSchedule) -> bool:
    """Say whether the schedule names a landmark together with a city, borough, or neighborhood.

    Only then can a search for the landmark that found nothing be retried
    for the area alone: without an area there is nothing to fall back to.
    """
    names_an_area = (
        shoot_schedule.locality is not None
        or shoot_schedule.sublocality is not None
        or shoot_schedule.neighborhood is not None
    )
    return shoot_schedule.place_name is not None and names_an_area


def _choose_resolved_place(
    *,
    resolved_place: ResolvedPlace | None,
    shoot_schedule: ShootSchedule,
    unfound_place_name: str | None,
) -> ChosenPlace:
    """Build the place the plan points at from a lookup result.

    The stored locality, state, and country replace the ones Claude copied
    from free text, because that is the spelling the plan keeps. The
    geocoder's sublocality and neighborhood replace Claude's only when the
    lookup returned them, so "Brooklyn" stays on a plan that resolved to New
    York. No result gives empty ids, which is how the caller knows the lookup
    failed.

    Args:
        resolved_place: The stored place, or None when nothing was found.
        shoot_schedule: The schedule for this message.
        unfound_place_name: The landmark that was dropped for its area, or None.

    Returns:
        The ids to store and the schedule with the stored place levels applied.
    """
    if resolved_place is None:
        return ChosenPlace(
            locality_id=None,
            poi_id=None,
            timezone_name=None,
            shoot_schedule=shoot_schedule,
        )
    stored_place_levels: dict[str, str | None] = {
        "locality": resolved_place.locality,
        "administrative_area_level_1": resolved_place.administrative_area_level_1,
        "country": resolved_place.country,
    }
    if resolved_place.sublocality is not None:
        stored_place_levels["sublocality"] = resolved_place.sublocality
    if resolved_place.neighborhood is not None:
        stored_place_levels["neighborhood"] = resolved_place.neighborhood
    return ChosenPlace(
        locality_id=resolved_place.locality_id,
        poi_id=resolved_place.poi_id,
        timezone_name=resolved_place.timezone_name,
        shoot_schedule=shoot_schedule.model_copy(update=stored_place_levels),
        unfound_place_name=unfound_place_name,
    )
