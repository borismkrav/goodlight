"""Every tool Claude may call in a session, what each one does, and the work it leaves.

This module is the one place that decides which tools Claude has.
`SessionService` gets the full list from `ToolRegistryService.start_session_turn` for
every message, whether or not the session has a plan. The list, in the order
Claude sees it:

- `create_plan`: start a plan from a session that has none.
- `set_session_name`: give a session still called `New Session` its title.
- `get_shoot_schedule`: read the plan's confirmed schedule, with the shoot
  day's sunrise, sunset, golden hour, and blue hour times.
- `propose_schedule_change`: store a schedule change the user approves on a card.
- `save_gear`: show a card for each camera, lens, or adapter the person says
  they own, which the person saves with the card's button.
- `find_plans`: count or list the person's plans, or count them per city,
  stage, or month, across every plan and not only the session's own plan. It works
  in a session with no plan.
- `get_shoot_location` (deferred): read the location the user approved.
- `get_plan_description` (deferred): read the description the person wrote on
  the plan's Overview tab. Claude can read it and cannot change it.
- `get_plan_gear` (deferred): read the gear the person owns next to the gear
  already on the plan's kit list.
- `suggest_plan_gear` (deferred): put gear on the plan's Kit tab as suggestions
  the person accepts or dismisses there.
- `get_day_context` (deferred): read the plan's shoot-day schedule (blocks
  and the location of each), setups, and shots next to the confirmed window and the day's sun
  times.
- `suggest_day_timeline` (deferred): put blocks (a setup, a shot, or an
  activity) on the plan's Shoot Day tab as suggestions the person accepts or
  dismisses there.
- `get_plan_references` (deferred): read the captions of the plan's mood board.
- `get_shot_context` (deferred): read the plan's shot list and kit list next to
  the shoot day's sun times, the approved location, and the mood board captions.
- `suggest_shots` (deferred): put shots on the plan's Shots tab as suggestions
  the person accepts or dismisses there.
- `offer_choices` (deferred): show a card of two to four options.
- `revise_location_options` (deferred): replace the location cards waiting for
  approval, or, when none are waiting, start a new search as `scout_locations` does.
- `scout_locations` (deferred): look for location cards in this session, or, when
  this session already has cards, show a button that opens a new session for the search.

A deferred tool is sent with `defer_loading: true`. Its full definition is in
every request, but Claude does not see it until it searches for it with the
tool search tool (`TOOL_SEARCH_TOOL_DEFINITION`), a search the API runs on its
side. That keeps the prompt small while the list grows. The six tools the
system prompts tell Claude to call most often stay loaded, so Claude can call
them without searching first. The plan session's prompt (`PLAN_SYSTEM_PROMPT`
in `session_service.py`) tells Claude that the rest are found by searching and
names what each of them covers. Claude does not search for a tool it does not
know exists, so a new deferred tool needs its topic added to that sentence;
`make eval` showed gear, shot, and timeline requests answered from general
knowledge while that sentence left them out. The list is the same on every message, because
the tool list is the start of every request, and any change to it makes the
API re-read the whole request instead of reusing its prompt cache.

Because every session gets every tool, a handler refuses when its session is the
wrong kind: a plan tool in a session with no plan (`find_plans` reads the person's
plans and not one plan, so it never refuses for that reason), `create_plan` in a session that
already has one, or `save_gear` in a plan's session, because `save_gear` changes
the person's own gear and a plan's kit list is changed with `suggest_plan_gear`.
Keeping the two apart means gear rented for one shoot never becomes a
permanent item of the person's gear. Each refusal is a `ToolRefused`, which
Claude reads as an error result and can explain to the user. The plan id, the
session id, and the person id are bound into each handler, and no input schema has
an id field, so Claude can never reach another plan or another person's session by
passing an id.

Some tools cannot finish inside the tool call, because their work stores session
turns or makes model calls of its own, and a turn stored between a `tool_use`
and its `tool_result` makes the Messages API reject the session from then on.
Those tools record the work on the `SessionTurnTools` of the message, and the session
service calls `finish_work_left_by_tools` once Claude has answered.
"""

import functools
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from astral import Observer
from pydantic import BaseModel, Field

from backend.agent.agent_service import (
    AgentService,
    AgentSession,
    SessionNotFound,
)
from backend.agent.agent_tools.tool_schema import (
    build_tool_input_schema,
    forbid_extra_properties,
)
from backend.bin.db_service import DbService
from backend.bin.sun_events import look_up_sun_events_for_dates
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_gear_service import PlanGearService
from backend.plan.plan_reference_service import PlanReferenceService
from backend.plan.plan_service import (
    LOCATION_SEARCH_STAGES,
    PlanService,
    ScheduleChangeRejected,
    clean_session_name,
)
from backend.plan.shoot_chart_window import build_shoot_chart_window
from backend.plan.shoot_schedule_service import SHOOT_SCHEDULE_FIELD_GUIDE
from backend.plan.shoot_window import (
    format_shoot_window_clock_range,
    read_shoot_window,
)
from backend.plan.shot_service import ShotService
from backend.plan.sun_chart_service import build_shoot_day_from_window
from backend.plan.timeline_service import TimelineService
from backend.schemas.gear_models import GearMentions, GearProposal
from backend.schemas.models import (
    ChoiceOffer,
    ChoiceOfferInput,
    ChoiceOption,
    ClientClock,
    NewSessionScoutOffer,
    Plan,
    Session,
    ShootSchedule,
    ShootScheduleChange,
    ShootScheduleProposal,
)
from backend.schemas.plan_gear_models import PlanGearSuggestions
from backend.schemas.plan_search_models import (
    FindPlansFilterInput,
    describe_plan_group_counts,
)
from backend.schemas.shot_models import ShotSuggestions
from backend.schemas.sun_models import SunEvent, SunEventLookup
from backend.schemas.timeline_models import TimelineSuggestions
from backend.user.gear_service import (
    GearCardsOffer,
    GearService,
    describe_gear_proposal,
)

logger = logging.getLogger(__name__)

# The API's own tool search: Claude writes a plain-language query and the API
# returns the deferred tools whose name, description, or arguments match it.
TOOL_SEARCH_TOOL_DEFINITION: dict[str, object] = {
    "type": "tool_search_tool_bm25_20251119",
    "name": "tool_search_tool_bm25",
}

NO_PLAN_REFUSAL = (
    "This session has no plan yet, so there is no schedule or location to work with. "
    "If the person wants to plan a shoot, call create_plan."
)
PLAN_SESSION_GEAR_REFUSAL = (
    "save_gear adds gear to the person's own gear, and that is not done from a "
    "plan's session. To put gear on this plan's kit list, call suggest_plan_gear. To "
    "add gear the person owns, tell them to use a new session that has no plan, or the "
    "Gear screen."
)
LOCATION_REVISION_FAILED_MESSAGE = (
    "Sorry, the new location search failed. The earlier cards are still there."
)
LOCATION_SCOUT_FAILED_MESSAGE = (
    "Sorry, the location search failed. Nothing about your plan changed."
)
SUN_TIMES_UNAVAILABLE_TEXT = (
    "Sun times are not available for this plan. Do not estimate golden hour, "
    "sunrise, or sunset times; ask the user for clock times instead."
)


class ToolRefused(Exception):
    """Raised by a tool handler when it cannot do what Claude asked.

    The reason is stored as an error `tool_result`, so Claude reads it and can
    tell the user why, or ask for something different.

    Attributes:
        detail: Why the tool refused, written for Claude.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason Claude reads as the tool result.

        Args:
            detail: Why the tool refused.
        """
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class SessionTool:
    """One tool Claude may call: its name, what it does, its input, and its handler.

    Attributes:
        name: The tool name Claude calls.
        description: When and why to use the tool. Claude decides which tool to
            call from this text, and the tool search matches against it, so it
            says when the tool applies.
        input_model: The Pydantic model the arguments must match. Its schema is
            what Claude is shown, and it has no id fields.
        handler: Runs the tool when called with `tool_input=` and returns the
            result text Claude reads. It raises `ToolRefused` when it cannot do
            what was asked.
        is_strict: True when the API must force Claude's arguments to match the
            schema. Summed over all strict tools of one request, deferred ones
            included, the API allows at most 20 strict tools, 24 optional
            parameters, and 16 union-typed (nullable) parameters, and it
            rejects the whole request past any of them.
            `propose_schedule_change` uses all 16 unions, so a new nullable
            field on `ShootSchedule` means that tool is no longer strict. A tool
            whose schema holds more nullable fields, such as `offer_choices`,
            is not strict. Its arguments are still checked with `input_model`,
            and a mistake goes back to Claude as an error result. The limit
            tests in `test_tool_registry_service.py` fail before a new tool
            can push a request over.
        is_deferred: True when Claude only sees the tool after finding it with
            the tool search tool. False keeps it loaded from the start.
        ends_the_turn: True when Claude must not be called again after this
            tool runs. The tool's result is stored, and the next step happens
            in `finish_work_left_by_tools`. `create_plan` is one: the shoot
            schedule is extracted from the session next, which must be the call
            that follows the tool result.
    """

    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[..., str]
    is_strict: bool = True
    is_deferred: bool = False
    ends_the_turn: bool = False


