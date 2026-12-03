// These types match the JSON from FastAPI. A field here is a value the API
// returns. Components render these fields. They do not invent a city, a
// location name, or a plan.

import type { NoteEditorState } from "./planNoteTypes.ts"

// The stage a plan is in. "shoot_schedule" is the user giving the date, time,
// subject, and city before the first confirmation. A plan never goes back to it.
// "location_scouting" is the schedule confirmed and a location being picked,
// including while the card search runs.
// "draft_submitted" is location cards ready. "approved" and "failed" are the
// ends. The step inside "shoot_schedule" is `ShootScheduleStatus`.
export type PlanStatus =
  | "shoot_schedule"
  | "location_scouting"
  | "draft_submitted"
  | "approved"
  | "failed"

// Where one version of the shoot schedule is in its own workflow. "proposed" is
// a version Claude proposed in a session, waiting for Approve on its card.
export type ShootScheduleStatus =
  | "started"
  | "gathering_schedule"
  | "schedule_collected"
  | "proposed"
  | "confirmed"
  | "rejected"
  | "failed"

// One screen step, finer than the stored stage. `planStepOf` derives it from
// the stage, the schedule status, and whether a card search is running, so a
// component can pick its layout from one value.
export type PlanStep =
  | "started"
  | "gathering_schedule"
  | "schedule_collected"
  | "schedule_confirmed"
  | "gathering_draft"
  | "draft_submitted"
  | "approved"
  | "failed"

export type WeekdayName =
  | "monday"
  | "tuesday"
  | "wednesday"
  | "thursday"
  | "friday"
  | "saturday"
  | "sunday"

export type RelativeDay = {
  offset_days: number | null
  weekday: WeekdayName | null
  occurrence: "this" | "next" | null
}

export type TimeOfDay = "morning" | "afternoon" | "golden_hour" | "sunset" | "night"

// Which point `SunWindow.end_offset_minutes` counts from. `clock_time` means the
// end is the stated `window_end_local` and the offset is 0.
export type SunWindowEndReference = "event_end" | "shoot_start" | "clock_time"

// `golden_hour` and `blue_hour` mean the user did not say morning or evening, so
// the window has no clock times until they answer.
export type SunWindowEventKind = SunEventKind | "golden_hour" | "blue_hour"

// A shoot window tied to one sun event, such as "30 minutes before evening
// golden hour until 30 minutes after it". The backend works out
// `window_start_local` and `window_end_local` from it, and works them out again
// when the day or the city changes. `start_offset_minutes` counts from the
// start of the event (negative is before it). `end_offset_minutes` counts from
// the point `end_offset_from` names: the end of the event (positive is after
// it), or the shoot start, where it is the length of the shoot. When the end is
// a stated clock time, only the start is worked out from the sun. A bare
// `sunrise` or `sunset` window (offsets 0 and 0 from `event_end`) covers the light
// around the moment, from the start of blue hour to the end of golden hour.
export type SunWindow = {
  sun_event: SunWindowEventKind
  start_offset_minutes: number
  end_offset_minutes: number
  end_offset_from: SunWindowEndReference
}

// `window_start_local` and `window_end_local` are clock times with no date, read
// against `shoot_date`. `window_starts_next_day` is true when the start is on the
// day after `shoot_date`: near the Arctic in summer, sunset on the evening of
// 21 June is at 00:02 on 22 June. The server sets it only when it works the start
// out from the sun, and resets it to false when a person types the times. An end
// clock time at or before the start is on the day after the start.
// `shootWindowMinuteRange` in `schedule/scheduleMinutes.ts` turns the three
// fields into the window's real start and end; every screen reads them from it.
//
// The place fields use Google's address component names, from the most
// specific to the least: `place_name` (a spot such as Brooklyn Bridge),
// `neighborhood` (such as DUMBO), `sublocality` (a borough such as Brooklyn),
// `locality` (the city or town), `administrative_area_level_1` (the state or
// province), and `country`.
export type ShootSchedule = {
  subject: string | null
  place_name: string | null
  neighborhood: string | null
  sublocality: string | null
  locality: string | null
  administrative_area_level_1: string | null
  country: string | null
  shoot_date: string | null
  relative_day: RelativeDay | null
  window_start_local: string | null
  window_end_local: string | null
  window_starts_next_day: boolean
  time_of_day: TimeOfDay | null
  sun_window: SunWindow | null
}

