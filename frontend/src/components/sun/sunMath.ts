import type { Plan, SunChart, SunChartEvent, SunChartPoint, SunEventKind } from "../../api/types.ts"
import { formatInstantClock } from "../../dateFormat.ts"

// Helpers the sun chart and the compass share. The sun numbers themselves come
// from the server; this file only turns them into positions, labels, and the
// phase of the day.

const COMPASS_POINT_NAMES = [
  "N",
  "NNE",
  "NE",
  "ENE",
  "E",
  "ESE",
  "SE",
  "SSE",
  "S",
  "SSW",
  "SW",
  "WSW",
  "W",
  "WNW",
  "NW",
  "NNW",
]

const DEGREES_PER_COMPASS_POINT = 360 / COMPASS_POINT_NAMES.length

// A shadow longer than this many times the object's height is shown as
// "over 20×", because the exact number stops meaning anything near the horizon.
const LONGEST_SHADOW_RATIO_SHOWN = 20

// The part of the day the light is in at one moment.
export type SunPhase = "golden_hour" | "blue_hour" | "daylight" | "night"

export function compassNameOf(azimuthDegrees: number): string {
  const pointIndex = Math.round(azimuthDegrees / DEGREES_PER_COMPASS_POINT) % COMPASS_POINT_NAMES.length
  return COMPASS_POINT_NAMES[pointIndex]
}

export function formatElevation(elevationDegrees: number): string {
  const sign = elevationDegrees > 0 ? "+" : ""
  return `${sign}${elevationDegrees.toFixed(1)}°`
}

// A whole-degree label for an axis line, such as "+10°", "0°", or "-10°".
export function formatElevationTick(elevationDegrees: number): string {
  const sign = elevationDegrees > 0 ? "+" : ""
  return `${sign}${elevationDegrees}°`
}

export function formatShadowLength(shadowLengthRatio: number | null): string {
  if (shadowLengthRatio === null) {
    // design-scale-ignore: "No direct shadow" is displayed text, not a shadow class
    return "No direct shadow"
  }
  if (shadowLengthRatio > LONGEST_SHADOW_RATIO_SHOWN) {
    return `Over ${LONGEST_SHADOW_RATIO_SHOWN}× its height`
  }
  return `${shadowLengthRatio.toFixed(1)}× its height`
}

// Clock time in the shoot city on the 24-hour clock, such as "18:32", whatever
// the viewer's own timezone is.
export function formatClockTime({ isoTime, timezoneName }: { isoTime: string; timezoneName: string }): string {
  return formatInstantClock(new Date(isoTime), timezoneName)
}

const ISO_DATE_LENGTH = "2027-06-21".length

// The calendar date of the shoot, such as "2027-06-21": the plan's `shoot_date`.
// It is not read from the window's start, because a window can start after
// midnight on the next day (a Reykjavik sunset shoot dated 21 June starts at
// 00:02 on 22 June), and that sunset must then read "(next day)". A sun chart
// exists only for a plan with a dated schedule, so the fallback to the date of
// the window's start (an ISO time holds the shoot city's own date) is never
// expected to be used.
export function shootDateOf({ plan, sunChart }: { plan: Plan; sunChart: SunChart }): string {
  return plan.shoot_schedule?.shoot_date ?? sunChart.shoot_window_start.slice(0, ISO_DATE_LENGTH)
}

// A key that tells two events of the same kind apart. A shoot that runs past
// midnight holds two sunsets, one on each date, so the kind alone repeats.
export function sunEventKeyOf(event: SunChartEvent): string {
  return `${event.kind}:${event.start}`
}

// "(next day)" or "(day before)" when the event's last moment is not on the
// shoot date, so "00:02" is not read as the morning of the shoot date. Empty
// text for an event on the shoot date.
function dayNoteOf({ event, shootDate }: { event: SunChartEvent; shootDate: string }): string {
  const lastMomentDate = (event.end ?? event.start).slice(0, ISO_DATE_LENGTH)
  if (lastMomentDate > shootDate) {
    return " (next day)"
  }
  return lastMomentDate < shootDate ? " (day before)" : ""
}

export function formatEventTimes({
  event,
  timezoneName,
  shootDate,
}: {
  event: SunChartEvent
  timezoneName: string
  shootDate: string
}): string {
  const startLabel = formatClockTime({ isoTime: event.start, timezoneName })
  const dayNote = dayNoteOf({ event, shootDate })
  if (event.end === null) {
    return `${startLabel}${dayNote}`
  }
  return `${startLabel} – ${formatClockTime({ isoTime: event.end, timezoneName })}${dayNote}`
}

export function timeMillisecondsOf(isoTime: string): number {
  return new Date(isoTime).getTime()
}

// The index of the sampled point closest in time to `timeMilliseconds`. The
// dragged sun snaps to a sampled point, so every number it shows is one the
// server computed.
export function nearestPointIndex({
  points,
  timeMilliseconds,
}: {
  points: SunChartPoint[]
  timeMilliseconds: number
}): number {
  let nearestIndex = 0
  let nearestDistanceMilliseconds = Infinity
  points.forEach((point, pointIndex) => {
    const distanceMilliseconds = Math.abs(timeMillisecondsOf(point.time) - timeMilliseconds)
    if (distanceMilliseconds < nearestDistanceMilliseconds) {
      nearestIndex = pointIndex
      nearestDistanceMilliseconds = distanceMilliseconds
    }
  })
  return nearestIndex
}

// The point to show before the user drags: the middle of the shoot window.
export function initialPointIndexOf(sunChart: SunChart): number {
  const windowStartMilliseconds = timeMillisecondsOf(sunChart.shoot_window_start)
  const windowEndMilliseconds = timeMillisecondsOf(sunChart.shoot_window_end)
  return nearestPointIndex({
    points: sunChart.points,
    timeMilliseconds: (windowStartMilliseconds + windowEndMilliseconds) / 2,
  })
}

function eventIsActiveAt({ event, timeMilliseconds }: { event: SunChartEvent; timeMilliseconds: number }): boolean {
  if (event.end === null) {
    return false
  }
  return timeMillisecondsOf(event.start) <= timeMilliseconds && timeMilliseconds <= timeMillisecondsOf(event.end)
}

// Golden hour and blue hour follow Astral's definitions, which the server
// already applied. Outside both, the sun is either up or down.
export function phaseAt({ sunChart, point }: { sunChart: SunChart; point: SunChartPoint }): SunPhase {
  const timeMilliseconds = timeMillisecondsOf(point.time)
  const activeEventKinds = sunChart.events
    .filter((event) => eventIsActiveAt({ event, timeMilliseconds }))
    .map((event) => event.kind)
  if (activeEventKinds.includes("morning_golden_hour") || activeEventKinds.includes("evening_golden_hour")) {
    return "golden_hour"
  }
  if (activeEventKinds.includes("morning_blue_hour") || activeEventKinds.includes("evening_blue_hour")) {
    return "blue_hour"
  }
  return point.elevation_degrees > 0 ? "daylight" : "night"
}

export function isGoldenHour(kind: SunEventKind): boolean {
  return kind === "morning_golden_hour" || kind === "evening_golden_hour"
}

export function isBlueHour(kind: SunEventKind): boolean {
  return kind === "morning_blue_hour" || kind === "evening_blue_hour"
}
