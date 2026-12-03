import { describe, expect, it } from "vitest"
import {
  clockLabelOfMinuteWithDayNote,
  clockTextOfMinute,
  DEFAULT_SCHEDULE_ZOOM,
  formatDurationMinutes,
  formatMinuteRange,
  minuteOfClockText,
  minuteOfClockTextInWindow,
  minuteToRems,
  nextLongerShotDurationMinutes,
  nextShorterShotDurationMinutes,
  remsToMinute,
  roundMinuteUpToStep,
  shootWindowMinuteRange,
  snapMinuteToStep,
  snapMinuteToWholeMinute,
  snapShotDurationMinutes,
  windowRunsPastMidnight,
} from "./scheduleMinutes.ts"

describe("roundMinuteUpToStep", () => {
  it("moves a minute forward to the next 5-minute mark and keeps a mark as it is", () => {
    expect(roundMinuteUpToStep(377)).toBe(380)
    expect(roundMinuteUpToStep(376)).toBe(380)
    expect(roundMinuteUpToStep(380)).toBe(380)
  })
})

describe("snapMinuteToStep", () => {
  it("moves a minute to the nearest 5-minute mark", () => {
    expect(snapMinuteToStep(1022)).toBe(1020)
    expect(snapMinuteToStep(1023)).toBe(1025)
    expect(snapMinuteToStep(1025)).toBe(1025)
  })
})

describe("minuteOfClockText", () => {
  it("reads HH:MM and HH:MM:SS the same way", () => {
    expect(minuteOfClockText("17:15")).toBe(1035)
    expect(minuteOfClockText("17:15:00")).toBe(1035)
    expect(minuteOfClockText("00:00")).toBe(0)
  })
})

describe("clockTextOfMinute", () => {
  it("writes a minute of the shoot day as a clock time", () => {
    expect(clockTextOfMinute(1035)).toBe("17:15")
    expect(clockTextOfMinute(0)).toBe("00:00")
  })

  it("reads a minute past midnight as the next morning's clock time", () => {
    expect(clockTextOfMinute(1500)).toBe("01:00")
    expect(clockTextOfMinute(1440)).toBe("00:00")
  })

  it("wraps a negative minute back onto the previous clock day", () => {
    expect(clockTextOfMinute(-30)).toBe("23:30")
  })
})

describe("formatMinuteRange", () => {
  it("joins two clock times with an en dash", () => {
    expect(formatMinuteRange(1035, 1080)).toBe("17:15–18:00")
  })

  it("shows a block that runs past midnight on the clock", () => {
    expect(formatMinuteRange(1410, 1470)).toBe("23:30–00:30")
  })
})

describe("formatDurationMinutes", () => {
  it("writes minutes, whole hours, and hours with minutes", () => {
    expect(formatDurationMinutes(20)).toBe("20 min")
    expect(formatDurationMinutes(60)).toBe("1 h")
    expect(formatDurationMinutes(75)).toBe("1 h 15 min")
  })
})

describe("shootWindowMinuteRange", () => {
  function clockTimesOf(windowStartLocal: string | null, windowEndLocal: string | null, startsNextDay = false) {
    return {
      window_start_local: windowStartLocal,
      window_end_local: windowEndLocal,
      window_starts_next_day: startsNextDay,
    }
  }

  it("reads an ordinary window on the shoot date", () => {
    expect(shootWindowMinuteRange(clockTimesOf("17:15:00", "18:45:00"))).toEqual({ startMinutes: 1035, endMinutes: 1125 })
  })

  it("puts an end before the start on the next morning", () => {
    expect(shootWindowMinuteRange(clockTimesOf("22:00:00", "01:00:00"))).toEqual({ startMinutes: 1320, endMinutes: 1500 })
  })

  it("puts a start flagged as the next day after midnight, with its end on the same day", () => {
    // Reykjavik, sunset on 21 June is at 00:02 on 22 June.
    expect(shootWindowMinuteRange(clockTimesOf("00:02:00", "00:32:00", true))).toEqual({
      startMinutes: 1442,
      endMinutes: 1472,
    })
  })

  it("reads an end equal to the start as the next day", () => {
    expect(shootWindowMinuteRange(clockTimesOf("17:00:00", "17:00:00"))).toEqual({ startMinutes: 1020, endMinutes: 2460 })
  })

  it("has no range while a time is missing", () => {
    expect(shootWindowMinuteRange(clockTimesOf("17:00:00", null))).toBeNull()
    expect(shootWindowMinuteRange(clockTimesOf(null, "18:00:00"))).toBeNull()
  })
})

