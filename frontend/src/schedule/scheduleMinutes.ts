// The time math of the Shoot Day schedule. Every time on the schedule is a
// number of minutes counted from midnight on the shoot date, in the shoot city:
// 1020 is 17:00 and 1500 is 01:00 the next morning. Counting minutes (and never
// using a `Date`) keeps a block where it is when the person travels, and lets a
// night shoot run past midnight. These functions mirror the backend's
// `backend/plan/shoot_window.py`, so the two sides read `01:00` the same way.

export const MINUTES_PER_HOUR = 60
export const MINUTES_PER_DAY = 1440
// The schedule runs from midnight on the shoot date to the midnight that ends
// the next day, the same limit as the database check.
export const MINUTES_IN_SCHEDULE = 2880
export const SCHEDULE_STEP_MINUTES = 5
// How long a new block is when nothing else says, such as a setup that has no
// shots yet. These match the server's `DEFAULT_BLOCK_MINUTES`.
export const DEFAULT_BLOCK_MINUTES = 30
// How long a shot's block is when it is first placed. The person lengthens it on
// the chart, so the shot list never asks for a time. This matches the server's
// `DEFAULT_SHOT_BLOCK_MINUTES`.
export const DEFAULT_SHOT_BLOCK_MINUTES = 5
// A shot is short, so its length changes one minute at a time up to this length.
// Above it the length changes by `SCHEDULE_STEP_MINUTES`, like every other block.
const SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES = 10
// The shortest a shot's block can be on the chart.
export const SHORTEST_SHOT_BLOCK_MINUTES = 1

export type MinuteRange = {
  startMinutes: number
  endMinutes: number
}

// How wide the chart draws an hour, and how often it prints a time label. The
// widths are in rem, so the chart grows when a reader raises the browser's font size.
export type ScheduleZoom = {
  zoomKey: "hour" | "half_hour" | "quarter_hour" | "five_minutes"
  label: string
  remsPerHour: number
  tickMinutes: number
}

export const SCHEDULE_ZOOMS: ScheduleZoom[] = [
  { zoomKey: "hour", label: "1 h", remsPerHour: 6, tickMinutes: 60 },
  { zoomKey: "half_hour", label: "30 min", remsPerHour: 12, tickMinutes: 30 },
  { zoomKey: "quarter_hour", label: "15 min", remsPerHour: 24, tickMinutes: 15 },
  { zoomKey: "five_minutes", label: "5 min", remsPerHour: 72, tickMinutes: 5 },
]

// The zoom the chart opens at: 15 minutes, close enough to place blocks to the
// quarter hour. The person can change it with the zoom control at any time.
export const DEFAULT_SCHEDULE_ZOOM: ScheduleZoom = SCHEDULE_ZOOMS[2]

// A moment moved to the nearest 5-minute mark, so a dragged setup or activity
// lands on a clean clock time. A shot block snaps to whole minutes instead (see
// `snapMinuteToWholeMinute`).
export function snapMinuteToStep(minute: number): number {
  return Math.round(minute / SCHEDULE_STEP_MINUTES) * SCHEDULE_STEP_MINUTES
}

// A moment moved to the nearest whole minute, the grid a shot block's start sits
// on. Shots follow each other, so a shot that starts after a 7-minute shot starts
// at minute :07, which the 5-minute grid cannot hold.
export function snapMinuteToWholeMinute(minute: number): number {
  return Math.round(minute)
}

// A shot's length moved to the nearest length the chart offers: every whole
// minute up to 10 minutes (1, 2, 3 ... 10), then every 5 minutes (15, 20, 25 ...).
// A length between 10 and 15 minutes becomes 10 or 15, whichever is nearer. A
// shot is never shorter than one minute.
export function snapShotDurationMinutes(durationMinutes: number): number {
  if (durationMinutes <= SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES) {
    return Math.max(1, Math.round(durationMinutes))
  }
  return Math.max(
    SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES,
    Math.round(durationMinutes / SCHEDULE_STEP_MINUTES) * SCHEDULE_STEP_MINUTES,
  )
}

// The next longer shot length: one more minute below 10 minutes, and the next
// multiple of 5 from 10 minutes up. A length of 7 gives 8, 10 gives 15, 12 gives 15.
export function nextLongerShotDurationMinutes(durationMinutes: number): number {
  if (durationMinutes < SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES) {
    return durationMinutes + 1
  }
  return Math.floor(durationMinutes / SCHEDULE_STEP_MINUTES) * SCHEDULE_STEP_MINUTES + SCHEDULE_STEP_MINUTES
}