// What the Overview tab sends when the person saves a pencil edit of the
// subject, the date, or the time. A field left out keeps its stored value. The
// two clock times are one window, so they are sent together or not at all, and
// the place is not editable here.
export type ShootScheduleEdit = {
  subject?: string
  // ISO date, such as "2026-11-02", in the shoot city.
  shoot_date?: string
  // 24-hour "HH:MM" clock times with no timezone.
  window_start_local?: string
  window_end_local?: string
}

// One row of `planner.session`: a session with Claude. Every session belongs to a person
// (`person_id`), and it also belongs to a plan (`plan_id`) once a plan is
// started from it. `plan_id` is null while the session is not about a plan. A plan
// has as many sessions as the user opens. The turns of a session are stored under
// `session_id`.
export type Session = {
  session_id: string
  plan_id: string | null
  // The name of the plan in `plan_id`, so the session rail can say which plan a
  // session is about. Null for a session with no plan.
  plan_name: string | null
  person_id: string
  // The title the screen shows. It starts as "New Session" unless the session was
  // opened with a name, and the user can rename it.
  session_name: string
  // True after the user archives the session. A new message is rejected while this is true.
  is_archived: boolean
  created_at: string
  // USD cost of the whole session as a decimal string, shown on its row in the session list.
  cost_usd: string
}

// Which photo the plan screen's hero shows: the city's, the chosen location's,
// the picture the person uploaded, or the default placeholder with no photo. The
// user picks it from the hero's menu and the server stores it on the plan, so
// every view and visit shows the same one.
export type PhotoDisplayMode = "city" | "location" | "custom" | "default"

// One place the user picked from the location cards, as the view
// `planner.shoot_locations` returns it: the stored row plus the place's name
// and photo from its cached place.
export type ShootLocation = {
  shoot_location_id: string
  plan_id: string
  location_name: string
  // The place's borough (such as Brooklyn) and neighborhood (such as DUMBO),
  // or null when the geocoder filed it in none.
  sublocality: string | null
  neighborhood: string | null
  // The place's full address as one line, or null when the geocoder gave none.
  formatted_address: string | null
  label: string | null
  photo_url: string | null
  // The cached place this location points at. Always set: the name and photo
  // above are read from that place.
  poi_id: string
  created_at: string
}

// One pairing in a plan's history: a confirmed schedule and the location that
// went with it. "current" is the one the plan shows. Every other entry is
// "previous", and the user can bring it back.
export type ShootScheduleLocationEntry = {
  shoot_schedule_location_id: string
  plan_id: string
  plan_association: "current" | "previous"
  // When the user approved the location on this pairing, or null.
  location_approved_at: string | null
  // The plan stage this pairing belongs to.
  stage: "location_scouting" | "draft_submitted" | "approved"
  created_at: string
  shoot_schedule_id: string
  shoot_schedule_status: ShootScheduleStatus
  shoot_schedule: ShootSchedule | null
  locality_id: string | null
  poi_id: string | null
  schedule_confirmed_at: string | null
  based_on_shoot_schedule_id: string | null
  // The place on the pairing, or null while scouting is still required.
  shoot_location: ShootLocation | null
}

