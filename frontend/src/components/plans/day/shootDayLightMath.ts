import type { ShootDay, ShootDaySunEvent, TimelineEntry } from "../../../api/timelineTypes.ts"
import type { Plan, SunEventKind } from "../../../api/types.ts"
import {
  MINUTES_PER_DAY,
  MINUTES_PER_HOUR,
  minuteOfClockText,
  shootWindowMinuteRange,
  type MinuteRange,
} from "../../../schedule/scheduleMinutes.ts"
import type { LightZoneKind } from "./dayLabels.ts"

// The sun and window math of the Shoot Day chart. Every time on the chart is a
// number of minutes counted from midnight on the shoot date in the shoot city,
// read from the text of the time and never through a `Date`. A `Date` would
// apply the browser's time zone, and a block would move when the person travels.
// A window or a sun event that runs past midnight counts on from 1440.

const ISO_DATE_LENGTH = 10
const ISO_CLOCK_START = 11
const ISO_CLOCK_END = 16
const EDGE_PADDING_MINUTES = 30
// The chart shows these hours when there is no sun data, no window, and no block.
const EMPTY_SCHEDULE_RANGE: MinuteRange = { startMinutes: 8 * MINUTES_PER_HOUR, endMinutes: 20 * MINUTES_PER_HOUR }

// An ISO time such as "2026-10-20T17:15:00-04:00" as minutes since midnight of
// the shoot date. The text already holds the shoot city's clock, so the hour and
// minute are read from it directly. A time on a later date counts on from 1440.
export function minutesOfIsoTime(isoTime: string, shootDate: string): number {
  const clockMinutes = minuteOfClockText(isoTime.slice(ISO_CLOCK_START, ISO_CLOCK_END))
  const isOnALaterDate = isoTime.slice(0, ISO_DATE_LENGTH) > shootDate
  return isOnALaterDate ? clockMinutes + MINUTES_PER_DAY : clockMinutes
}

function sunEventOfKind(shootDay: ShootDay, eventKind: SunEventKind): ShootDaySunEvent | null {
  return shootDay.events.find((sunEvent) => sunEvent.kind === eventKind) ?? null
}

function startMinutesOf(shootDay: ShootDay, sunEvent: ShootDaySunEvent | null): number | null {
  return sunEvent === null ? null : minutesOfIsoTime(sunEvent.start, shootDay.shoot_date)
}

function endMinutesOf(shootDay: ShootDay, sunEvent: ShootDaySunEvent | null): number | null {
  if (sunEvent === null) {
    return null
  }
  return minutesOfIsoTime(sunEvent.end ?? sunEvent.start, shootDay.shoot_date)
}

// The confirmed shoot window of the plan, in minutes since the shoot date's
// midnight, or null when the plan has no confirmed window. It is read from the
// plan and not from the sun data, so the window is known even before a location
// is approved. The minutes come from `shootWindowMinuteRange`, the same rule the
// server uses: a window that starts the next day (00:02 after a 21 June shoot
// date) starts at minute 1442, and an end at or before the start counts on to
// the next day.
export function shootWindowMinutesOfPlan(plan: Plan): MinuteRange | null {
  const shootSchedule = plan.shoot_schedule
  if (plan.shoot_schedule_status !== "confirmed" || shootSchedule === null) {
    return null
  }
  return shootWindowMinuteRange(shootSchedule)
}