// The next shorter shot length, never below one minute. A length of 15 gives 10,
// 12 gives 10, 10 gives 9, and 1 stays 1.
export function nextShorterShotDurationMinutes(durationMinutes: number): number {
  if (durationMinutes <= SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES) {
    return Math.max(1, durationMinutes - 1)
  }
  return Math.max(
    SHOT_ONE_MINUTE_STEP_LIMIT_MINUTES,
    Math.ceil(durationMinutes / SCHEDULE_STEP_MINUTES) * SCHEDULE_STEP_MINUTES - SCHEDULE_STEP_MINUTES,
  )
}

// A moment moved forward to the next 5-minute mark, and left alone when it is
// already on one. A new block that starts at the shoot window's start uses it,
// because the window is worked out to the whole minute (06:17) and a block that
// starts at 06:20 reads cleaner on the chart. Moving forward keeps the block
// inside the window.
export function roundMinuteUpToStep(minute: number): number {
  return Math.ceil(minute / SCHEDULE_STEP_MINUTES) * SCHEDULE_STEP_MINUTES
}

// "17:15" or "17:15:00" as minutes from midnight of that clock day, such as 1035.
export function minuteOfClockText(clockText: string): number {
  const [hourText, minuteText] = clockText.split(":")
  return Number(hourText) * MINUTES_PER_HOUR + Number(minuteText)
}

// "17:15:00" as "17:15", the value a time input takes.
export function clockInputValueOf(clockText: string): string {
  return clockText.slice(0, 5)
}

// Minutes from the shoot date's midnight as the clock time `HH:MM`. A minute
// past midnight (1500) reads as the next morning's `01:00`, because a person
// reads a clock and not a count of minutes.
export function clockTextOfMinute(minuteOfShootDay: number): string {
  const minuteOfClockDay = ((minuteOfShootDay % MINUTES_PER_DAY) + MINUTES_PER_DAY) % MINUTES_PER_DAY
  const hourText = String(Math.floor(minuteOfClockDay / MINUTES_PER_HOUR)).padStart(2, "0")
  const minuteText = String(minuteOfClockDay % MINUTES_PER_HOUR).padStart(2, "0")
  return `${hourText}:${minuteText}`
}

// A block's times as "17:15–18:00".
export function formatMinuteRange(startMinute: number, endMinute: number): string {
  return `${clockTextOfMinute(startMinute)}–${clockTextOfMinute(endMinute)}`
}

// A length of time as "1 h 15 min", "1 h", or "20 min".
export function formatDurationMinutes(durationMinutes: number): string {
  const wholeHours = Math.floor(durationMinutes / MINUTES_PER_HOUR)
  const remainingMinutes = durationMinutes % MINUTES_PER_HOUR
  if (wholeHours === 0) {
    return `${remainingMinutes} min`
  }
  return remainingMinutes === 0 ? `${wholeHours} h` : `${wholeHours} h ${remainingMinutes} min`
}

// The three fields of a stored schedule that place its shoot window in time.
// The two clock times carry no date: they are read against the schedule's
// `shoot_date`. `window_starts_next_day` is true when the start is on the day
// after the shoot date, as for a Reykjavik shoot "at sunset on 21 June", whose
// sunset is at 00:02 on 22 June. Every route that sends a window sends the flag.
export type ShootWindowClockTimes = {
  window_start_local: string | null
  window_end_local: string | null
  window_starts_next_day: boolean
}

// The minute the start's clock day begins at: 0 for a window that starts on the
// shoot date, 1440 for one that starts on the next day.
function startDayFirstMinuteOf(shootWindow: MinuteRange): number {
  return Math.floor(shootWindow.startMinutes / MINUTES_PER_DAY) * MINUTES_PER_DAY
}

// The minute of the shoot day the window starts at, or null when the schedule
// has no readable start. A start on the next day counts on from 1440, so 00:02 on
// the day after the shoot date is minute 1442 and not minute 2.
export function shootWindowStartMinute(shootWindowClockTimes: ShootWindowClockTimes): number | null {
  if (shootWindowClockTimes.window_start_local === null) {
    return null
  }
  const startClockMinute = minuteOfClockText(shootWindowClockTimes.window_start_local)
  if (Number.isNaN(startClockMinute)) {
    return null
  }
  const startDayFirstMinute = shootWindowClockTimes.window_starts_next_day === true ? MINUTES_PER_DAY : 0
  return startDayFirstMinute + startClockMinute
}

