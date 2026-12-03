// The shapes of the timeline routes and the shoot-day route. They mirror
// `timeline_models.py` and `sun_chart_models.py`.

import type { MissingSunEvent, SunEventKind } from "./types.ts"

// What a production activity on the shoot day is. The Shoot Day tab picks an
// icon and a color from it. `lighting_setup` is rigging lights, and is named
// apart from `shot_setup`, which is the creative setup of the shot list.
export type TimelineActivityKind = "arrive" | "lighting_setup" | "travel" | "break" | "packup" | "other"

// What a block is: a single shot, a whole creative setup, or an activity.
export type TimelineEntryKind = "shot" | "shot_setup" | TimelineActivityKind

// `suggested` is a block Claude proposed that the person has not answered.
export type TimelineStatus = "suggested" | "accepted" | "removed"

// One block on a plan's shoot day. The two times are minutes counted from
// midnight on the shoot date, in the shoot city: 1020 is 17:00 and 1500 is 01:00
// the next morning. A block ends later than it starts. `title` is set for an
// activity and null for a shot or setup block, which shows the name of what it
// stands for. A block stores no row: the chart works out its row from the shot
// list (`schedule/scheduleRows.ts`).
export type TimelineEntry = {
  timeline_entry_id: string
  plan_id: string
  start_minute_of_shoot_day: number
  end_minute_of_shoot_day: number
  title: string | null
  entry_kind: TimelineEntryKind
  shot_id: string | null
  shot_setup_id: string | null
  is_locked: boolean
  timeline_status: TimelineStatus
  created_at: string
}

// What `GET /plans/{plan_id}/timeline` returns: the suggested and accepted
// blocks, earliest first.
export type Timeline = {
  entries: TimelineEntry[]
}

// What dropping or adding a block sends. A `shot` block sends `shot_id`, a
// `shot_setup` block sends `shot_setup_id`, and an activity sends `title`. A
// missing end means the default length: 5 minutes for a shot, and for a setup 5
// minutes for each of its shots.
// A `shot_setup` block also makes a 5-minute `shot` block for each shot of the
// setup, one after another from the start, and the server ignores the end it is
// sent.
export type NewTimelineEntry = {
  entry_kind: TimelineEntryKind
  start_minute_of_shoot_day: number
  end_minute_of_shoot_day?: number | null
  shot_id?: string | null
  shot_setup_id?: string | null
  title?: string | null
  is_locked?: boolean
}

// What an edit sends. A field that is left out keeps its stored value.
export type TimelineEntryUpdate = {
  start_minute_of_shoot_day?: number
  end_minute_of_shoot_day?: number
  title?: string
  entry_kind?: TimelineActivityKind
  is_locked?: boolean
}

// One block's new times inside a batch. A drag, a ripple, and Undo each
// send their blocks together, so the schedule is never left half-moved.
export type TimelineTimeChange = {
  timeline_entry_id: string
  start_minute_of_shoot_day: number
  end_minute_of_shoot_day: number
}

// One sun event of the shoot date. Times are ISO times in the shoot city's
// timezone, and `end` is null for a single moment such as sunrise.
export type ShootDaySunEvent = {
  kind: SunEventKind
  label: string
  start: string
  end: string | null
}

// What `GET /plans/{plan_id}/shoot-day` returns: every sun event of the whole
// shoot date and the confirmed shoot window, which the Shoot Day tab draws above
// the schedule.
export type ShootDay = {
  timezone_name: string
  shoot_date: string
  shoot_window_start: string
  shoot_window_end: string
  // A window that runs past midnight also holds the next date's events that fall inside it.
  events: ShootDaySunEvent[]
  // The events that never happen on these dates, each with its reason.
  missing_events: MissingSunEvent[]
}