// A plan as its current pairing shows it. The schedule and the location are
// rows of their own, so an edit adds a version and earlier ones stay as
// history. These fields always describe the current ones.
export type Plan = {
  plan_id: string
  created_at: string
  user_request: string
  // Short title. The insert default is "Untitled" until the first message gives it a title.
  plan_name: string
  plan_status: PlanStatus
  shoot_schedule_id: string
  // Where the current schedule version is in its own workflow.
  shoot_schedule_status: ShootScheduleStatus
  shoot_schedule: ShootSchedule | null
  // The confirmed version the current schedule was copied from, set after an
  // approved change. Null for the plan's first version.
  based_on_shoot_schedule_id: string | null
  // When the user confirmed the current schedule version, or null.
  schedule_confirmed_at: string | null
  shoot_schedule_location_id: string
  // The place on the current pairing, or null while scouting is still required.
  shoot_location: ShootLocation | null
  // When the user approved that place, or null.
  location_approved_at: string | null
  // Text of Claude's last assistant turn when the schedule status is "gathering_schedule".
  // The API fills this from planner.message. It is not a stored column.
  follow_up_question: string | null
  // How many times Claude has asked for a missing shoot schedule.
  schedule_follow_ups_asked: number
  locality_id: string | null
  poi_id: string | null
  // The full address of the landmark the schedule names, or null when it names
  // none. It lets the Overview show the address before a location is approved.
  place_formatted_address: string | null
  failure_reason: string | null
  // Why the current schedule version failed, or why the current pairing's card search failed.
  schedule_failure_reason: string | null
  scouting_failure_reason: string | null
  location_search_in_progress: boolean
  // True after the user archives the plan. A new message is rejected while this is true.
  is_archived: boolean
  // True once the shoot window has ended in the shoot city's timezone (or the shoot
  // day has ended, when no end time is known). The database computes it on every read.
  is_past: boolean
  photo_display_mode: PhotoDisplayMode
  // True when moving or resizing a scheduled shot on the Shoot Day chart also
  // shifts the later shots in its row. False asks first. Saved per plan.
  ripple_shots: boolean
  // The plan's optional description: the rich-text editor state, and the same
  // text as plain text. The state is null and the text is an empty string while
  // the plan has no description. The Overview draws it under the hero and the
  // PDF prints it on the cover, under the shoot facts.
  description_json: NoteEditorState | null
  description_text: string
  // Goes up by one on every description save. The description editor sends the
  // revision it opened, and the API answers 409 when another tab saved first.
  description_revision: number
  // The two photos the hero can show. Not columns on planner.plan: the API
  // fills them from the cached city and the chosen place once the schedule is
  // confirmed. Null when no photo was found. `place_photo_url` is also null
  // on a city plan until the user approves a location card.
  city_photo_url: string | null
  place_photo_url: string | null
  // The picture the person uploaded for the hero, kept at its own shape, and
  // when it was uploaded. Both are null while the plan has none. The URL changes
  // on every upload, so the browser never shows an old cached picture.
  custom_image_url: string | null
  custom_image_updated_at: string | null
  // The plan's sessions, oldest first. Not a column on planner.plan. The API fills
  // it from planner.session so the screen knows which `session_id` to open.
  sessions: Session[]
}

// A plan as the plans list returns it: the fields the list shows. The plan's
// sessions and description, and all of its chosen location but the name (the list
// searches by it), are left out because they are the biggest fields. The plan's
// own page loads the whole `Plan`. A `Plan` can stand in wherever a `PlanListItem`
// is expected, so a list entry can be replaced by the plan an edit returns.
export type PlanListItem = Omit<Plan, "sessions" | "description_json" | "description_text" | "shoot_location"> & {
  shoot_location: Pick<ShootLocation, "location_name"> | null
}

// Another shoot of the same person on the same day, as `GET /plans/{id}/same-day-plans`
// returns it. The warning names it and links to it, so only those fields are here.
export type SameDayPlan = {
  plan_id: string
  plan_name: string
  // Clock times in the shoot city, or null when the plan has none yet.
  window_start_local: string | null
  window_end_local: string | null
  // True when the start is on the day after the shoot date (see `ShootSchedule`).
  window_starts_next_day: boolean
}

// The most plain-text characters a plan's description may have, as the server
// counts them (`DESCRIPTION_TEXT_MAX_CHARACTERS` in `plan_description_models.py`).
export const MAX_PLAN_DESCRIPTION_LENGTH = 10000

// What saving the plan's description sends: the revision the editor opened, the
// whole editor state, and the same content as plain text. Blank text removes the
// description.
export type PlanDescriptionUpdate = {
  base_description_revision: number
  description_json: NoteEditorState
  description_text: string
}

