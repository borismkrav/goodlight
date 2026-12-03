import { afterEach, describe, expect, it, vi } from "vitest"
import {
  browserLocale,
  formatCalendarDate,
  formatCalendarDateRange,
  formatClockOfDay,
  formatInstantClock,
  formatInstantDate,
  formatLocalDate,
  formatRelativeDay,
  formatTimeAgo,
  monthNamesOf,
  weekdayNamesFromMonday,
} from "./dateFormat.ts"

// Browsers and Node versions write the space around a range dash and before an
// "AM" with different space characters, so a test compares with plain spaces.
function withPlainSpaces(text: string): string {
  return text.replace(/[   ]/g, " ")
}

const originalTimeZone = process.env.TZ

afterEach(() => {
  vi.unstubAllGlobals()
  if (originalTimeZone === undefined) {
    delete process.env.TZ
  } else {
    process.env.TZ = originalTimeZone
  }
})

describe("formatCalendarDate", () => {
  it("writes a shoot day in English", () => {
    expect(formatCalendarDate("2026-10-31", "weekdayDate", "en-US")).toBe("Sat, Oct 31, 2026")
    expect(formatCalendarDate("2026-10-31", "date", "en-US")).toBe("Oct 31, 2026")
    expect(formatCalendarDate("2026-10-31", "monthDay", "en-US")).toBe("Oct 31")
    expect(formatCalendarDate("2026-10-31", "longMonthDay", "en-US")).toBe("October 31")
    expect(formatCalendarDate("2026-10-31", "longMonthYear", "en-US")).toBe("October 2026")
    expect(formatCalendarDate("2026-10-31", "shortMonthYear", "en-US")).toBe("Oct 2026")
  })

  it("writes the same day in the language it is asked for", () => {
    expect(formatCalendarDate("2026-10-31", "weekdayDate", "ja-JP")).toBe("2026年10月31日(土)")
    const germanLabel = formatCalendarDate("2026-10-31", "weekdayDate", "de-DE")
    expect(germanLabel).toContain("31")
    expect(germanLabel).toContain("Okt")
    expect(germanLabel).toContain("2026")
  })

  it("writes Arabic with Arabic month names", () => {
    const arabicLabel = formatCalendarDate("2026-10-31", "date", "ar-EG")
    expect(arabicLabel).not.toContain("Oct")
    expect(arabicLabel).toMatch(/2026|٢٠٢٦/)
    expect(arabicLabel).toMatch(/31|٣١/)
  })

  it("returns text that is not a calendar day unchanged", () => {
    expect(formatCalendarDate("next Friday", "date", "en-US")).toBe("next Friday")
    expect(formatCalendarDate("2026-10", "date", "en-US")).toBe("2026-10")
  })

  it.each(["Asia/Tokyo", "America/Los_Angeles", "Pacific/Auckland", "Pacific/Kiritimati", "UTC"])(
    "keeps the day when the browser's timezone is %s",
    (timeZone) => {
      process.env.TZ = timeZone
      expect(formatCalendarDate("2026-10-31", "date", "en-US")).toBe("Oct 31, 2026")
      expect(formatCalendarDate("2027-01-01", "date", "en-US")).toBe("Jan 1, 2027")
      expect(formatCalendarDate("2026-03-29", "date", "en-US")).toBe("Mar 29, 2026")
    },
  )
})

describe("formatLocalDate", () => {
  it("writes a date built from local parts as that same day", () => {
    expect(formatLocalDate(new Date(2026, 9, 31), "date", "en-US")).toBe("Oct 31, 2026")
    expect(formatLocalDate(new Date(2026, 9, 31, 23, 59), "monthDay", "en-US")).toBe("Oct 31")
  })
})

describe("formatCalendarDateRange", () => {
  it("joins the repeated month and year", () => {
    expect(withPlainSpaces(formatCalendarDateRange("2026-10-19", "2026-10-25", "en-US"))).toBe("Oct 19 – 25, 2026")
  })

  it("keeps both months when the range crosses a month", () => {
    expect(withPlainSpaces(formatCalendarDateRange("2026-10-26", "2026-11-01", "en-US"))).toBe("Oct 26 – Nov 1, 2026")
  })
})