describe("windowRunsPastMidnight", () => {
  it("is true when the end is on a later clock day than the start", () => {
    expect(windowRunsPastMidnight({ startMinutes: 1320, endMinutes: 1500 })).toBe(true)
  })

  it("is false for a window that starts and ends on the next day", () => {
    expect(windowRunsPastMidnight({ startMinutes: 1442, endMinutes: 1472 })).toBe(false)
  })
})

describe("clockLabelOfMinuteWithDayNote", () => {
  it("adds the day only when the minute is not on the shoot date", () => {
    expect(clockLabelOfMinuteWithDayNote(1035)).toBe("17:15")
    expect(clockLabelOfMinuteWithDayNote(1442)).toBe("00:02 (next day)")
  })
})

describe("minuteOfClockTextInWindow", () => {
  const eveningWindow = { startMinutes: 1020, endMinutes: 1140 }
  const nightWindowPastMidnight = { startMinutes: 1380, endMinutes: 1500 }

  it("reads a time on the shoot date for an ordinary window", () => {
    expect(minuteOfClockTextInWindow("17:30", eveningWindow)).toBe(1050)
    expect(minuteOfClockTextInWindow("00:30", eveningWindow)).toBe(30)
  })

  it("reads a time before the start of a window past midnight as the next morning", () => {
    expect(minuteOfClockTextInWindow("00:30", nightWindowPastMidnight)).toBe(1470)
  })

  it("keeps a time at or after the start of a window past midnight on the shoot date", () => {
    expect(minuteOfClockTextInWindow("23:30", nightWindowPastMidnight)).toBe(1410)
    expect(minuteOfClockTextInWindow("23:00", nightWindowPastMidnight)).toBe(1380)
  })

  it("reads a time on the next day when the window starts the next day", () => {
    const nextDayWindow = { startMinutes: 1442, endMinutes: 1472 }
    expect(minuteOfClockTextInWindow("00:10", nextDayWindow)).toBe(1450)
    expect(minuteOfClockTextInWindow("23:00", nextDayWindow)).toBe(2820)
  })

  it("reads a time on a window that ends exactly at midnight as the next day's midnight", () => {
    const windowEndingAtMidnight = { startMinutes: 1380, endMinutes: 1440 }
    expect(minuteOfClockTextInWindow("00:00", windowEndingAtMidnight)).toBe(1440)
  })

  it("reads the time on the shoot date when there is no window", () => {
    expect(minuteOfClockTextInWindow("00:30", null)).toBe(30)
  })
})

describe("minuteToRems and remsToMinute", () => {
  it("places a minute on the chart and finds it again from the position", () => {
    const rangeStartMinute = 960
    const remsPerHour = 12
    const rems = minuteToRems(1050, rangeStartMinute, remsPerHour)
    expect(rems).toBe(18)
    expect(remsToMinute(rems, rangeStartMinute, remsPerHour)).toBe(1050)
  })
})

describe("DEFAULT_SCHEDULE_ZOOM", () => {
  it("opens the chart at 15 minutes", () => {
    expect(DEFAULT_SCHEDULE_ZOOM.zoomKey).toBe("quarter_hour")
    expect(DEFAULT_SCHEDULE_ZOOM.tickMinutes).toBe(15)
  })
})

describe("shot length steps", () => {
  it("rounds a length to a whole minute up to 10 minutes and to 5 minutes above", () => {
    expect(snapShotDurationMinutes(0.2)).toBe(1)
    expect(snapShotDurationMinutes(3.4)).toBe(3)
    expect(snapShotDurationMinutes(7.6)).toBe(8)
    expect(snapShotDurationMinutes(10)).toBe(10)
    expect(snapShotDurationMinutes(12.4)).toBe(10)
    expect(snapShotDurationMinutes(12.6)).toBe(15)
    expect(snapShotDurationMinutes(22)).toBe(20)
    expect(snapShotDurationMinutes(23)).toBe(25)
  })

  it("steps one minute up to 10 minutes and 5 minutes from there", () => {
    expect(nextLongerShotDurationMinutes(5)).toBe(6)
    expect(nextLongerShotDurationMinutes(9)).toBe(10)
    expect(nextLongerShotDurationMinutes(10)).toBe(15)
    expect(nextLongerShotDurationMinutes(12)).toBe(15)
    expect(nextShorterShotDurationMinutes(20)).toBe(15)
    expect(nextShorterShotDurationMinutes(15)).toBe(10)
    expect(nextShorterShotDurationMinutes(12)).toBe(10)
    expect(nextShorterShotDurationMinutes(10)).toBe(9)
    expect(nextShorterShotDurationMinutes(1)).toBe(1)
  })

  it("snaps a start to the nearest whole minute", () => {
    expect(snapMinuteToWholeMinute(607.4)).toBe(607)
    expect(snapMinuteToWholeMinute(607.6)).toBe(608)
  })
})