export type LocationOptionCard = {
  location_option_id: string
  position: number
  location_option_name: string | null
  // The place's borough (such as Brooklyn) and neighborhood (such as DUMBO),
  // or null when the geocoder filed it in none.
  sublocality: string | null
  neighborhood: string | null
  label: string | null
  match_bullets: string[]
  photo_url: string | null
  selection_status: "pending" | "approved" | null
  card_state: "ready" | "unresolved"
  // True when the plan's schedule now names a different city, borough,
  // neighborhood, or landmark than the one this card was found for. The card is
  // shown dimmed and cannot be used.
  is_outdated: boolean
}

// One stored turn. `message_id` only grows, so it is also the order of the
// turns. `content` is the string or the blocks sent to Claude.
// `input_tokens`, `output_tokens`, and `agent_model_id` are empty on a
// user turn. The model id is the Bedrock model billed for that assistant call.
export type PlanContentBlock = {
  type: string
  text?: string
}

// How the session draws a stored turn. `text` is an ordinary bubble. Each other
// kind has its own layout and reads `message_payload`.
export type MessageKind =
  | "text"
  | "shoot_schedule_confirmed"
  | "location_options_intro"
  | "shoot_schedule_proposal"
  | "choice_options"
  | "new_session_scout_offer"
  | "gear_proposals"

// The payload of a "new_session_scout_offer" turn. The user asked for a new
// location in a session that already has cards, and a session holds one set. The
// turn shows a button that opens a new session and searches there with these words.
export type NewSessionScoutOffer = {
  user_request: string
}

// One option on a "choice_options" card. A schedule option has a
// `proposed_shoot_schedule_id`, and Apply approves that proposed schedule
// version at once. A reply option has a `reply_text`, and Apply sends it as the
// user's next message. Exactly one of the two is set.
export type ChoiceOption = {
  chip_label: string
  content: string
  reply_text: string | null
  proposed_shoot_schedule_id: string | null
}

// The payload of a "choice_options" turn: the options Claude offered.
export type ChoiceOffer = {
  title: string | null
  options: ChoiceOption[]
}

// The payload of a "shoot_schedule_proposal" turn. It only points at the
// proposed schedule version. The version itself is in
// `SessionDetail.shoot_schedule_proposals`.
export type ShootScheduleProposalPointer = {
  proposed_shoot_schedule_id: string
}

// A schedule version Claude proposed in a session. Nothing changes on the plan
// until the user approves it, which makes this same version the plan's
// confirmed schedule. `shoot_schedule` is the complete schedule that would be
// saved, not only the fields that differ. `shoot_schedule_status` is
// "proposed" while the card waits and "confirmed" once approved.
export type ShootScheduleProposal = {
  shoot_schedule_id: string
  proposed_in_session_id: string
  shoot_schedule: ShootSchedule
  locality_id: string
  poi_id: string | null
  shoot_schedule_status: ShootScheduleStatus
  created_at: string
  confirmed_at: string | null
}

// The payload of a "gear_proposals" turn. It only points at the cards. The
// cards themselves are in `SessionDetail.gear_proposals`, because a card's state
// changes when its button is pressed and a stored turn is not edited.
export type GearProposalPointer = {
  gear_proposal_ids: string[]
}

export type GearType = "camera" | "lens" | "mount_adapter"

// What a gear card offers and what happened to it. `save_offered` shows a
// count and a Save button and becomes `saved`. `unarchive_offered` shows an
// Unarchive button for an item the person archived and becomes `unarchived`.
// `already_owned` has no button.
export type GearCardState =
  | "save_offered"
  | "saved"
  | "unarchive_offered"
  | "unarchived"
  | "already_owned"

// What one gear card shows. One shape serves cameras, lenses, and adapters,
// so a field that does not apply to the gear type is null. For an adapter,
// `mount_name` is the lens side and `to_mount_name` the body side.
export type GearCardDetails = {
  display_name: string
  maker: string | null
  model: string | null
  mount_name: string | null
  to_mount_name: string | null
  crop_factor: number | null
  focal_length_min_mm: number | null
  focal_length_max_mm: number | null
  max_aperture: number | null
  focal_multiplier: number | null
  keeps_autofocus: boolean | null
}