describe("formatInstantDate", () => {
  it("shows the day the browser's timezone is on", () => {
    const savedAt = new Date("2026-10-30T23:30:00Z")
    process.env.TZ = "Asia/Tokyo"
    expect(formatInstantDate(savedAt, "date", "en-US")).toBe("Oct 31, 2026")
    process.env.TZ = "America/Los_Angeles"
    expect(formatInstantDate(savedAt, "date", "en-US")).toBe("Oct 30, 2026")
  })
})

describe("month and weekday names", () => {
  it("lists the months in the language asked for", () => {
    const englishMonths = monthNamesOf("en-US")
    expect(englishMonths).toHaveLength(12)
    expect(englishMonths[0]).toBe("January")
    expect(englishMonths[11]).toBe("December")
    expect(monthNamesOf("ja-JP")[0]).toBe("1月")
  })

  it("starts the weeks on Monday", () => {
    expect(weekdayNamesFromMonday("short", "en-US")).toEqual(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    expect(weekdayNamesFromMonday("narrow", "en-US")).toEqual(["M", "T", "W", "T", "F", "S", "S"])
    expect(weekdayNamesFromMonday("short", "ja-JP")[0]).toBe("月")
  })
})

describe("formatRelativeDay", () => {
  it("starts the phrase with a capital letter", () => {
    expect(formatRelativeDay(0, "en-US")).toBe("Today")
    expect(formatRelativeDay(1, "en-US")).toBe("Tomorrow")
    expect(formatRelativeDay(-1, "en-US")).toBe("Yesterday")
    expect(formatRelativeDay(9, "en-US")).toBe("In 9 days")
  })

  it("follows the language", () => {
    expect(formatRelativeDay(0, "ja-JP")).toBe("今日")
  })
})

describe("formatTimeAgo", () => {
  const now = new Date("2026-10-30T12:00:00Z")

  function minutesBefore(minuteCount: number): Date {
    return new Date(now.getTime() - minuteCount * 60_000)
  }

  it("says now for under a minute", () => {
    expect(formatTimeAgo(minutesBefore(0), now, "en-US")).toBe("Now")
  })

  it("counts minutes, hours and days", () => {
    expect(formatTimeAgo(minutesBefore(12), now, "en-US")).toBe("12 minutes ago")
    expect(formatTimeAgo(minutesBefore(3 * 60), now, "en-US")).toBe("3 hours ago")
    expect(formatTimeAgo(minutesBefore(2 * 24 * 60), now, "en-US")).toBe("2 days ago")
  })

  it("gives the date once it is more than a week old", () => {
    process.env.TZ = "UTC"
    expect(formatTimeAgo(minutesBefore(10 * 24 * 60), now, "en-US")).toBe("Oct 20, 2026")
  })
})

describe("clock times", () => {
  it("pads the hour and minute on the 24-hour clock", () => {
    expect(formatClockOfDay(6, 5)).toBe("06:05")
    expect(formatClockOfDay(0, 10)).toBe("00:10")
  })

  it("shows a moment in the shoot city's own timezone, with midnight as 00", () => {
    const sunsetInReykjavik = new Date("2026-06-22T00:02:00Z")
    expect(formatInstantClock(sunsetInReykjavik, "Atlantic/Reykjavik")).toBe("00:02")
    expect(formatInstantClock(sunsetInReykjavik, "Asia/Tokyo")).toBe("09:02")
    expect(formatInstantClock(sunsetInReykjavik, "America/New_York")).toBe("20:02")
  })

  it("uses plain digits in every language", () => {
    vi.stubGlobal("navigator", { languages: ["ar-EG"], language: "ar-EG" })
    expect(formatInstantClock(new Date("2026-06-22T16:42:00Z"), "UTC")).toBe("16:42")
  })
})

describe("browserLocale", () => {
  it("uses the browser's first language", () => {
    vi.stubGlobal("navigator", { languages: ["ja-JP", "en-US"], language: "ja-JP" })
    expect(browserLocale()).toBe("ja-JP")
  })

  it("skips a language tag the browser cannot format", () => {
    vi.stubGlobal("navigator", { languages: ["not a tag", "de-DE"], language: "not a tag" })
    expect(browserLocale()).toBe("de-DE")
  })

  it("falls back to US English with no browser", () => {
    vi.stubGlobal("navigator", undefined)
    expect(browserLocale()).toBe("en-US")
  })
})
