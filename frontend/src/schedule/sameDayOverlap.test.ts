import { describe, expect, it } from "vitest"
import { relationOfSameDayWindows, sameDayHeadlineFor } from "./sameDayOverlap.ts"

const morning = { window_start_local: "09:00", window_end_local: "11:00", window_starts_next_day: false }

describe("relationOfSameDayWindows", () => {
  it("is overlaps when the windows share some minutes", () => {
    const other = { window_start_local: "10:00:00", window_end_local: "12:00:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(morning, other)).toBe("overlaps")
  })

  it("is overlaps when one window is inside the other", () => {
    const other = { window_start_local: "09:30", window_end_local: "10:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(morning, other)).toBe("overlaps")
  })

  it("is separate when the other shoot is hours later", () => {
    const other = { window_start_local: "15:00", window_end_local: "17:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(morning, other)).toBe("separate")
  })

  it("is separate when one window ends the minute the other starts", () => {
    const other = { window_start_local: "11:00", window_end_local: "13:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(morning, other)).toBe("separate")
  })

  it("is unknown when the other plan has no times", () => {
    const other = { window_start_local: null, window_end_local: null, window_starts_next_day: false }
    expect(relationOfSameDayWindows(morning, other)).toBe("unknown")
  })

  it("is unknown when this plan has no end time", () => {
    const own = { window_start_local: "09:00", window_end_local: null, window_starts_next_day: false }
    expect(relationOfSameDayWindows(own, morning)).toBe("unknown")
  })

  it("counts a window past midnight as ending the next morning", () => {
    const nightShoot = { window_start_local: "22:00", window_end_local: "01:00", window_starts_next_day: false }
    const lateEvening = { window_start_local: "23:00", window_end_local: "23:30", window_starts_next_day: false }
    expect(relationOfSameDayWindows(nightShoot, lateEvening)).toBe("overlaps")
  })

  it("does not overlap an early-morning shoot with a window that ends after midnight", () => {
    // The 00:30 to 02:00 plan sits on the shoot date's own morning, before 22:00.
    const nightShoot = { window_start_local: "22:00", window_end_local: "01:00", window_starts_next_day: false }
    const earlyMorning = { window_start_local: "00:30", window_end_local: "02:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(nightShoot, earlyMorning)).toBe("separate")
  })

  it("places a window that starts the next day after a window past midnight", () => {
    // 00:02 on the day after the shoot date is minute 1442, after 22:00 to 01:00 begins.
    const nightShoot = { window_start_local: "22:00", window_end_local: "01:00", window_starts_next_day: false }
    const reykjavikSunset = { window_start_local: "00:02", window_end_local: "00:32", window_starts_next_day: true }
    expect(relationOfSameDayWindows(nightShoot, reykjavikSunset)).toBe("overlaps")
    expect(relationOfSameDayWindows(morning, reykjavikSunset)).toBe("separate")
  })

  it("is unknown when this plan has no schedule", () => {
    expect(relationOfSameDayWindows(null, morning)).toBe("unknown")
  })

  it("overlaps two windows that both run past midnight", () => {
    const nightShoot = { window_start_local: "22:00", window_end_local: "01:00", window_starts_next_day: false }
    const otherNightShoot = { window_start_local: "23:30", window_end_local: "02:00", window_starts_next_day: false }
    expect(relationOfSameDayWindows(nightShoot, otherNightShoot)).toBe("overlaps")
  })
})

describe("sameDayHeadlineFor", () => {
  it("keeps the plain wording when no times are known", () => {
    expect(sameDayHeadlineFor(["unknown"])).toBe("You already have a confirmed shoot on this day.")
  })

  it("says the times differ when every other shoot is apart", () => {
    expect(sameDayHeadlineFor(["separate", "separate"])).toContain("different time")
  })

  it("says same time when any shoot overlaps, even if another is apart", () => {
    expect(sameDayHeadlineFor(["separate", "overlaps"])).toContain("same time")
  })

  it("keeps the plain wording when only some times are known", () => {
    expect(sameDayHeadlineFor(["separate", "unknown"])).toBe("You already have a confirmed shoot on this day.")
  })
})