// One gear card Claude showed in a session with no plan. Nothing changes in the
// person's gear until they press its button. `item_id` is null for a product
// the catalog does not have until Save adds it. `quantity` is the count the
// card starts at, or the count the person saved.
export type GearProposal = {
  gear_proposal_id: string
  session_id: string
  gear_type: GearType
  item_id: string | null
  gear_details: GearCardDetails
  card_state: GearCardState
  quantity: number
  created_at: string
  resolved_at: string | null
}

// What every owned item carries: how many the person has, whether it is their
// default of its gear type, and whether they archived it. An archived item is
// shown greyed out and counts as not owned, so it fits no body.
type OwnedItemFlags = {
  quantity: number
  is_default: boolean
  is_archived: boolean
}

// A camera body the person owns. `crop_factor` is 1 for full frame.
export type OwnedCamera = OwnedItemFlags & {
  item_id: string
  maker: string
  model: string
  mount_id: string
  mount_name: string
  crop_factor: number
}

// A lens the person owns, in one mount. `filter_thread_mm` is null for every
// lens until the catalog has a source for it.
export type OwnedLens = OwnedItemFlags & {
  item_id: string
  maker: string
  model: string
  mount_id: string
  mount_name: string
  crop_factor: number | null
  focal_length_min_mm: number
  focal_length_max_mm: number
  max_aperture: number
  filter_thread_mm: number | null
}

// A mount adapter the person owns, from the lens side to the body side.
export type OwnedMountAdapter = OwnedItemFlags & {
  item_id: string
  maker: string | null
  model: string | null
  from_mount_id: string
  from_mount_name: string
  to_mount_id: string
  to_mount_name: string
  focal_multiplier: number
  keeps_autofocus: boolean | null
}

// One owned lens that can go on one owned body. `mount_adapter_item_ids` is
// empty when the lens has the body's mount, and lists the owned adapters that
// join the two mounts otherwise. The backend works this out, so the screen
// never repeats the mount rule.
export type CameraLensFit = {
  camera_item_id: string
  lens_item_id: string
  mount_adapter_item_ids: string[]
}

// How many of the person's plans and shots use one owned item. The Gear page
// reads it before an archive, because archiving removes the item from them.
export type OwnedGearUsage = {
  plan_count: number
  shot_count: number
}

// Everything the person owns, archived items included, with the fits.
export type GearInventory = {
  cameras: OwnedCamera[]
  lenses: OwnedLens[]
  mount_adapters: OwnedMountAdapter[]
  camera_lens_fits: CameraLensFit[]
}

export type PlanMessage = {
  message_id: number
  message_role: "user" | "assistant"
  content: string | PlanContentBlock[]
  input_tokens: number | null
  output_tokens: number | null
  agent_model_id: string | null
  is_visible_to_user: boolean
  message_kind: MessageKind
  // For "shoot_schedule_confirmed", the schedule the user confirmed. For
  // "shoot_schedule_proposal", the id of the proposed schedule version to draw. For
  // "choice_options", the options to draw. For "new_session_scout_offer", the
  // words the new session's search uses. For "gear_proposals", the ids of the
  // gear cards to draw. Null for other kinds.
  message_payload:
    | ShootSchedule
    | ShootScheduleProposalPointer
    | ChoiceOffer
    | NewSessionScoutOffer
    | GearProposalPointer
    | null
  created_at: string
}

// Token totals and USD cost for one plan. `cost_usd` is a decimal string
// so a fraction of a cent is not rounded by JSON. The price is the model
// stored on each assistant turn.
export type TokenUsage = {
  input_tokens: number
  output_tokens: number
  cost_usd: string
}