@dataclass
class SessionTurnTools:
    """The tools of one user message, and the work they left for after Claude answers.

    `ToolRegistryService.start_session_turn` builds one per message. The ids say
    which session the handlers act on. The other fields fill up while the tools
    run, and `finish_work_left_by_tools` reads them once Claude has answered.

    Attributes:
        person_id: The person who owns the session.
        session_id: The session the message was sent to.
        plan_id: The plan the session belongs to, or None for a session with no plan.
        session_is_still_unnamed: True while the session is called `New Session`. It
            turns False once `set_session_name` has named it.
        session_tools: Every tool Claude may call for this message.
        started_plan: The plan `create_plan` inserted, or None when it was not called.
        proposals_to_show: Proposals stored by `propose_schedule_change`, oldest first.
        gear_proposals_to_show: Gear cards stored by `save_gear`, oldest first.
        choice_offers_to_show: Options Claude passed to `offer_choices`, oldest first.
        location_revision_requests: What the user asked for in each
            `revise_location_options` call, oldest first.
        location_scout_request: The user's words for the search
            `scout_locations` queued in this session, or None when no search
            was queued.
        new_session_scout_offer: The button `scout_locations` asked to show
            because this session already has cards, or None.
    """

    person_id: UUID
    session_id: UUID
    plan_id: UUID | None
    session_is_still_unnamed: bool
    session_tools: list[SessionTool] = field(default_factory=list)
    started_plan: Plan | None = None
    proposals_to_show: list[ShootScheduleProposal] = field(default_factory=list)
    gear_proposals_to_show: list[GearProposal] = field(default_factory=list)
    choice_offers_to_show: list[ChoiceOffer] = field(default_factory=list)
    location_revision_requests: list[str] = field(default_factory=list)
    location_scout_request: str | None = None
    new_session_scout_offer: NewSessionScoutOffer | None = None


class NoToolInput(BaseModel):
    """The input of a tool that needs no arguments."""


class CreatePlanInput(BaseModel):
    """The arguments of `create_plan`.

    Attributes:
        user_request: What the person said they want to shoot, in their words,
            with every detail they gave: subject, place, day, and time.
    """

    user_request: str = Field(min_length=1, max_length=1000)


class SetSessionNameInput(BaseModel):
    """The arguments of `set_session_name`.

    Attributes:
        session_name: The new title, at most 100 characters.
    """

    session_name: str = Field(min_length=1, max_length=100)


class ReviseLocationOptionsInput(BaseModel):
    """The arguments of `revise_location_options`.

    Attributes:
        user_request: What the user wants the new location cards to be like, in
            their words.
    """

    user_request: str = Field(min_length=1, max_length=500)


class ScoutLocationsInput(BaseModel):
    """The arguments of `scout_locations`.

    The search uses the user's words, so a request such as "a cool
    architectural location" gives architectural cards on the first search.

    Attributes:
        user_request: What the user wants the location to be like, in their
            words.
    """

    user_request: str = Field(min_length=1, max_length=500)


CREATE_PLAN_DESCRIPTION = (
    "Start a photo shoot plan from this session. Call it when the person says they "
    "want to plan a shoot, even when they give no details yet. Send what they "
    "said in their own words, with every detail they gave. The next step asks "
    "them for any detail that is missing (subject, place, day, time), so do not "
    "ask for those yourself first. Call it once. After it, this session becomes "
    "the plan's session. It only works in a session that has no plan yet."
)

SAVE_GEAR_DESCRIPTION = (
    "Show the person a card for each camera body, lens, or mount adapter they say "
    "they own, so they can add it to their gear. Call it when the person names gear "
    "they own or want to add. Pass only the items of their latest message, never "
    "items from earlier messages, and pass an item again only to add a fact this "
    "tool asked for. Copy only what the person stated, or what you know for certain "
    "about a named product. Leave a field null when you are not sure. maker is the "
    "manufacturer and model is the product name without the maker. For a mount, "
    "use the catalog's name when you know it, such as Sony E, Canon RF, Nikon Z, "
    "Fujifilm X, Leica L, or Micro 4/3 System; other spellings such as E-mount or "
    "MFT are matched, and a mount that is not recognized comes back with the "
    "closest catalog mounts to ask about. A lens made for one mount "
    "only, such as a Canon RF lens, has that mount. For a camera, crop_factor is 1 "
    "for full frame, about 1.5 for APS-C, and 2 for Micro Four Thirds. For an "
    "adapter, from_mount_name is the mount of the lens and to_mount_name is the "
    "mount of the camera body. Set quantity only when the person gave a number. "
    "Nothing is saved until the person presses Save on a card, and they can change "
    "the count there. It only works in a session that has no plan."
)

SET_SESSION_NAME_DESCRIPTION = (
    "Give this session a short title of at most five words, as a summary of what the "
    "person said they want to shoot. Call it once, after their first message. "
    "It only works while the session is still called 'New Session'."
)

FIND_PLANS_DESCRIPTION = (
    "Count or list the plans of the person you are talking to, across all of their "
    "plans and not only this session's plan. It works in every session, with or without a "
    "plan. Use it for any question about the person's shoots: how many are coming "
    "up, how many are past, which ones have no date yet, which are approved or "
    "archived, which are in a city or country, or how many there are per city, "
    "stage, or month. Every filter is optional, and filters combine. Work out "
    "dates from the current date in your instructions. Words map to filters like "
    "this. Coming up or upcoming: is_past false, and shoot_date_from and "
    "shoot_date_to when the person names a period; a plan with no date is not "
    "inside a period. Past: is_past true, with a shoot_date range for a period. "
    "No schedule or no date: has_shoot_date false. A schedule that is not "
    "confirmed yet: shoot_schedule_statuses with every status except confirmed. "
    "Plans the person archived are left out unless include_archived is true. "
    "The first line of the result is the exact number of matching plans, so "
    "quote that number and never count the listed lines yourself. The list holds "
    "at most result_limit plans, and the result says when it is shorter than the "
    "count. For counts per city, stage, or month, set group_by instead of "
    "listing plans."
)

GET_SHOOT_SCHEDULE_DESCRIPTION = (
    "Read the plan's current confirmed shoot schedule: subject, place, day, and "
    "time. It also returns the shoot day's sunrise, sunset, golden hour, and blue "
    "hour times at the shoot place, in local clock time. Use this before answering "
    "a question about the schedule or the light, and before proposing a change, "
    "because it may have changed in another session."
)

PROPOSE_SCHEDULE_CHANGE_DESCRIPTION = (
    "Propose a change to the confirmed shoot schedule. The user sees a card with the "
    "complete resulting schedule and presses Approve; nothing changes until they do. "
    "Use this when the user asks to change the date, the time, the subject, or the place. "
    "Call get_shoot_schedule first and work out relative changes from it. "
    "For example, when window_start_local is 16:00:00 and window_end_local is 18:00:00, "
    '"move it an hour later" sets window_start_local to 17:00:00 and window_end_local '
    'to 19:00:00. "Make it a day earlier" moves shoot_date back one day. '
    'When the user ties the time to the sun, such as "start 30 minutes before golden '
    'hour and end 30 minutes after", send sun_window and leave the clock times null: '
    "the clock times are worked out from the sun, and they move with the day and the "
    "city. When only the start follows the sun and the end is a clock time, such as "
    '"start 30 minutes before golden hour and finish by 9am", send sun_window with '
    "end_offset_from clock_time and send that end in window_end_local. A plain sunrise "
    "or sunset shoot is that sun_event with offsets 0 and 0 from event_end: it covers "
    "the light around the moment, blue hour through golden hour. When the user "
    "does not say morning or evening, use the golden hour nearest "
    "the current window if the plan has one. Otherwise send golden_hour or blue_hour "
    "as the sun_event, and ask them which one they mean. "
    "Send only the fields the user wants changed and leave every other field null, so the "
    "current values stay. When the city changes, send locality and leave place_name, "
    "neighborhood, and sublocality null unless they named them. When only the borough "
    "changes, send sublocality and leave locality null. Set removes_place_name to true "
    "only when the schedule names a place_name and the user wants other places instead "
    'of it, such as "somewhere else in Miami": the landmark is dropped and the city stays. '
    "Send neighborhood or sublocality with it only when the user wants to stay in that "
    "area. Otherwise set removes_place_name to false.\n" + SHOOT_SCHEDULE_FIELD_GUIDE
)

GET_SHOOT_LOCATION_DESCRIPTION = (
    "Read the location the user approved for this plan. Use this when the user "
    "asks where the shoot is, or before you talk about the place."
)

GET_PLAN_DESCRIPTION_DESCRIPTION = (
    "Read the description the person wrote for this plan on its Overview tab, as plain "
    "text. It holds what the person wants from the shoot in their own words, so read it "
    "before you propose shots, gear, or a schedule, and when they ask what the plan says. "
    "You can only read it: the person writes and changes it themselves. It only works in "
    "a session that has a plan."
)