// The stretch of the day the chart draws: from half an hour before the earliest
// thing on it to half an hour after the latest, widened to whole hours so the
// ticks start and end on a label. The things on it are every sun event, the
// shoot window, and every block. Without any of them the chart shows a plain
// working day, so an empty schedule still has a time axis to drop onto.
export function scheduleRangeOf({
  shootDay,
  shootWindow,
  entries,
}: {
  shootDay: ShootDay | null
  shootWindow: MinuteRange | null
  entries: TimelineEntry[]
}): MinuteRange {
  const allMinutes: number[] = []
  if (shootWindow !== null) {
    allMinutes.push(shootWindow.startMinutes, shootWindow.endMinutes)
  }
  if (shootDay !== null) {
    for (const sunEvent of shootDay.events) {
      allMinutes.push(minutesOfIsoTime(sunEvent.start, shootDay.shoot_date))
      allMinutes.push(minutesOfIsoTime(sunEvent.end ?? sunEvent.start, shootDay.shoot_date))
    }
  }
  for (const entry of entries) {
    allMinutes.push(entry.start_minute_of_shoot_day, entry.end_minute_of_shoot_day)
  }
  if (allMinutes.length === 0) {
    return EMPTY_SCHEDULE_RANGE
  }
  const earliestMinutes = Math.min(...allMinutes) - EDGE_PADDING_MINUTES
  const latestMinutes = Math.max(...allMinutes) + EDGE_PADDING_MINUTES
  return {
    startMinutes: Math.max(0, Math.floor(earliestMinutes / MINUTES_PER_HOUR) * MINUTES_PER_HOUR),
    endMinutes: Math.ceil(latestMinutes / MINUTES_PER_HOUR) * MINUTES_PER_HOUR,
  }
}

// One stretch of the day with a named light, drawn above the schedule.
export type LightZone = {
  lightZoneKind: LightZoneKind
  range: MinuteRange
}

// The stretches of the day for each named light, from the day's sun events.
// A light whose sun event does not happen at this latitude on this date (golden
// hour near the poles in midsummer) has no zone.
// Midday is the time between the morning golden hour and the evening one (or
// between sunrise and sunset when a golden hour is missing), and night is the
// time outside the blue hours.
export function lightZonesOf(shootDay: ShootDay, range: MinuteRange): LightZone[] {
  const sunrise = sunEventOfKind(shootDay, "sunrise")
  const sunset = sunEventOfKind(shootDay, "sunset")
  const morningBlueHour = sunEventOfKind(shootDay, "morning_blue_hour")
  const morningGoldenHour = sunEventOfKind(shootDay, "morning_golden_hour")
  const eveningGoldenHour = sunEventOfKind(shootDay, "evening_golden_hour")
  const eveningBlueHour = sunEventOfKind(shootDay, "evening_blue_hour")
  const lightZones: LightZone[] = []

  function addStretch(lightZoneKind: LightZoneKind, startMinutes: number | null, endMinutes: number | null) {
    if (startMinutes !== null && endMinutes !== null && endMinutes > startMinutes) {
      lightZones.push({ lightZoneKind, range: { startMinutes, endMinutes } })
    }
  }

  const morningBlueHourStart = startMinutesOf(shootDay, morningBlueHour)
  if (morningBlueHourStart !== null) {
    addStretch("night", range.startMinutes, morningBlueHourStart)
  }
  addStretch("blue_hour_morning", startMinutesOf(shootDay, morningBlueHour), endMinutesOf(shootDay, morningBlueHour))
  addStretch(
    "golden_hour_morning",
    startMinutesOf(shootDay, morningGoldenHour),
    endMinutesOf(shootDay, morningGoldenHour),
  )
  addStretch(
    "midday",
    endMinutesOf(shootDay, morningGoldenHour) ?? startMinutesOf(shootDay, sunrise),
    startMinutesOf(shootDay, eveningGoldenHour) ?? startMinutesOf(shootDay, sunset),
  )
  addStretch(
    "golden_hour_evening",
    startMinutesOf(shootDay, eveningGoldenHour),
    endMinutesOf(shootDay, eveningGoldenHour),
  )
  addStretch(
    "blue_hour_evening",
    startMinutesOf(shootDay, eveningBlueHour),
    endMinutesOf(shootDay, eveningBlueHour),
  )
  const eveningBlueHourEnd = endMinutesOf(shootDay, eveningBlueHour)
  if (eveningBlueHourEnd !== null) {
    addStretch("night", eveningBlueHourEnd, range.endMinutes)
  }
  return lightZones
}