// One session as the session screen shows it. Every route that returns a session
// returns this: reading a session, sending a message, creating a plan, and every
// card button. `plan` is null for a session with no plan, and the two plan card
// lists are then empty. `gear_proposals` is empty for a plan's session. When a
// message makes Claude start a plan, the reply already carries the plan, and
// the next message goes to the same route.
export type SessionDetail = {
  session: Session
  plan: Plan | null
  messages: PlanMessage[]
  token_usage: TokenUsage
  location_options: LocationOptionCard[]
  // Every schedule change Claude proposed in this session, oldest first.
  shoot_schedule_proposals: ShootScheduleProposal[]
  // Every gear card Claude showed in this session, oldest first.
  gear_proposals: GearProposal[]
}

// Which sessions the session rail lists: one plan's sessions, the sessions with no plan,
// or every session of the person.
export type SessionListFilter = "this_plan" | "general" | "all"

export type PersonLevel = "hobbyist" | "beginner" | "mid" | "professional"

// The color theme a person picked. `system` follows the light or dark setting
// of their operating system; the other two pin one theme.
export type ThemePreference = "system" | "light" | "dark"

// The scale the app shows temperatures in, and the system it shows distances
// and speeds in (kilometres with km/h, or miles with mph). They are separate
// because some people mix them, such as Celsius with miles.
export type TemperatureUnit = "celsius" | "fahrenheit"
export type DistanceUnit = "kilometers" | "miles"

// The font a person picked for the app's text. `system` uses the operating
// system's own font; every other value is a web font loaded in `index.html`.
export type FontPreference =
  | "geist"
  | "inter"
  | "ibm_plex_sans"
  | "atkinson_hyperlegible"
  | "space_grotesk"
  | "lexend"
  | "nunito"
  | "quicksand"
  | "josefin_sans"
  | "bricolage_grotesque"
  | "dm_mono"
  | "geist_mono"
  | "playfair_display"
  | "fraunces"
  | "lora"
  | "roboto_slab"
  | "shantell_sans"
  | "playpen_sans"
  | "caveat"
  | "system"

export type PersonGenre =
  | "portrait"
  | "fashion"
  | "editorial"
  | "lifestyle"
  | "wildlife"
  | "nature"
  | "landscapes"
  | "sky"

// One row of `planner.persons`. `level` is null when the person skipped the
// skill step, and the location fields are null until the person saves a home
// city on the settings page. `updated_at` is the last settings save, and
// equals `created_at` before the first one; a personality pick does not
// change it. `agent_archetype_id` is the session personality the person picked
// on the Agent settings page, and starts as `production_assistant`.
// `agent_name` is the name the person gave the assistant, and
// `agent_archetype_avatar_path` is the picked personality's avatar image;
// every session shows both above each assistant reply. `theme_preference` and
// `font_preference` are the color theme and the font the app is drawn in for
// this person, and `temperature_unit` and `distance_unit` are the units the
// weather is shown in. The four `theme_*_color` fields are the accent colors the person
// chose on the Appearance page, each a lowercase `#rrggbb` value, or null when
// the person kept the app's built-in color; the app works out every shade it
// uses from them. `photo_url` is where an avatar `<img>` loads the profile photo
// from, and null when the person has none; it changes on every upload, so the
// browser never shows an old cached photo.
export type Person = {
  person_id: string
  first_name: string
  last_name: string
  preferred_name: string
  locality: string | null
  administrative_area_level_1: string | null
  country: string | null
  genres: PersonGenre[]
  level: PersonLevel | null
  agent_archetype_id: string
  agent_name: string
  agent_archetype_avatar_path: string
  theme_preference: ThemePreference
  font_preference: FontPreference
  temperature_unit: TemperatureUnit
  distance_unit: DistanceUnit
  theme_primary_color: string | null
  theme_secondary_color: string | null
  theme_tertiary_color: string | null
  theme_neutral_color: string | null
  created_at: string
  updated_at: string
  photo_updated_at: string | null
  photo_url: string | null
}

// One personality the session assistant can speak in, from
// `GET /api/agent-archetypes`. The Agent settings page shows each as a card,
// in the order the API returns them. `avatar_path` is an image under
// `public/agent-archetypes/`. The instruction Claude reads is kept on the
// server and is not part of this type.
export type AgentArchetype = {
  agent_archetype_id: string
  agent_archetype_name: string
  tagline: string
  description: string
  traits: string[]
  sample_quote: string
  avatar_path: string
  sort_order: number
}