GET_PLAN_GEAR_DESCRIPTION = (
    "Read the gear the person owns and the gear already on this plan's kit list, "
    "with the status of each row (suggested, accepted, or removed). Call it before "
    "suggest_plan_gear, so you suggest items the person really owns by the names "
    "their gear uses, and do not repeat an item that is already on the plan or that "
    "the person removed."
)

SUGGEST_PLAN_GEAR_DESCRIPTION = (
    "Suggest gear for this plan's kit list. The person sees each item on the plan's "
    "Kit tab and presses Accept or Dismiss, so nothing is on the kit list until they "
    "accept it. Use it when the person asks what gear to bring, or when the subject "
    "and the light of the shoot make an item worth suggesting, such as a wide lens "
    "for architecture at blue hour or a tripod for a long exposure. Call "
    "get_plan_gear first. For an owned item, copy display_name exactly as "
    "get_plan_gear lists it. Gear that is not in the person's gear is suggested as "
    "rented or borrowed, with gear_type other when it has no camera, lens, or "
    "adapter type, such as a tripod, a reflector, or a rain cover. Give a "
    "rental_cost and a three-letter rental_currency only when the person said what "
    "the rental costs. Give each item a one-sentence reason, then tell the person "
    "what you suggested and why. It only works in a session that has a plan."
)

GET_DAY_CONTEXT_DESCRIPTION = (
    "Read the plan's shoot-day schedule: every block with its times, kind, location, and "
    "status (suggested, accepted, or removed), the "
    "setups, and the shots with the setup each is in, together with the confirmed "
    "shoot window and the shoot day's sun times, all in local clock time. Call it before "
    "suggest_day_timeline, so you plan the day around the light, copy shot titles, setup "
    "names exactly, and do not repeat a block already on the schedule or "
    "one the person removed."
)

SUGGEST_DAY_TIMELINE_DESCRIPTION = (
    "Suggest blocks for this plan's shoot-day schedule. A block is a whole shot setup "
    "(entry_kind shot_setup, with shot_setup_name), one shot (entry_kind shot, with "
    "shot_title), or a production activity (entry_kind arrive, lighting_setup, travel, "
    "break, packup, or other, with a title). Schedule a whole setup: its shots come with "
    "it, 5 minutes each one after another, so the person only needs your start time and "
    "the setup block's length is worked out from its shots. A shot that belongs to a "
    "setup is timed through its setup, so do not suggest it on its own; suggest a block "
    "for a single shot only when it is in no setup. The person sees each block "
    "on the plan's Shoot Day tab and presses Accept or Dismiss, so nothing is on the "
    "schedule until they accept it. Call get_day_context first. Give every block a start "
    "and an end as local clock times, HH:MM, with the end later than the start (for a "
    "setup block the end is only a guide). A time after midnight on a night shoot is written as its clock time, "
    "such as 00:30. The confirmed shoot window is the main shoot time, so build the other "
    "blocks around it, using the sun times to start each block at the light it needs. "
    "Copy shot titles and setup names exactly as get_day_context lists them. You do not "
    "choose where a block is drawn: a setup's blocks sit in the setup's location on the "
    "Shoot Day chart, and activities sit in Production. Give "
    "each block a one-sentence reason, then tell the person what you suggested and why. "
    "It only works in a session that has a plan."
)

GET_PLAN_REFERENCES_DESCRIPTION = (
    "Read the plan's mood board: the caption the person wrote for each uploaded "
    "picture. You cannot see the pictures themselves, only the captions, so use them to understand the look, pose, and light "
    "the person wants before you propose shots or gear. It only works in a session that "
    "has a plan."
)

GET_SHOT_CONTEXT_DESCRIPTION = (
    "Read the plan's shot list and kit list, with the status of each row (suggested, "
    "accepted, or removed), together with the shoot day's sun times, the approved "
    "location, and the captions of the mood board. Each shot is listed with its setup "
    "(an arrangement of light and camera that several shots share, such as natural "
    "light or backlit sunset), its shot type, its pose and "
    "lighting notes, its kit items, and how far it has got on the shoot day (planned, "
    "captured, or skipped). The result also says which shots and setups the person has "
    "already placed on the Shoot Day schedule. Call it "
    "before suggest_shots, so you plan shots for the light that day, name kit items "
    "exactly as listed, fit the setups the person already made, and do not repeat a "
    "shot already on the list or one the person removed."
)

SUGGEST_SHOTS_DESCRIPTION = (
    "Suggest shots for this plan's shot list. The person sees each shot on the plan's "
    "Shots tab and presses Accept or Dismiss, so nothing is on the list until they "
    "accept it. Call get_shot_context first. Give each shot a short title that says the "
    "picture you want, such as Model Against Skyline, and not the lens or settings. Add "
    "one or two sentences of framing notes, a shot_type (establishing, wide, "
    "full_length, medium, close_up, or detail) when the framing is clear, and a pose "
    "and a lighting note when they matter. Do not pick a clock time or a length: the "
    "person places each shot's setup on the Shoot Day schedule, where every shot starts "
    "at 5 minutes and the person stretches it, and suggest_day_timeline suggests times. "
    "When "
    "kit items suit the shot, copy each name exactly as get_shot_context "
    "lists it into gear_display_names; a shot may use more than one item, such as a lens "
    "and a reflector. A shot may use an accepted kit item or a suggested one the person "
    "has not answered yet. To plan a shot around gear that is not on the kit list, call "
    "suggest_plan_gear first, in the same reply, and then suggest_shots; if the person "
    "dismisses that gear, it comes off the shot and the shot stays. Put every shot in a setup with shot_setup_name: a setup is the shots "
    "that share one light and camera arrangement, such as Natural light or Backlit sunset, "
    "and the Shoot Day schedule times a whole setup. Give a setup's place in "
    "shot_location_name, such as Rooftop. Copy a setup or location name exactly as "
    "get_shot_context lists it to add the shot to it; a new name adds a new setup or "
    "location. When the person asked for looks at several places, give each shot the "
    "setup and the location it belongs to. Give each shot a one-sentence reason, then tell "
    "the person what you suggested and why. It only works in a session that has a plan."
)

OFFER_CHOICES_DESCRIPTION = (
    "Show the user a card with two to four options to pick from, each with an Apply "
    "button. Use this when the user's request could mean a few concrete alternatives and "
    'you would otherwise ask them to choose, for example "an hour earlier or later?". '
    "Write your question as your normal text answer, and call this tool for the options. "
    "Do not use it for open-ended questions. Each option has a short chip_label, the "
    "content shown on its card, and exactly one action. For a change to the shoot "
    "schedule, set schedule_change, with the same fields and rules as "
    "propose_schedule_change (call get_shoot_schedule first, send only the changed "
    "fields). Pressing Apply then saves that change at once, with no second approval, so "
    "the content must state the resulting schedule plainly. For anything else, set "
    "reply_text: Apply sends it as the user's next message, so write it in the user's "
    'voice, such as "Show me something more indoors".'
)

REVISE_LOCATION_OPTIONS_DESCRIPTION = (
    "Replace this session's location cards that are waiting for the user's approval "
    'with new ones, using what the user asked for, such as "something more indoors". '
    "The schedule does not change. When this session has no cards waiting, because "
    "they were approved, this works like scout_locations: a new search for what "
    "the user asked for."
)

SCOUT_LOCATIONS_DESCRIPTION = (
    "Look for location cards for the same schedule. Use this when the user asks to "
    "find a location or to change the current one. Send what they want the location "
    "to be like in their own words. Nothing about the plan changes: the approved "
    "location, if there is one, stays until the user approves a card, and the user "
    "is asked to confirm before it is replaced. A session holds one set of cards. In a "
    "session that has none, the search runs here. In a session that already has cards, "
    "the user gets a button that opens a new session and runs the search there."
)


