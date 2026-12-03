import { describe, expect, it } from "vitest"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { printedChartRangeOf, printedChartTickMinutesOf } from "./printChartRange.ts"

function entryBetween(startMinute: number, endMinute: number): TimelineEntry {
  return { start_minute_of_shoot_day: startMinute, end_minute_of_shoot_day: endMinute } as TimelineEntry
}

describe("printedChartRangeOf", () => {
  it("spans the blocks when they run past the shoot window", () => {
    const range = printedChartRangeOf({
      entries: [entryBetween(405, 420), entryBetween(500, 560)],
      shootWindow: { startMinutes: 420, endMinutes: 480 },
    })

    expect(range).toEqual({ startMinutes: 390, endMinutes: 570 })
  })

  it("spans the shoot window when the blocks cover less of the day", () => {
    const range = printedChartRangeOf({
      entries: [entryBetween(450, 470)],
      shootWindow: { startMinutes: 405, endMinutes: 540 },
    })

    expect(range).toEqual({ startMinutes: 390, endMinutes: 540 })
  })

  it("spans only the blocks when the plan has no shoot window", () => {
    const range = printedChartRangeOf({ entries: [entryBetween(450, 500)], shootWindow: null })

    expect(range).toEqual({ startMinutes: 450, endMinutes: 510 })
  })

  it("counts a window that runs past midnight", () => {
    const range = printedChartRangeOf({
      entries: [entryBetween(1300, 1320)],
      shootWindow: { startMinutes: 1260, endMinutes: 1500 },
    })

    expect(range).toEqual({ startMinutes: 1260, endMinutes: 1500 })
  })
})

describe("printedChartTickMinutesOf", () => {
  it("labels every 15 minutes on a tall chart and every 2 hours on a compressed one", () => {
    expect(printedChartTickMinutesOf(24, 2.5)).toBe(15)
    expect(printedChartTickMinutesOf(4, 2.5)).toBe(60)
    expect(printedChartTickMinutesOf(1.5, 2.5)).toBe(120)
  })
})