// The body of `PUT /api/people/{person_id}/agent`: the card the person
// picked and the name they gave the assistant, saved together.
export type UpdatePersonAgentRequest = {
  agent_archetype_id: string
  agent_name: string
}

// The body of `PUT /api/people/{person_id}/theme-preference`, sent as soon as
// the person clicks a theme on the personal settings page.
export type UpdatePersonThemePreferenceRequest = {
  theme_preference: ThemePreference
}

// The body of `PUT /api/people/{person_id}/font-preference`, sent as soon as
// the person clicks a font on the personal settings page.
export type UpdatePersonFontPreferenceRequest = {
  font_preference: FontPreference
}

// The body of `PUT /api/people/{person_id}/units`, sent as soon as the person
// clicks a unit on the Appearance settings page. Both units are sent every
// time: the one that was clicked and the current value of the other.
export type UpdatePersonUnitsRequest = {
  temperature_unit: TemperatureUnit
  distance_unit: DistanceUnit
}

// The body of `PUT /api/people/{person_id}/theme-colors`. All four colors are
// sent every time: a `#rrggbb` value is a chosen color, and null means "use the
// app's built-in color". Four nulls is Reset to default.
export type UpdatePersonThemeColorsRequest = {
  theme_primary_color: string | null
  theme_secondary_color: string | null
  theme_tertiary_color: string | null
  theme_neutral_color: string | null
}

// The kinds of address a person can add under Contact on the personal
// settings page. The values match the check `ck_contact_channel_channel_type`
// on `planner.contact_channel`.
export type ContactChannelType =
  | "email"
  | "phone"
  | "mobile"
  | "whatsapp"
  | "signal"
  | "website"
  | "instagram"
  | "threads"
  | "tiktok"
  | "x"
  | "bluesky"
  | "facebook"
  | "linkedin"
  | "youtube"
  | "vimeo"
  | "behance"
  | "flickr"
  | "five_hundred_px"
  | "vsco"
  | "pinterest"
  | "snapchat"
  | "telegram"

// One way to contact a person, from `GET /api/people/{person_id}/contact-channels`.
// `contact_address` is in the form the API stores: an email in lowercase, a
// phone number in E.164 form such as `+13055551234`, and a social media
// handle without its `@`.
export type ContactChannel = {
  contact_channel_id: string
  // A channel belongs to either an app user or a participant, never both, so
  // exactly one of these two is set.
  person_id: string | null
  participant_id: string | null
  channel_type: ContactChannelType
  contact_address: string
  created_at: string
}

// The body of `POST /api/people/{person_id}/contact-channels` and of `PUT` on
// one channel. The API checks `contact_address` for its type and cleans it,
// so the page sends the text as the person typed it.
export type ContactChannelEntryRequest = {
  channel_type: ContactChannelType
  contact_address: string
}

// The response of `POST /api/agent-archetypes/{agent_archetype_id}/preview-reply`:
// Claude's answer to the preview message, in that personality's voice.
export type AgentArchetypePreviewReply = {
  reply_text: string
}

// The body of `POST /api/people`: the answers from the three onboarding steps.
// The two names are separate fields so the server never guesses where a typed
// name divides. `last_name` is an empty string for a person with one name.
export type CreatePersonRequest = {
  first_name: string
  last_name: string
  preferred_name: string | null
  level: PersonLevel | null
  genres: PersonGenre[]
}

// The address levels of one suggestion, named after Google's address component
// types, the same names the shoot schedule uses. Every level can be null because
// an address can skip one, such as a city with no state.
export type PlaceAddress = {
  country: string | null
  country_code: string | null
  administrative_area_level_1: string | null
  administrative_area_level_2: string | null
  locality: string | null
  sublocality: string | null
  neighborhood: string | null
  route: string | null
  street_number: string | null
  postal_code: string | null
}

