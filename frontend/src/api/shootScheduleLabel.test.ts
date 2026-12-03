import { afterEach, describe, expect, it, vi } from "vitest"
import {
  formatSessionLength,
  formatShootDate,
  formatShootWindowEndLabel,
  formatShootWindowLabel,
  formatShootWindowStartLabel,
  shootDateLabelOf,
  shootDateSearchWords,
  splitAddressIntoLines,
  upcomingShootCountdownLabel,
} from "./shootScheduleLabel.ts"
import type { ShootSchedule } from "./types.ts"

const scheduleOnTheShootDay: ShootSchedule = {
  subject: null,
  place_name: null,
  neighborhood: null,
  sublocality: null,
  locality: null,
  administrative_area_level_1: null,
  country: null,
  shoot_date: "2026-10-31",
  relative_day: null,
  window_start_local: null,
  window_end_local: null,
  window_starts_next_day: false,
  time_of_day: null,
  sun_window: null,
}

function stubBrowserLanguage(language: string): void {
  vi.stubGlobal("navigator", { languages: [language], language })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("shoot date labels", () => {
  it("writes the same shoot day on every screen, with its weekday", () => {
    stubBrowserLanguage("en-US")
    expect(shootDateLabelOf(scheduleOnTheShootDay)).toBe("Sat, Oct 31, 2026")
    expect(formatShootDate("2026-10-31")).toBe("Sat, Oct 31, 2026")
  })

  it("follows the browser's language", () => {
    stubBrowserLanguage("ja-JP")
    expect(shootDateLabelOf(scheduleOnTheShootDay)).toBe("2026年10月31日(土)")
  })

  it("names the shoot day's month in the browser's language for the plan search", () => {
    stubBrowserLanguage("en-US")
    expect(shootDateSearchWords("2027-03-12")).toEqual(["Fri, Mar 12, 2027", "March 2027", "Mar 2027", "2027-03-12"])
  })

  it("counts days to a shoot as a phrase in the browser's language", () => {
    stubBrowserLanguage("en-US")
    const today = new Date(2026, 9, 29)
    expect(upcomingShootCountdownLabel(scheduleOnTheShootDay, today)).toBe("In 2 days")
    expect(upcomingShootCountdownLabel({ ...scheduleOnTheShootDay, shoot_date: "2026-10-30" }, today)).toBe(
      "Tomorrow",
    )
    expect(upcomingShootCountdownLabel({ ...scheduleOnTheShootDay, shoot_date: "2026-10-29" }, today)).toBe("Today")
  })
})

describe("splitAddressIntoLines", () => {
  it("puts the street, the city with state and zip, and the country on separate lines", () => {
    expect(splitAddressIntoLines("701 S Miami Ave, Miami, FL 33131, USA")).toEqual([
      "701 S Miami Ave",
      "Miami, FL 33131",
      "USA",
    ])
  })

  it("keeps every part before the region on the street line", () => {
    expect(splitAddressIntoLines("Suite 5, 701 Brickell Avenue, Miami, FL 33131, USA")[0]).toBe(
      "Suite 5, 701 Brickell Avenue",
    )
  })

  it("has no country line when the address has only a street, a city and a state", () => {
    expect(splitAddressIntoLines("701 South Miami Avenue, Miami, Florida")).toEqual([
      "701 South Miami Avenue",
      "Miami, Florida",
    ])
  })

  it("returns a single part as one line", () => {
    expect(splitAddressIntoLines("Dumbo")).toEqual(["Dumbo"])
  })
})

describe("shoot window labels", () => {
  function windowOf(windowStartLocal: string | null, windowEndLocal: string | null, startsNextDay = false) {
    return {
      ...scheduleOnTheShootDay,
      window_start_local: windowStartLocal,
      window_end_local: windowEndLocal,
      window_starts_next_day: startsNextDay,
    }
  }

  it("writes an ordinary window as two clock times", () => {
    expect(formatShootWindowLabel(windowOf("16:00:00", "18:30:00"))).toBe("16:00 – 18:30")
    expect(formatShootWindowEndLabel(windowOf("16:00:00", "18:30:00"))).toBe("18:30")
  })

  it("marks an end before the start as the next day", () => {
    expect(formatShootWindowLabel(windowOf("22:00:00", "01:00:00"))).toBe("22:00 – 01:00 (next day)")
    expect(formatShootWindowEndLabel(windowOf("22:00:00", "01:00:00"))).toBe("01:00 (next day)")
  })

  it("marks both ends of a window that starts after midnight on the next day", () => {
    // Reykjavik, sunset on 21 June is at 00:02 on 22 June.
    const reykjavikSunset = windowOf("00:02:00", "00:32:00", true)
    expect(formatShootWindowLabel(reykjavikSunset)).toBe("00:02 (next day) – 00:32 (next day)")
    expect(formatShootWindowStartLabel(reykjavikSunset)).toBe("00:02 (next day)")
  })

  it("reads an end equal to the start as the next day", () => {
    expect(formatShootWindowEndLabel(windowOf("17:00:00", "17:00:00"))).toBe("17:00 (next day)")
  })

  it("shows only the start when there is no end, and nothing without a start", () => {
    expect(formatShootWindowLabel(windowOf("06:40:00", null))).toBe("06:40")
    expect(formatShootWindowLabel(windowOf(null, null))).toBeNull()
  })
})

describe("formatSessionLength", () => {
  it("counts the length of a window through midnight", () => {
    expect(formatSessionLength({ startMinutes: 1320, endMinutes: 1500 })).toBe("3h Working Session")
    expect(formatSessionLength({ startMinutes: 960, endMinutes: 1110 })).toBe("2h 30m Working Session")
  })

  it("counts a window that starts the next day by its own length", () => {
    expect(formatSessionLength({ startMinutes: 1442, endMinutes: 1472 })).toBe("30m Working Session")
  })

  it("counts an end equal to the start as a whole day", () => {
    expect(formatSessionLength({ startMinutes: 1020, endMinutes: 2460 })).toBe("24h Working Session")
  })
})
