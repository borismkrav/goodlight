import { afterEach, describe, expect, it, vi } from "vitest"
import type { SunChartEvent } from "../../api/types.ts"
import { formatEventTimes, sunEventKeyOf } from "./sunMath.ts"

const REYKJAVIK_ZONE = "Atlantic/Reykjavik"
const SHOOT_DATE = "2027-06-21"

function sunsetAt(start: string): SunChartEvent {
  return { kind: "sunset", label: "Sunset", start, end: null, overlaps_shoot_window: true }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("sun event times past midnight", () => {
  it("marks the sunset after midnight as the next day", () => {
    vi.stubGlobal("navigator", { languages: ["en-US"], language: "en-US" })
    const sunsetAfterMidnight = sunsetAt("2027-06-22T00:02:47+00:00")
    expect(formatEventTimes({ event: sunsetAfterMidnight, timezoneName: REYKJAVIK_ZONE, shootDate: SHOOT_DATE })).toBe(
      "00:02 (next day)",
    )
  })

  it("leaves an event on the shoot date without a note", () => {
    vi.stubGlobal("navigator", { languages: ["en-US"], language: "en-US" })
    const sunsetBeforeMidnight = sunsetAt("2027-06-21T21:30:00+00:00")
    expect(formatEventTimes({ event: sunsetBeforeMidnight, timezoneName: REYKJAVIK_ZONE, shootDate: SHOOT_DATE })).toBe(
      "21:30",
    )
  })

  it("marks a period that ends after midnight with one note", () => {
    vi.stubGlobal("navigator", { languages: ["en-US"], language: "en-US" })
    const eveningGoldenHour: SunChartEvent = {
      kind: "evening_golden_hour",
      label: "Evening golden hour",
      start: "2027-06-21T23:40:00+00:00",
      end: "2027-06-22T00:35:00+00:00",
      overlaps_shoot_window: true,
    }
    expect(formatEventTimes({ event: eveningGoldenHour, timezoneName: REYKJAVIK_ZONE, shootDate: SHOOT_DATE })).toBe(
      "23:40 – 00:35 (next day)",
    )
  })

  it("gives the two sunsets of a shoot past midnight different keys", () => {
    const sunsetOnTheShootDate = sunsetAt("2027-06-21T00:02:33+00:00")
    const sunsetOnTheNextDate = sunsetAt("2027-06-22T00:02:47+00:00")
    expect(sunEventKeyOf(sunsetOnTheShootDate)).not.toBe(sunEventKeyOf(sunsetOnTheNextDate))
  })
})