// One address or landmark from `GET /api/places/addresses`. `place_name` is the
// landmark's name, or the house number and street for a plain address.
// `formatted_address` is the full address as one line. The Enter Location box
// sends the suggestion the person picked back to the server unchanged, so the
// server stores what was shown and does not search a second time.
export type AddressSuggestion = {
  place_name: string
  formatted_address: string
  latitude: number
  longitude: number
  provider_place_id: string | null
  address: PlaceAddress
}

// One city from `GET /api/places/cities`. `locality` is the city or town, and
// `administrative_area_level_1` is the state in the United States, or an empty
// string when the city has none.
export type CitySuggestion = {
  locality: string
  administrative_area_level_1: string
  country: string
}

// The body of `PUT /api/people/{person_id}`: every field the settings page
// shows. A null `preferred_name` means "use my first name", and a null
// `home_city` clears the stored city. `last_name` is an empty string for a
// person with one name.
export type UpdatePersonRequest = {
  first_name: string
  last_name: string
  preferred_name: string | null
  level: PersonLevel | null
  genres: PersonGenre[]
  home_city: CitySuggestion | null
}

// Which moment or period of the day a sun chart event is. The browser picks a
// color for each kind.
export type SunEventKind =
  | "sunrise"
  | "sunset"
  | "morning_golden_hour"
  | "evening_golden_hour"
  | "morning_blue_hour"
  | "evening_blue_hour"

// The sun's position at one sampled moment. Every number is computed by the
// server, so the screen only displays it.
export type SunChartPoint = {
  // ISO time in the shoot city's timezone.
  time: string
  // Height of the sun above the horizon. Negative means below it.
  elevation_degrees: number
  // Compass bearing of the sun, clockwise from north (90 is east, 270 is west).
  azimuth_degrees: number
  // Shadow length divided by the height of what casts it. Null while the sun
  // is at or below the horizon.
  shadow_length_ratio: number | null
}

// Sunrise, sunset, golden hour, or blue hour. `end` is null for a single moment.
export type SunChartEvent = {
  kind: SunEventKind
  label: string
  start: string
  end: string | null
  // True when the moment or period touches the shoot window.
  overlaps_shoot_window: boolean
}

// A sun event that does not happen on the dates searched, such as the sunset in
// the midnight sun. `reason` is one sentence the server wrote, shown as it is.
export type MissingSunEvent = {
  kind: SunEventKind
  label: string
  reason: string
}

// What `GET /plans/{plan_id}/sun-chart` returns for a plan with an approved location.
export type SunChart = {
  timezone_name: string
  latitude: number
  longitude: number
  shoot_window_start: string
  shoot_window_end: string
  chart_start: string
  chart_end: string
  points: SunChartPoint[]
  events: SunChartEvent[]
  // The events that never happen on these dates, each with its reason.
  missing_events: MissingSunEvent[]
}

// The weather at one 15-minute moment. Units are Open-Meteo's defaults:
// Celsius, kilometres per hour, and metres. Open-Meteo has no 15-minute cloud
// cover, so the four cloud numbers are hourly values the server interpolated.
// Null means the provider left the value out, which is not the same as zero.
export type WeatherChartPoint = {
  // ISO time in the shoot city's timezone.
  time: string
  temperature_c: number | null
  cloud_cover_percent: number | null
  cloud_cover_low_percent: number | null
  cloud_cover_mid_percent: number | null
  cloud_cover_high_percent: number | null
  wind_speed_kmh: number | null
  // Where the wind comes from, clockwise from north.
  wind_direction_degrees: number | null
  wind_gusts_kmh: number | null
  visibility_meters: number | null
  // Chance of rain or snow in this slot, 0 to 100.
  precipitation_probability_percent: number | null
}

// What `GET /plans/{plan_id}/weather-chart` returns. It covers the same range
// as the sun chart, so the two graphs share one time axis.
export type WeatherChart = {
  timezone_name: string
  latitude: number
  longitude: number
  shoot_window_start: string
  shoot_window_end: string
  chart_start: string
  chart_end: string
  points: WeatherChartPoint[]
}