// The shoot window as minutes of the shoot day, or null when a time is missing
// or cannot be read. This is the one place the frontend turns the stored clock
// times into a real span, by the same rule as `backend/plan/shoot_window.py`:
// 1. The start counts on from 1440 when `window_starts_next_day` is true.
// 2. The end is always after the start. An end clock time at or before the start
//    clock time is on the next clock day, so 22:00 to 01:00 is 1320 to 1500, and
//    17:00 to 17:00 is a whole day (1020 to 2460).
// Every screen that places or words a window reads it from here, so no screen
// can put the 00:02 Reykjavik sunset on the morning of the shoot date.
export function shootWindowMinuteRange(shootWindowClockTimes: ShootWindowClockTimes): MinuteRange | null {
  const startMinutes = shootWindowStartMinute(shootWindowClockTimes)
  if (startMinutes === null || shootWindowClockTimes.window_end_local === null) {
    return null
  }
  const endClockMinute = minuteOfClockText(shootWindowClockTimes.window_end_local)
  if (Number.isNaN(endClockMinute)) {
    return null
  }
  const startClockMinute = startMinutes % MINUTES_PER_DAY
  const endIsOnDayAfterStart = endClockMinute <= startClockMinute
  const endDayFirstMinute = startMinutes - startClockMinute + (endIsOnDayAfterStart ? MINUTES_PER_DAY : 0)
  return { startMinutes, endMinutes: endDayFirstMinute + endClockMinute }
}

// True when a window ends on a later clock day than it starts (23:00 to 01:00).
// A window that starts at 00:02 on the next day and ends at 00:32 does not: it
// starts and ends on that same next day.
export function windowRunsPastMidnight(shootWindow: MinuteRange): boolean {
  return shootWindow.endMinutes >= startDayFirstMinuteOf(shootWindow) + MINUTES_PER_DAY
}

// Turns a clock time a person typed into a minute of the shoot day, by the same
// rule as the server's `minute_of_shoot_day_for_clock_time`:
// 1. The time is read on the day the window starts, so on a window that starts
//    the next day, `00:10` is minute 1450.
// 2. On a window that runs past midnight, a time before the window's start can
//    only be on the following morning, so on a 23:00 to 01:00 window `00:30` is
//    minute 1470 and not minute 30.
// Without a window there is nothing to compare against, so the time is read on
// the shoot date.
export function minuteOfClockTextInWindow(clockText: string, shootWindow: MinuteRange | null): number {
  const minuteOfClockDay = minuteOfClockText(clockText)
  if (shootWindow === null) {
    return minuteOfClockDay
  }
  const minuteOnStartDay = startDayFirstMinuteOf(shootWindow) + minuteOfClockDay
  const isOnMorningAfterStart = windowRunsPastMidnight(shootWindow) && minuteOnStartDay < shootWindow.startMinutes
  return isOnMorningAfterStart ? minuteOnStartDay + MINUTES_PER_DAY : minuteOnStartDay
}

// A minute of the shoot day as its clock time, followed by the day it falls on
// when that is not the shoot date: "17:15", "00:02 (next day)", or
// "00:10 (+2 days)". A clock time alone would put 00:02 on the shoot date's
// morning.
export function clockLabelOfMinuteWithDayNote(minuteOfShootDay: number): string {
  const clockText = clockTextOfMinute(minuteOfShootDay)
  const daysAfterShootDate = Math.floor(minuteOfShootDay / MINUTES_PER_DAY)
  if (daysAfterShootDate === 0) {
    return clockText
  }
  const dayNote = daysAfterShootDate === 1 ? "next day" : `+${daysAfterShootDate} days`
  return `${clockText} (${dayNote})`
}

// A shoot window as "17:15 – 18:45", with the day note on each end that is not on
// the shoot date: "22:00 – 01:00 (next day)", "00:02 (next day) – 00:32 (next day)".
export function formatShootWindowRange(shootWindow: MinuteRange): string {
  return `${clockLabelOfMinuteWithDayNote(shootWindow.startMinutes)} – ${clockLabelOfMinuteWithDayNote(shootWindow.endMinutes)}`
}

// Where a minute falls along a chart that starts at `rangeStartMinute`, in rem.
export function minuteToRems(minuteOfShootDay: number, rangeStartMinute: number, remsPerHour: number): number {
  return ((minuteOfShootDay - rangeStartMinute) / MINUTES_PER_HOUR) * remsPerHour
}

// The reverse of `minuteToRems`: the minute under a position on the chart, not
// yet snapped to 5 minutes.
export function remsToMinute(rems: number, rangeStartMinute: number, remsPerHour: number): number {
  return rangeStartMinute + (rems / remsPerHour) * MINUTES_PER_HOUR
}
