import type { TimelineEntry } from "../api/timelineTypes.ts"
import { MINUTES_PER_HOUR, type MinuteRange } from "./scheduleMinutes.ts"

// The time range of the Timeline chart in the PDF. The chart on screen spans the
// whole day's light so a block can be dropped anywhere. On paper an hour with
// nothing in it only wastes the height of the page, so the printed chart spans
// the blocks and the confirmed shoot window, whichever covers more, and nothing
// else.

const RANGE_ROUNDING_MINUTES = 30

// From the earliest start to the latest end of the blocks and the shoot window,
// each rounded outward to the half hour so the first and last labels fall on a
// clock mark. The blocks are the only input when the plan has no shoot window.
// `entries` must not be empty.
export function printedChartRangeOf({
  entries,
  shootWindow,
}: {
  entries: TimelineEntry[]
  shootWindow: MinuteRange | null
}): MinuteRange {
  const startMinutes = entries.map((entry) => entry.start_minute_of_shoot_day)
  const endMinutes = entries.map((entry) => entry.end_minute_of_shoot_day)
  if (shootWindow !== null) {
    startMinutes.push(shootWindow.startMinutes)
    endMinutes.push(shootWindow.endMinutes)
  }
  return {
    startMinutes: Math.floor(Math.min(...startMinutes) / RANGE_ROUNDING_MINUTES) * RANGE_ROUNDING_MINUTES,
    endMinutes: Math.ceil(Math.max(...endMinutes) / RANGE_ROUNDING_MINUTES) * RANGE_ROUNDING_MINUTES,
  }
}

// The gaps between time labels the chart can use, shortest first.
const TICK_MINUTES_BY_SIZE = [5, 15, 30, 60, 120, 240, 360, 720]

// The shortest gap between time labels that keeps two labels at least
// `minimumSpacingRems` apart on a chart drawn at `remsPerHour`.
export function printedChartTickMinutesOf(remsPerHour: number, minimumSpacingRems: number): number {
  const longestTickMinutes = TICK_MINUTES_BY_SIZE[TICK_MINUTES_BY_SIZE.length - 1]
  return (
    TICK_MINUTES_BY_SIZE.find(
      (tickMinutes) => (tickMinutes / MINUTES_PER_HOUR) * remsPerHour >= minimumSpacingRems,
    ) ?? longestTickMinutes
  )
}
