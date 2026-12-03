import { MINUTES_PER_HOUR, clockTextOfMinute, type MinuteRange } from "./scheduleMinutes.ts"

// The day the clocks change in the shoot's place. The Shoot Day schedule counts
// minutes from the shoot date's midnight as clock times, and a block's length is
// its end minus its start. On the day the clocks go forward, an hour of clock
// times never happens (02:00 to 03:00 in New York on 14 March 2027), so a block
// from 01:00 to 04:00 shows "3 h" but lasts 2 hours. On the day they go back, an
// hour happens twice. The schedule cannot show either, so the conflict list
// names every block in or across that hour (`findTimelineConflicts`).

// Where the clocks change on the shoot date: the clock time they change at, in
// minutes from midnight, and by how many minutes. Going forward at 02:00 is
// `{ changeMinute: 120, shiftMinutes: 60 }`; going back at 02:00 is
// `{ changeMinute: 120, shiftMinutes: -60 }`.
export type ClockChange = {
  changeMinute: number
  shiftMinutes: number
}

const MILLISECONDS_PER_MINUTE = 60_000
// How far apart two instants are checked while looking for the change. Every
// clock change in use falls on a quarter hour.
const SEARCH_STEP_MINUTES = 15

// Reads an instant's clock time in one place. Building it is slow, so
// `clockChangeOnShootDate` builds one and reads every instant with it.
function buildClockReader(timezoneName: string): Intl.DateTimeFormat {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: timezoneName,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  })
}

// The place's distance from UTC, in minutes, at one instant: -300 for New York in
// winter, -240 in summer.
function utcOffsetMinutesAt(instantMs: number, clockReader: Intl.DateTimeFormat): number {
  const dateParts = clockReader.formatToParts(new Date(instantMs))
  const partValue = (partType: Intl.DateTimeFormatPartTypes) =>
    Number(dateParts.find((datePart) => datePart.type === partType)?.value)
  const clockAsUtcMs = Date.UTC(
    partValue("year"),
    partValue("month") - 1,
    partValue("day"),
    partValue("hour"),
    partValue("minute"),
  )
  const instantToTheMinuteMs = Math.floor(instantMs / MILLISECONDS_PER_MINUTE) * MILLISECONDS_PER_MINUTE
  return Math.round((clockAsUtcMs - instantToTheMinuteMs) / MILLISECONDS_PER_MINUTE)
}

// The clock change on `shootDate` (YYYY-MM-DD) in `timezoneName`, or null when the
// clocks do not change that day. The instants from the morning before to the
// night after are checked a quarter hour apart, and the change is the first
// instant with the new UTC offset whose clock time, read with the old offset,
// falls on the shoot date.
export function clockChangeOnShootDate(timezoneName: string, shootDate: string): ClockChange | null {
  const [year, month, day] = shootDate.split("-").map(Number)
  const shootDateMidnightAsUtcMs = Date.UTC(year, month - 1, day)
  const firstCheckedMs = shootDateMidnightAsUtcMs - 15 * MINUTES_PER_HOUR * MILLISECONDS_PER_MINUTE
  const lastCheckedMs = shootDateMidnightAsUtcMs + 39 * MINUTES_PER_HOUR * MILLISECONDS_PER_MINUTE
  const stepMs = SEARCH_STEP_MINUTES * MILLISECONDS_PER_MINUTE
  const clockReader = buildClockReader(timezoneName)
  for (let checkedMs = firstCheckedMs; checkedMs < lastCheckedMs; checkedMs += stepMs) {
    const offsetBeforeMinutes = utcOffsetMinutesAt(checkedMs, clockReader)
    const offsetAfterMinutes = utcOffsetMinutesAt(checkedMs + stepMs, clockReader)
    if (offsetBeforeMinutes === offsetAfterMinutes) {
      continue
    }
    const changeInstantMs = checkedMs + stepMs
    const changeClockMinutesFromShootMidnight =
      (changeInstantMs + offsetBeforeMinutes * MILLISECONDS_PER_MINUTE - shootDateMidnightAsUtcMs) /
      MILLISECONDS_PER_MINUTE
    const changeIsOnTheShootDate =
      changeClockMinutesFromShootMidnight >= 0 && changeClockMinutesFromShootMidnight < 24 * MINUTES_PER_HOUR
    if (changeIsOnTheShootDate) {
      return {
        changeMinute: changeClockMinutesFromShootMidnight,
        shiftMinutes: offsetAfterMinutes - offsetBeforeMinutes,
      }
    }
  }
  return null
}

// The clock times the change makes wrong: the skipped hour when the clocks go
// forward (02:00 to 03:00), the repeated hour when they go back (01:00 to 02:00).
export function clockTimesAffectedByClockChange(clockChange: ClockChange): MinuteRange {
  const otherEndMinute = clockChange.changeMinute + clockChange.shiftMinutes
  return {
    startMinutes: Math.min(clockChange.changeMinute, otherEndMinute),
    endMinutes: Math.max(clockChange.changeMinute, otherEndMinute),
  }
}

// One sentence about the change, for the conflict list.
export function describeClockChange(clockChange: ClockChange, blockName: string): string {
  const changeClockText = clockTextOfMinute(clockChange.changeMinute)
  const newClockText = clockTextOfMinute(clockChange.changeMinute + clockChange.shiftMinutes)
  if (clockChange.shiftMinutes > 0) {
    return `${blockName} is in or across the hour the clocks skip (${changeClockText} jumps to ${newClockText}), so its times there do not exist and it is shorter than shown.`
  }
  return `${blockName} is in or across the hour that happens twice (${changeClockText} goes back to ${newClockText}), so its times there are ambiguous and it may be longer than shown.`
}