class ToolRegistryService:
    """Build every session's tool list, run what the tools ask for, and finish their work.

    The class is built once in `main.py` with the services the handlers call,
    and `SessionService` reuses it for every message. The per-message state
    (which session, and what the tools left to do) lives on the `SessionTurnTools`
    that `start_session_turn` returns, so one registry serves many messages at
    once.
    """

    def __init__(
        self,
        *,
        plan_service: PlanService,
        gear_service: GearService,
        plan_gear_service: PlanGearService,
        shot_service: ShotService,
        plan_reference_service: PlanReferenceService,
        timeline_service: TimelineService,
        db_service: DbService,
        agent_service: AgentService,
        place_resolution_service: PlaceResolutionService,
    ) -> None:
        """Keep the services the tool handlers and the follow-up work call.

        Args:
            plan_service: Reads and changes plans for the plan tools, starts
                a plan for `create_plan`, and counts and lists the person's
                plans for `find_plans`.
            gear_service: Stores the gear cards for `save_gear`.
            plan_gear_service: Reads and stores the plan's kit list for
                `get_plan_gear` and `suggest_plan_gear`.
            shot_service: Reads and stores the plan's shot list for
                `get_shot_context` and `suggest_shots`.
            plan_reference_service: Reads the plan's mood board captions for
                `get_plan_references` and `get_shot_context`.
            timeline_service: Reads and stores the plan's shoot-day schedule for
                `get_day_context`, `get_shot_context`, and `suggest_day_timeline`.
            db_service: Runs `planner.update_session_name` for
                `set_session_name`.
            agent_service: Stores the turn that places the gear cards, and the
                sentence that tells the user a location search failed.
            place_resolution_service: Reads the plan's cached city, whose
                timezone and coordinates `get_shoot_schedule` needs for the
                sun times.
        """
        self._plan_service = plan_service
        self._gear_service = gear_service
        self._plan_gear_service = plan_gear_service
        self._shot_service = shot_service
        self._plan_reference_service = plan_reference_service
        self._timeline_service = timeline_service
        self._db_service = db_service
        self._agent_service = agent_service
        self._place_resolution_service = place_resolution_service

    def start_session_turn(
        self,
        *,
        person_id: UUID,
        session_id: UUID,
        plan_id: UUID | None,
        session_is_still_unnamed: bool,
    ) -> SessionTurnTools:
        """Return the full tool list for one user message, bound to its session.

        Args:
            person_id: The person who owns the session.
            session_id: The session the message was sent to.
            plan_id: The plan the session belongs to, or None for a session with no plan.
            session_is_still_unnamed: True while the session is called `New Session`.

        Returns:
            The tools of this message, with nothing yet left to do.
        """
        session_turn_tools = SessionTurnTools(
            person_id=person_id,
            session_id=session_id,
            plan_id=plan_id,
            session_is_still_unnamed=session_is_still_unnamed,
        )
        session_turn_tools.session_tools = self._build_session_tools(
            session_turn_tools=session_turn_tools
        )
        return session_turn_tools

    def finish_work_left_by_tools(
        self,
        *,
        session_turn_tools: SessionTurnTools,
        session: AgentSession,
        client_clock: ClientClock | None,
    ) -> None:
        """Run the work the tools could not do while a tool call was pending.

        A plan started by `create_plan` has its schedule collected first,
        because that step must directly follow the `create_plan` result. Then
        the proposal cards, the gear cards, the option cards, and the "Scout in
        a new session" button are stored, so the session reads: Claude's answer, then
        the card. A location search or revision runs last.

        Args:
            session_turn_tools: The tools of this message, holding what is left to do.
            session: The session's message list.
            client_clock: The visitor's current time and timezone.

        Raises:
            Exception: Whatever the schedule step raised for a started plan,
                once the plan is marked failed.
        """
        if session_turn_tools.started_plan is not None:
            self._plan_service.collect_and_save_shoot_schedule(
                plan=session_turn_tools.started_plan,
                session=session,
                user_message=None,
                client_clock=client_clock,
            )
        for proposal in session_turn_tools.proposals_to_show:
            self._plan_service.append_proposal_card(session=session, proposal=proposal)
        if session_turn_tools.gear_proposals_to_show:
            self._append_gear_cards(
                session=session,
                gear_proposals=session_turn_tools.gear_proposals_to_show,
            )
        for choice_offer in session_turn_tools.choice_offers_to_show:
            self._plan_service.append_choice_options_card(
                session=session, choice_offer=choice_offer
            )
        if session_turn_tools.new_session_scout_offer is not None:
            self._plan_service.append_new_session_scout_offer(
                session=session,
                new_session_scout_offer=session_turn_tools.new_session_scout_offer,
            )
        self._run_location_searches(
            session_turn_tools=session_turn_tools, session=session
        )

    def _build_session_tools(
        self, *, session_turn_tools: SessionTurnTools
    ) -> list[SessionTool]:
        """List every tool, with each handler bound to this message's session.

        This list is the answer to "which tools does Claude have". Loaded tools
        come first and deferred tools after them. Every session gets the same
        list, so the request's tool list never changes between messages.

        Args:
            session_turn_tools: The message the handlers act on and record work on.

        Returns:
            The tool list, in the order shown to Claude.
        """
        loaded_session_tools = self._build_loaded_session_tools(
            session_turn_tools=session_turn_tools
        )
        deferred_session_tools = self._build_deferred_session_tools(
            session_turn_tools=session_turn_tools
        )
        return loaded_session_tools + deferred_session_tools

    def _build_loaded_session_tools(
        self, *, session_turn_tools: SessionTurnTools
    ) -> list[SessionTool]:
        """List the tools whose schemas are sent with every request.

        These are the tools Claude needs before it has loaded anything else:
        planning, naming the session, the schedule, gear, and reading the
        person's plans. Keeping them in their own list shows which tools count
        toward the API's limit on strict tools and on optional parameters.

        Args:
            session_turn_tools: The message the handlers act on and record work on.

        Returns:
            The loaded tools, in the order shown to Claude.
        """
        return [
            SessionTool(
                name="create_plan",
                description=CREATE_PLAN_DESCRIPTION,
                input_model=CreatePlanInput,
                handler=functools.partial(
                    self._create_plan, session_turn_tools=session_turn_tools
                ),
                ends_the_turn=True,
            ),
            SessionTool(
                name="set_session_name",
                description=SET_SESSION_NAME_DESCRIPTION,
                input_model=SetSessionNameInput,
                handler=functools.partial(
                    self._set_session_name, session_turn_tools=session_turn_tools
                ),
            ),
            SessionTool(
                name="get_shoot_schedule",
                description=GET_SHOOT_SCHEDULE_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_shoot_schedule, session_turn_tools=session_turn_tools
                ),
            ),
            SessionTool(
                name="propose_schedule_change",
                description=PROPOSE_SCHEDULE_CHANGE_DESCRIPTION,
                input_model=ShootScheduleChange,
                handler=functools.partial(
                    self._propose_schedule_change, session_turn_tools=session_turn_tools
                ),
            ),
            SessionTool(
                name="save_gear",
                description=SAVE_GEAR_DESCRIPTION,
                input_model=GearMentions,
                handler=functools.partial(
                    self._save_gear, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
            ),
            SessionTool(
                name="find_plans",
                description=FIND_PLANS_DESCRIPTION,
                input_model=FindPlansFilterInput,
                handler=functools.partial(
                    self._find_plans, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
            ),
        ]

    def _build_deferred_session_tools(
        self, *, session_turn_tools: SessionTurnTools
    ) -> list[SessionTool]:
        """List the tools whose schemas Claude loads only when it asks for them.

        Sending these schemas with every request would add thousands of tokens
        to messages that never use them, so Claude finds them through tool
        search first.

        Args:
            session_turn_tools: The message the handlers act on and record work on.

        Returns:
            The deferred tools, in the order shown to Claude.
        """
        return [
            SessionTool(
                name="get_shoot_location",
                description=GET_SHOOT_LOCATION_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_shoot_location, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="get_plan_description",
                description=GET_PLAN_DESCRIPTION_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_plan_description, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="get_plan_gear",
                description=GET_PLAN_GEAR_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_plan_gear, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="suggest_plan_gear",
                description=SUGGEST_PLAN_GEAR_DESCRIPTION,
                input_model=PlanGearSuggestions,
                handler=functools.partial(
                    self._suggest_plan_gear, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
                is_deferred=True,
            ),
            SessionTool(
                name="get_day_context",
                description=GET_DAY_CONTEXT_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_day_context, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="suggest_day_timeline",
                description=SUGGEST_DAY_TIMELINE_DESCRIPTION,
                input_model=TimelineSuggestions,
                handler=functools.partial(
                    self._suggest_day_timeline, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
                is_deferred=True,
            ),
            SessionTool(
                name="get_plan_references",
                description=GET_PLAN_REFERENCES_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_plan_references, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="get_shot_context",
                description=GET_SHOT_CONTEXT_DESCRIPTION,
                input_model=NoToolInput,
                handler=functools.partial(
                    self._get_shot_context, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="suggest_shots",
                description=SUGGEST_SHOTS_DESCRIPTION,
                input_model=ShotSuggestions,
                handler=functools.partial(
                    self._suggest_shots, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
                is_deferred=True,
            ),
            SessionTool(
                name="offer_choices",
                description=OFFER_CHOICES_DESCRIPTION,
                input_model=ChoiceOfferInput,
                handler=functools.partial(
                    self._offer_choices, session_turn_tools=session_turn_tools
                ),
                is_strict=False,
                is_deferred=True,
            ),
            SessionTool(
                name="revise_location_options",
                description=REVISE_LOCATION_OPTIONS_DESCRIPTION,
                input_model=ReviseLocationOptionsInput,
                handler=functools.partial(
                    self._revise_location_options, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
            SessionTool(
                name="scout_locations",
                description=SCOUT_LOCATIONS_DESCRIPTION,
                input_model=ScoutLocationsInput,
                handler=functools.partial(
                    self._scout_locations, session_turn_tools=session_turn_tools
                ),
                is_deferred=True,
            ),
        ]

    def _find_plans(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Count or list the person's plans that match the filters Claude sent.

        The tool answers questions about all of a person's plans, so it does
        not need the session to have a plan, and it never calls `_require_plan_id`.
        The person id is the owner of the session, and `FindPlansFilterInput` has no
        person field, so Claude cannot read another person's plans. `PlanService`
        filters and counts in the database. Claude is given the exact count in
        the first line of the text and does not count the lines itself.

        Args:
            session_turn_tools: The message whose person's plans are read.
            tool_input: The `FindPlansFilterInput` with the filters. When `group_by`
                is set the result is a count per group and lists no plan.

        Returns:
            The count of matching plans with the first plans listed, or the
            count of plans per group.
        """
        assert isinstance(tool_input, FindPlansFilterInput)
        if tool_input.group_by is not None:
            plan_group_counts = self._plan_service.list_plan_counts_by_group(
                person_id=session_turn_tools.person_id,
                find_plans_filter_input=tool_input,
            )
            return describe_plan_group_counts(
                group_by=tool_input.group_by, plan_group_counts=plan_group_counts
            )
        plan_search_result = self._plan_service.find_plans(
            person_id=session_turn_tools.person_id, find_plans_filter_input=tool_input
        )
        return plan_search_result.describe()

    def _create_plan(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Insert a plan that takes this session as its first session.

        The schedule is collected later, in `finish_work_left_by_tools`,
        because that step makes model calls of its own.

        Args:
            session_turn_tools: The message whose session becomes the plan's session.
            tool_input: The `CreatePlanInput` with the person's request.

        Returns:
            A sentence that tells Claude the plan exists and that the next step
            collects its schedule.

        Raises:
            ToolRefused: The session already belongs to a plan, or a plan was
                already started from this session in this message.
        """
        assert isinstance(tool_input, CreatePlanInput)
        if session_turn_tools.plan_id is not None:
            raise ToolRefused(
                detail="This session already belongs to a plan, so a new plan cannot start here."
            )
        if session_turn_tools.started_plan is not None:
            raise ToolRefused(detail="A plan was already started from this session.")
        session_turn_tools.started_plan = self._plan_service.start_plan(
            user_request=tool_input.user_request,
            person_id=session_turn_tools.person_id,
            session_id=session_turn_tools.session_id,
        )
        return (
            "The plan was started and this session now belongs to it. The shoot "
            "schedule is collected from what the person said next."
        )

    def _set_session_name(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Rename this session by calling `planner.update_session_name`.

        A session is named once, so the title does not keep changing. The tool is
        always in the list, to keep the list the same on every message, and
        refuses once the session has a name.

        Args:
            session_turn_tools: The message whose session is renamed.
            tool_input: The `SetSessionNameInput` with the new title.

        Returns:
            A sentence that confirms the new title.

        Raises:
            ToolRefused: The session already has a name, or the title is blank or
                too long.
            SessionNotFound: The session row is gone.
        """
        assert isinstance(tool_input, SetSessionNameInput)
        if not session_turn_tools.session_is_still_unnamed:
            raise ToolRefused(
                detail="This session already has a name, so it is not renamed."
            )
        try:
            stripped_session_name = clean_session_name(
                session_name=tool_input.session_name
            )
        except ValueError as invalid_name:
            raise ToolRefused(detail=str(invalid_name)) from invalid_name
        renamed_session = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_session_name",
            parameters={
                "_session_id": session_turn_tools.session_id,
                "_session_name": stripped_session_name,
            },
            row_model=Session,
        )
        if renamed_session is None:
            raise SessionNotFound
        session_turn_tools.session_is_still_unnamed = False
        return f"Session renamed to {renamed_session.session_name!r}."

    def _get_shoot_schedule(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Return the plan's current confirmed schedule as a short JSON text, with the day's sun times.

        The sun times are part of the answer because Claude reads this tool
        before it answers a question about the schedule. A question such as
        "when is golden hour that day?" then has the real time in front of
        Claude, instead of a time Claude remembers or a reply saying it
        cannot look the time up. A change that ties the shoot to the sun does
        not need them: Claude sends `sun_window`, and Python works out the
        clock times.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The schedule fields that are set, the plan stage, and the sun times
            (or a sentence saying they are not available). When no schedule is
            confirmed yet, a sentence that says so.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        if not _has_confirmed_schedule(plan=plan) or plan.shoot_schedule is None:
            return "No confirmed shoot schedule yet."
        schedule_json = plan.shoot_schedule.model_dump_json(
            exclude_none=True, exclude=plan.shoot_schedule.false_flags_to_leave_out
        )
        sun_times_text = self._describe_sun_times_for_plan(plan=plan)
        return (
            f"Current confirmed shoot schedule: {schedule_json}. "
            f"Plan stage: {plan.plan_status}.\n{sun_times_text}"
        )

    def _describe_sun_times_for_plan(self, *, plan: Plan) -> str:
        """List the shoot day's sunrise, sunset, golden hours, and blue hours at the plan's place.

        The times come from `look_up_sun_events_for_dates`, the same function the
        sun chart uses, so the times Claude tells the user match the golden
        hour they see on the chart. The sun is seen from the
        approved location when there is one, and from the cached city's
        center otherwise. Inside one city the times differ by seconds, so the
        city is close enough before a location is approved. The times are
        stated in the city's local clock time, the same clock as
        `window_start_local` and `window_end_local`.

        Args:
            plan: The plan whose confirmed schedule is being read.

        Returns:
            One line listing each event, or `SUN_TIMES_UNAVAILABLE_TEXT` when
            the schedule has no date or the plan's city is not stored, so
            Claude asks instead of estimating.
        """
        shoot_schedule = plan.shoot_schedule
        if shoot_schedule is None or shoot_schedule.shoot_date is None:
            return SUN_TIMES_UNAVAILABLE_TEXT
        if plan.locality_id is None:
            return SUN_TIMES_UNAVAILABLE_TEXT
        cached_locality = self._place_resolution_service.get_locality(
            locality_id=plan.locality_id
        )
        if cached_locality is None:
            return SUN_TIMES_UNAVAILABLE_TEXT
        approved_location = (
            plan.shoot_location if plan.location_approved_at is not None else None
        )
        if approved_location is not None:
            observer = Observer(
                latitude=approved_location.latitude,
                longitude=approved_location.longitude,
            )
        else:
            observer = Observer(
                latitude=cached_locality.latitude, longitude=cached_locality.longitude
            )
        sun_event_lookup = self._look_up_sun_events_for_schedule(
            shoot_schedule=shoot_schedule,
            shoot_date=shoot_schedule.shoot_date,
            observer=observer,
            timezone_name=cached_locality.timezone_name,
        )
        sun_event_descriptions = [
            _describe_sun_event(
                sun_event=sun_event, shoot_date=shoot_schedule.shoot_date
            )
            for sun_event in sun_event_lookup.events
        ]
        missing_event_reasons = [
            missing_event.reason for missing_event in sun_event_lookup.missing_events
        ]
        missing_events_text = ""
        if missing_event_reasons:
            missing_events_text = (
                " Events that do not happen: "
                + " ".join(missing_event_reasons)
                + " When a question needs one of these, say why it does not happen."
            )
        return (
            f"Sun times on {shoot_schedule.shoot_date.isoformat()} at the shoot place, "
            f"in local clock time ({cached_locality.timezone_name}): "
            + "; ".join(sun_event_descriptions)
            + ". Use these for golden hour, sunrise, sunset, and blue hour. They are "
            "for the date and place above, so a change of date or city changes them."
            + missing_events_text
        )

    def _look_up_sun_events_for_schedule(
        self,
        *,
        shoot_schedule: ShootSchedule,
        shoot_date: date,
        observer: Observer,
        timezone_name: str,
    ) -> SunEventLookup:
        """Find the sun events of the shoot date, and of the next date when the window runs past midnight.

        A window such as 22:00 to 01:00 includes the sunset at 00:02 on the next
        date, and Astral gives that sunset to the next date, so the tool must
        search it too or Claude says there is no sunset. A schedule with no
        clock times has no window to cross midnight, so only its date is searched.

        Args:
            shoot_schedule: The confirmed schedule, for its clock times.
            shoot_date: The schedule's shoot date.
            observer: The place the sun is seen from.
            timezone_name: IANA timezone of the shoot city.

        Returns:
            The events in the window's dates and each event that does not happen.
        """
        shoot_window = read_shoot_window(shoot_schedule=shoot_schedule)
        if shoot_window is None:
            return look_up_sun_events_for_dates(
                observer=observer,
                timezone=ZoneInfo(timezone_name),
                event_dates=[shoot_date],
            )
        shoot_day = build_shoot_day_from_window(
            shoot_chart_window=build_shoot_chart_window(
                latitude=observer.latitude,
                longitude=observer.longitude,
                timezone_name=timezone_name,
                shoot_date=shoot_date,
                shoot_window=shoot_window,
            )
        )
        return SunEventLookup(
            events=shoot_day.events, missing_events=shoot_day.missing_events
        )

    def _propose_schedule_change(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Store the proposed change and tell Claude what the user will see.

        Args:
            session_turn_tools: The message whose plan the change is for.
            tool_input: The `ShootScheduleChange` with the fields to change. Null
                fields keep their current value, and `removes_place_name` drops
                the named landmark.

        Returns:
            A sentence that states the complete proposed schedule and says that
            the user must press Approve.

        Raises:
            ToolRefused: The session has no plan, there is no confirmed schedule, a
                search is running, the place was not found, or nothing would
                change.
        """
        assert isinstance(tool_input, ShootScheduleChange)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        try:
            proposal = self._plan_service.propose_schedule_change(
                plan_id=plan_id,
                session_id=session_turn_tools.session_id,
                shoot_schedule_change=tool_input,
            )
        except ScheduleChangeRejected as rejection:
            raise ToolRefused(detail=rejection.detail) from rejection
        session_turn_tools.proposals_to_show.append(proposal)
        proposed_schedule_json = proposal.shoot_schedule.model_dump_json(
            exclude_none=True, exclude=proposal.shoot_schedule.false_flags_to_leave_out
        )
        return (
            "Proposal stored. The user will see a card with the complete schedule "
            f"{proposed_schedule_json} and an Approve button. Nothing changes until "
            "they press Approve. Tell them briefly what you proposed and ask them to "
            "review it."
        )

    def _save_gear(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Store a gear card for each complete item and tell Claude what the person will see.

        The cards are placed in the session after Claude answers, in
        `finish_work_left_by_tools`, because a turn stored between a tool call
        and its result makes the Messages API reject the session. Items that still
        miss a fact get no card, and the result tells Claude what to ask.

        The tool is not strict, because the three nested mention lists hold
        more nullable fields than the API allows across strict tools.
        `GearMentions` still checks the arguments, and a mistake goes back to
        Claude as an error result.

        Args:
            session_turn_tools: The message whose session shows the cards.
            tool_input: The `GearMentions` of the person's latest message.

        Returns:
            The cards that will be shown and the facts still missing.

        Raises:
            ToolRefused: The session belongs to a plan.
        """
        assert isinstance(tool_input, GearMentions)
        if session_turn_tools.plan_id is not None:
            raise ToolRefused(detail=PLAN_SESSION_GEAR_REFUSAL)
        gear_cards_offer = self._gear_service.propose_gear_cards(
            person_id=session_turn_tools.person_id,
            session_id=session_turn_tools.session_id,
            gear_mentions=tool_input,
        )
        session_turn_tools.gear_proposals_to_show.extend(
            gear_cards_offer.gear_proposals
        )
        return _build_save_gear_result_text(gear_cards_offer=gear_cards_offer)

    def _get_plan_gear(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Describe the person's gear and the plan's kit list so Claude can suggest from them.

        Args:
            session_turn_tools: The message whose plan and person are read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The owned gear by name, then every row on the plan with its status.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        return self._plan_gear_service.describe_plan_gear_context(
            plan_id=plan_id, person_id=session_turn_tools.person_id
        )

    def _suggest_plan_gear(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Store Claude's gear suggestions on the plan and say what was stored and what was skipped.

        The tool is not strict, because the suggestion schema holds more
        nullable fields than the API allows across strict tools.
        `PlanGearSuggestions` still checks the arguments, and a mistake goes
        back to Claude as an error result.

        Args:
            session_turn_tools: The message whose plan and person the items are for.
            tool_input: The `PlanGearSuggestions` Claude passed.

        Returns:
            The items now waiting on the Kit tab, the reason for each skipped
            item, and a warning for each lens that fits no body on the plan.

        Raises:
            ToolRefused: The session has no plan.
        """
        assert isinstance(tool_input, PlanGearSuggestions)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        suggestion_outcome = self._plan_gear_service.suggest_plan_gear(
            plan_id=plan_id,
            person_id=session_turn_tools.person_id,
            suggestions=tool_input.suggestions,
        )
        result_lines = [
            (
                f"{len(suggestion_outcome.stored_gear)} item(s) now wait on the Kit tab "
                "for the person to accept or dismiss."
            )
        ]
        result_lines.extend(
            f"Stored: {stored_gear.display_name} ({stored_gear.gear_source})."
            for stored_gear in suggestion_outcome.stored_gear
        )
        result_lines.extend(
            f"Skipped: {skipped_reason}"
            for skipped_reason in suggestion_outcome.skipped_reasons
        )
        result_lines.extend(
            f"Warning: {fit_warning}" for fit_warning in suggestion_outcome.fit_warnings
        )
        return "\n".join(result_lines)

    def _describe_light_and_place_for_plan(self, *, plan: Plan) -> str:
        """Describe the shoot day's sun times and the approved location, for a tool that plans around the light.

        `get_shot_context` and the shoot-day schedule's context both start with this,
        so Claude plans from the same sun times and the same place the sun
        chart and `get_shoot_schedule` show.

        Args:
            plan: The plan whose light and place are described.

        Returns:
            The sun times (or the sentence that they are unavailable) and the
            approved location (or the sentence that none is approved).
        """
        if not _has_confirmed_schedule(plan=plan):
            return "No confirmed shoot schedule yet, so the sun times are not known."
        sun_times_text = self._describe_sun_times_for_plan(plan=plan)
        return f"{sun_times_text}\n{_describe_approved_location(plan=plan)}"

    def _get_day_context(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Describe the shoot window, the sun times, the place, the schedule, and the shots so Claude can plan the day.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The confirmed shoot window, the sun times and approved location,
            then every schedule block with its location, the setups, and the shots.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        window_text = _describe_confirmed_shoot_window(plan=plan)
        light_and_place_text = self._describe_light_and_place_for_plan(plan=plan)
        timeline_context_text = self._timeline_service.describe_timeline_context(
            plan_id=plan_id
        )
        return f"{window_text}\n{light_and_place_text}\n\n{timeline_context_text}"

    def _suggest_day_timeline(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Store Claude's schedule suggestions and say what was stored, skipped, and overlapping.

        The tool is not strict, because the suggestion schema holds more
        nullable fields than the API allows across strict tools.
        `TimelineSuggestions` still checks the arguments, and a mistake goes
        back to Claude as an error result.

        Args:
            session_turn_tools: The message whose plan the blocks are for.
            tool_input: The `TimelineSuggestions` Claude passed.

        Returns:
            The blocks now waiting on the Shoot Day tab, each skipped reason
            (including a shot or setup that was not found), and each overlap
            warning.

        Raises:
            ToolRefused: The session has no plan.
        """
        assert isinstance(tool_input, TimelineSuggestions)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        suggestion_outcome = self._timeline_service.suggest_timeline_entries(
            plan_id=plan_id, suggestions=tool_input.entries
        )
        result_lines = [
            (
                f"{len(suggestion_outcome.stored_entries)} block(s) now wait on the Shoot Day tab "
                "for the person to accept or dismiss."
            )
        ]
        result_lines.extend(
            f"Stored: {stored_description}."
            for stored_description in suggestion_outcome.stored_descriptions
        )
        result_lines.extend(
            f"Skipped: {skipped_reason}"
            for skipped_reason in suggestion_outcome.skipped_reasons
        )
        result_lines.extend(
            f"Warning: {overlap_warning}"
            for overlap_warning in suggestion_outcome.overlap_warnings
        )
        return "\n".join(result_lines)

    def _get_plan_references(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Describe the plan's mood board by caption, so Claude can use the look the person wants.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            One numbered line per reference, or a sentence saying the board is empty.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        return self._plan_reference_service.describe_references_for_claude(
            plan_id=plan_id
        )

    def _get_shot_context(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Describe the light, the place, the kit, and the shots of the plan so Claude can plan shots.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The sun times and approved location, then the kit list and every
            shot with its status, then where shots and setups sit on the
            Shoot Day schedule, then the mood board captions.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        light_and_place_text = self._describe_light_and_place_for_plan(plan=plan)
        shot_context_text = self._shot_service.describe_shot_context(plan_id=plan_id)
        shot_schedule_text = self._timeline_service.describe_shot_schedule(
            plan_id=plan_id
        )
        mood_board_text = self._plan_reference_service.describe_references_for_claude(
            plan_id=plan_id
        )
        return (
            f"{light_and_place_text}\n\n{shot_context_text}\n\n{shot_schedule_text}\n\n"
            f"Mood board:\n{mood_board_text}"
        )

    def _suggest_shots(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Store Claude's shot suggestions on the plan and say what was stored and what was skipped.

        The tool is not strict, because the suggestion schema holds more
        nullable fields than the API allows across strict tools.
        `ShotSuggestions` still checks the arguments, and a mistake goes back
        to Claude as an error result.

        Args:
            session_turn_tools: The message whose plan the shots are for.
            tool_input: The `ShotSuggestions` Claude passed.

        Returns:
            The shots now waiting on the Shots tab, each skipped reason, and a
            note for each kit item Claude named that is not on the plan.

        Raises:
            ToolRefused: The session has no plan.
        """
        assert isinstance(tool_input, ShotSuggestions)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        suggestion_outcome = self._shot_service.suggest_shots(
            plan_id=plan_id, suggestions=tool_input.suggestions
        )
        result_lines = [
            (
                f"{len(suggestion_outcome.stored_shots)} shot(s) now wait on the Shots tab "
                "for the person to accept or dismiss."
            )
        ]
        result_lines.extend(
            f"Stored: {stored_shot.title}."
            for stored_shot in suggestion_outcome.stored_shots
        )
        result_lines.extend(
            f"Skipped: {skipped_reason}"
            for skipped_reason in suggestion_outcome.skipped_reasons
        )
        result_lines.extend(
            f"Note: {unmatched_gear_note}"
            for unmatched_gear_note in suggestion_outcome.unmatched_gear_notes
        )
        result_lines.extend(
            f"Note: {created_group_note}"
            for created_group_note in suggestion_outcome.created_group_notes
        )
        return "\n".join(result_lines)

    def _get_shoot_location(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Return the approved place of the plan, or say that none is approved.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The place name, borough, neighborhood, label, and coordinates as
            JSON, or a sentence saying no location is approved yet. A field
            the place does not have is left out.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        return _describe_approved_location(plan=plan)

    def _get_plan_description(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Return the description the person wrote for the plan, or say there is none.

        Args:
            session_turn_tools: The message whose plan is read.
            tool_input: Unused. The tool takes no arguments.

        Returns:
            The description as plain text, or a sentence saying the plan has no
            description yet.

        Raises:
            ToolRefused: The session has no plan.
        """
        del tool_input
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        if plan.description_text == "":
            return "The plan has no description yet."
        return plan.description_text

    def _offer_choices(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Remember the options, to show their card after Claude answers.

        Each schedule option is stored as its own `proposed` schedule version,
        so pressing Apply on that option approves it with no second card.

        Args:
            session_turn_tools: The message whose plan the options are for.
            tool_input: The `ChoiceOfferInput` Claude wants to show.

        Returns:
            A sentence that says the card will appear and what Apply does.

        Raises:
            ToolRefused: The session has no plan, or a schedule option cannot be
                proposed, for the reasons `propose_schedule_change` refuses.
        """
        assert isinstance(tool_input, ChoiceOfferInput)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        stored_options: list[ChoiceOption] = []
        for option_input in tool_input.options:
            proposed_shoot_schedule_id = None
            if option_input.schedule_change is not None:
                try:
                    proposal = self._plan_service.propose_schedule_change(
                        plan_id=plan_id,
                        session_id=session_turn_tools.session_id,
                        shoot_schedule_change=option_input.schedule_change,
                    )
                except ScheduleChangeRejected as rejection:
                    raise ToolRefused(
                        detail=f"Option {option_input.chip_label!r}: {rejection.detail}"
                    ) from rejection
                proposed_shoot_schedule_id = proposal.shoot_schedule_id
            stored_options.append(
                ChoiceOption(
                    chip_label=option_input.chip_label,
                    content=option_input.content,
                    reply_text=option_input.reply_text,
                    proposed_shoot_schedule_id=proposed_shoot_schedule_id,
                )
            )
        session_turn_tools.choice_offers_to_show.append(
            ChoiceOffer(title=tool_input.title, options=stored_options)
        )
        return (
            "The user will see a card with these options after your answer. Pressing "
            "Apply on a schedule option saves that change at once, and pressing Apply on "
            "a reply option sends its reply_text as their next message. Ask your question "
            "in your answer and do not list the options again."
        )

    def _revise_location_options(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Replace the pending location cards after Claude answers, or start a new search.

        Cards still waiting for approval are replaced with new ones built from
        the user's words. When there is nothing to replace, because the cards
        here were approved or are outdated, the request is a new search, and
        it goes through the same rule `scout_locations` uses. Claude cannot see
        whether the cards were approved, so it often calls this tool first.
        Answering the request here, instead of refusing and making Claude call
        `scout_locations` next, saves one model call.

        Args:
            session_turn_tools: The message whose session holds the cards.
            tool_input: The `ReviseLocationOptionsInput` with what the user wants.

        Returns:
            A sentence for Claude: new cards will be built after the reply, or
            what happened to the new search.

        Raises:
            ToolRefused: The session has no plan, a search is already running, or
                the plan has no confirmed schedule.
        """
        assert isinstance(tool_input, ReviseLocationOptionsInput)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        if plan.location_search_in_progress:
            raise ToolRefused(
                detail="A location search is running. Ask the user to wait until it finishes."
            )
        session_cards_await_approval = self._plan_service.session_cards_await_approval(
            plan=plan, session_id=session_turn_tools.session_id
        )
        if not session_cards_await_approval:
            return self._search_here_or_offer_new_session_button(
                session_turn_tools=session_turn_tools,
                plan=plan,
                user_request=tool_input.user_request,
            )
        session_turn_tools.location_revision_requests.append(tool_input.user_request)
        return (
            "Understood. New location cards will be built from that request right "
            "after your reply. Tell the user briefly that you are looking for new options."
        )

    def _scout_locations(
        self, *, session_turn_tools: SessionTurnTools, tool_input: BaseModel
    ) -> str:
        """Queue a location search in this session, or a button that opens a new session for it.

        Which of the two happens is decided by
        `_search_here_or_offer_new_session_button`, the rule this tool shares with
        `revise_location_options`.

        Args:
            session_turn_tools: The message whose session gets the cards or the button.
            tool_input: The `ScoutLocationsInput` with what the user wants.

        Returns:
            A sentence for Claude: either the cards will be built after the
            reply, or a button that opens a new session is shown under the reply.

        Raises:
            ToolRefused: The session has no plan, a search is running, or the plan
                has no confirmed schedule.
        """
        assert isinstance(tool_input, ScoutLocationsInput)
        plan_id = _require_plan_id(session_turn_tools=session_turn_tools)
        plan = self._plan_service.get_plan(plan_id=plan_id)
        if plan.location_search_in_progress:
            raise ToolRefused(
                detail="A location search is running. Ask the user to wait until it finishes."
            )
        return self._search_here_or_offer_new_session_button(
            session_turn_tools=session_turn_tools,
            plan=plan,
            user_request=tool_input.user_request,
        )

    def _search_here_or_offer_new_session_button(
        self, *, session_turn_tools: SessionTurnTools, plan: Plan, user_request: str
    ) -> str:
        """Queue a new location search in this session, or a "Scout in a new session" button.

        A session holds one set of location cards. A session with no cards gets the
        search, which runs once Claude has answered, because the search makes
        model calls of its own and cannot run in the middle of a tool call.
        `finish_work_left_by_tools` runs it. A session that already has cards
        cannot hold a second set, and a new session is not opened on its own
        either, because a session that appears without the user asking is
        confusing. Instead the session gets a button under Claude's answer,
        holding the user's words. The user presses it when they choose, and
        the new session's search uses those words.

        Both `scout_locations` and `revise_location_options` call this, so the
        rule for where a new search goes lives in one place.

        Args:
            session_turn_tools: The message whose session gets the search or the button.
            plan: The session's plan, already read by the calling tool.
            user_request: What the user wants the location to be like, in their words.

        Returns:
            A sentence for Claude that says which of the two will happen.

        Raises:
            ToolRefused: The plan has no confirmed schedule to search with.
        """
        if plan.plan_status not in LOCATION_SEARCH_STAGES:
            raise ToolRefused(
                detail="The plan has no confirmed schedule to search with yet."
            )
        session_has_location_cards = self._plan_service.session_has_location_cards(
            plan=plan, session_id=session_turn_tools.session_id
        )
        if session_has_location_cards:
            session_turn_tools.new_session_scout_offer = NewSessionScoutOffer(
                user_request=user_request
            )
            return (
                "This session already has a set of location cards, and a session holds "
                "one set, so the search will not run here. A 'Scout in a new session' "
                "button is shown under your reply. Pressing it opens a new session "
                "and searches there with the user's request. Tell the user briefly "
                "to press it when they are ready. Do not tell them to find another "
                "button."
            )
        session_turn_tools.location_scout_request = user_request
        return (
            "Understood. Location cards will be built in this session right after your "
            "reply. Tell the user briefly that you are looking for options and that "
            "nothing about the plan changes until they approve one."
        )

    def _run_location_searches(
        self, *, session_turn_tools: SessionTurnTools, session: AgentSession
    ) -> None:
        """Run the location search and the card revisions the tools queued.

        A failed search does not raise. The plan service restores the plan
        row, and the session gets a sentence saying the search failed, so the
        user is not left waiting for cards that will not come.

        Args:
            session_turn_tools: The tools of this message, holding the queued searches.
            session: The session's message list.
        """
        plan_id = session_turn_tools.plan_id
        if plan_id is None:
            return
        if session_turn_tools.location_scout_request is not None:
            try:
                self._plan_service.build_location_options(
                    plan_id=plan_id,
                    session_id=session_turn_tools.session_id,
                    user_request=session_turn_tools.location_scout_request,
                )
            except Exception:
                logger.exception(msg=f"Location search failed for plan {plan_id}")
                self._append_visible_assistant_text(
                    session=session, text=LOCATION_SCOUT_FAILED_MESSAGE
                )
        for user_request in session_turn_tools.location_revision_requests:
            try:
                self._plan_service.revise_location_options(
                    plan_id=plan_id,
                    session_id=session_turn_tools.session_id,
                    user_message=user_request,
                )
            except Exception:
                logger.exception(msg=f"Location revision failed for plan {plan_id}")
                self._append_visible_assistant_text(
                    session=session, text=LOCATION_REVISION_FAILED_MESSAGE
                )

    def _append_gear_cards(
        self, *, session: AgentSession, gear_proposals: list[GearProposal]
    ) -> None:
        """Store the session turn that places the gear cards of one message.

        The turn is a pointer, kind `gear_proposals`, with the card ids in its
        payload. Each card reads its state from its `planner.gear_proposal`
        row, because the state changes when a button is pressed and a stored
        turn is not edited. `content` lists the cards in words, so Claude reads
        them when the session is replayed.

        Args:
            session: The session's message list.
            gear_proposals: The cards stored for this message.
        """
        gear_proposal_ids = [
            str(gear_proposal.gear_proposal_id) for gear_proposal in gear_proposals
        ]
        card_descriptions_text = _join_gear_card_descriptions(
            gear_proposals=gear_proposals
        )
        self._agent_service.append_message(
            session=session,
            role="assistant",
            is_visible_to_user=True,
            content="Gear cards shown to the person: " + card_descriptions_text,
            message_kind="gear_proposals",
            message_payload={"gear_proposal_ids": gear_proposal_ids},
        )

    def _append_visible_assistant_text(
        self, *, session: AgentSession, text: str
    ) -> None:
        """Store a sentence the application wrote as a visible assistant turn.

        Args:
            session: The session's message list.
            text: The sentence the user reads.
        """
        self._agent_service.append_message(
            session=session,
            role="assistant",
            is_visible_to_user=True,
            content=text,
        )


def build_tool_definitions(
    *, session_tools: list[SessionTool]
) -> list[dict[str, object]]:
    """Build the `tools` list of a request: the tool search tool, then every `SessionTool`.

    Every definition is sent on every request, deferred ones included, because
    the API needs them to run the search and to show Claude a tool it found.
    The search tool itself is never deferred, and the API rejects a request in
    which every tool is. Each schema is closed, so Claude may send only the
    listed fields, and the arguments are validated with the same Pydantic
    model again before the handler runs.

    Args:
        session_tools: The tools of one message, in the order Claude sees them.

    Returns:
        The tool definitions for `messages.create`.
    """
    tool_definitions: list[dict[str, object]] = [TOOL_SEARCH_TOOL_DEFINITION]
    for session_tool in session_tools:
        tool_definition: dict[str, object] = {
            "name": session_tool.name,
            "description": session_tool.description,
            "input_schema": forbid_extra_properties(
                node=build_tool_input_schema(input_model=session_tool.input_model)
            ),
            "strict": session_tool.is_strict,
        }
        if session_tool.is_deferred:
            tool_definition["defer_loading"] = True
        tool_definitions.append(tool_definition)
    return tool_definitions


def _build_save_gear_result_text(*, gear_cards_offer: GearCardsOffer) -> str:
    """Write the `save_gear` result: the cards the person will see, then the facts still missing.

    Claude answers from this text, so it says plainly that nothing is saved
    until the person presses a button, and that a missing fact must be asked
    before the item can get a card.

    Args:
        gear_cards_offer: The cards stored and the issues found.
    """
    result_parts: list[str] = []
    if gear_cards_offer.gear_proposals:
        card_descriptions_text = _join_gear_card_descriptions(
            gear_proposals=gear_cards_offer.gear_proposals
        )
        result_parts.append(
            "The person will see these cards: "
            + card_descriptions_text
            + ". Nothing is saved until they press Save or Unarchive on a card, and "
            "they can change the count on a Save card. Tell them briefly to review "
            "the cards. Never say the gear is saved."
        )
    if gear_cards_offer.issues:
        issue_lines = [f"- {issue.describe()}" for issue in gear_cards_offer.issues]
        result_parts.append(
            "These items need more facts before they get a card. Ask one short "
            "question that covers all of them, then call save_gear again with only "
            "those items and the answers:\n" + "\n".join(issue_lines)
        )
    return "\n".join(result_parts)


def _join_gear_card_descriptions(*, gear_proposals: list[GearProposal]) -> str:
    """Describe each gear card in words and join them with semicolons.

    The stored `gear_proposals` turn and the `save_gear` result both list the
    cards this way, so the session Claude replays later names the cards with the
    same words Claude read in the tool result.
    """
    card_descriptions = [
        describe_gear_proposal(gear_proposal=gear_proposal)
        for gear_proposal in gear_proposals
    ]
    return "; ".join(card_descriptions)


def _describe_sun_event(*, sun_event: SunEvent, shoot_date: date) -> str:
    """Write one sun event as its label and local clock time, such as "Evening golden hour 18:05 to 18:52".

    Minutes are enough for a shoot window, and an `HH:MM` time is easy for
    Claude to add to or subtract from. Sunrise and sunset are single moments,
    so they have one time; golden hour and blue hour are periods with two. An
    event on the day after the shoot date is marked "(next day)", so Claude
    does not read the sunset at 00:02 as the one before the shoot.
    """
    start_clock_time = sun_event.start.strftime("%H:%M")
    next_day_note = " (next day)" if sun_event.start.date() > shoot_date else ""
    if sun_event.end is None:
        return f"{sun_event.label} {start_clock_time}{next_day_note}"
    end_clock_time = sun_event.end.strftime("%H:%M")
    return f"{sun_event.label} {start_clock_time} to {end_clock_time}{next_day_note}"


def _require_plan_id(*, session_turn_tools: SessionTurnTools) -> UUID:
    """Return the plan id of the message's session, or refuse when the session has none.

    Every session gets every tool, so a plan tool can be called in a general session.
    The refusal tells Claude to start a plan instead.

    Args:
        session_turn_tools: The message whose plan the tool needs.

    Returns:
        The plan the session belongs to.

    Raises:
        ToolRefused: The session has no plan.
    """
    if session_turn_tools.plan_id is None:
        raise ToolRefused(detail=NO_PLAN_REFUSAL)
    return session_turn_tools.plan_id


def _describe_confirmed_shoot_window(*, plan: Plan) -> str:
    """State the confirmed shoot window in local clock time, or say that none is set.

    The Shoot Day schedule keeps the confirmed window as the main shoot time and
    builds the other blocks around it, so Claude must read it in the same local
    clock time the blocks use.

    Args:
        plan: The plan whose confirmed schedule is read.

    Returns:
        A sentence with the window start and end, or the sentence that no
        window is confirmed.
    """
    shoot_schedule = plan.shoot_schedule
    if (
        not _has_confirmed_schedule(plan=plan)
        or shoot_schedule is None
        or shoot_schedule.window_start_local is None
    ):
        return "No confirmed shoot window yet."
    shoot_window = read_shoot_window(shoot_schedule=shoot_schedule)
    if shoot_window is None:
        window_start_text = f"{shoot_schedule.window_start_local:%H:%M}"
        return f"Confirmed shoot window starts at {window_start_text} local time."
    clock_range = format_shoot_window_clock_range(shoot_window=shoot_window)
    return f"Confirmed shoot window: {clock_range} local time."


def _describe_approved_location(*, plan: Plan) -> str:
    """Describe the approved place of a plan as JSON, or say that none is approved.

    Both `get_shoot_location` and the light-and-place context of the planning
    tools read the place through this one function, so they state it in the
    same words.

    Args:
        plan: The plan whose approved location is described.

    Returns:
        The place name, borough, neighborhood, label, and coordinates as JSON
        (a field the place does not have is left out), or a sentence saying no
        location is approved yet.
    """
    if plan.shoot_location is None or plan.location_approved_at is None:
        return f"No location approved yet. Plan stage: {plan.plan_status}."
    location_fields = {
        "name": plan.shoot_location.location_name,
        "sublocality": plan.shoot_location.sublocality,
        "neighborhood": plan.shoot_location.neighborhood,
        "label": plan.shoot_location.label,
        "latitude": plan.shoot_location.latitude,
        "longitude": plan.shoot_location.longitude,
    }
    return "Approved location: " + json.dumps(
        obj={key: value for key, value in location_fields.items() if value is not None}
    )


def _has_confirmed_schedule(*, plan: Plan) -> bool:
    """Say whether the plan has a confirmed schedule a tool can read or change.

    A plan at the `shoot_schedule` stage is still collecting its first
    schedule, and a schedule that is not `confirmed` is a draft, so neither
    counts.

    Args:
        plan: The stored plan.

    Returns:
        True when the plan is past the `shoot_schedule` stage and its current
        schedule is `confirmed`.
    """
    return (
        plan.plan_status != "shoot_schedule"
        and plan.shoot_schedule_status == "confirmed"
    )
