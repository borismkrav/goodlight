import { describe, expect, it } from "vitest"
import type { PlanListItem } from "../../../api/types.ts"
import { groupPlansByDay, hasClockWindow, timeLabelOf } from "./calendarPlans.ts"

// A plan with only the fields the calendar reads. The rest are left out on
// purpose, so a rule that starts reading another field fails here and gets a test.
function planWithWindow(windowStartLocal: string, windowEndLocal: string, startsNextDay: boolean): PlanListItem {
  return {
    plan_id: "plan-1",
    shoot_schedule: {
      shoot_date: "2026-06-21",
      window_start_local: windowStartLocal,
      window_end_local: windowEndLocal,
      window_starts_next_day: startsNextDay,
      time_of_day: null,
    },
  } as unknown as PlanListItem
}

describe("groupPlansByDay", () => {
  it("puts a window that starts the next day in the early hours of that day", () => {
    // Reykjavik, sunset on 21 June is at 00:02 on 22 June.
    const { entriesByIsoDate } = groupPlansByDay([planWithWindow("00:02:00", "00:32:00", true)])
    expect(entriesByIsoDate.has("2026-06-21")).toBe(false)
    const [entry] = entriesByIsoDate.get("2026-06-22") ?? []
    expect(entry).toMatchObject({ startMinutes: 2, endMinutes: 32 })
    expect(hasClockWindow(entry)).toBe(true)
    expect(timeLabelOf(entry)).toBe("00:02 – 00:32")
  })

  it("keeps an ordinary window on the shoot date", () => {
    const { entriesByIsoDate } = groupPlansByDay([planWithWindow("17:15:00", "18:45:00", false)])
    const [entry] = entriesByIsoDate.get("2026-06-21") ?? []
    expect(entry).toMatchObject({ startMinutes: 1035, endMinutes: 1125 })
    expect(hasClockWindow(entry)).toBe(true)
  })

  it("keeps a window that runs past midnight on its start day, off the hour grid", () => {
    const { entriesByIsoDate } = groupPlansByDay([planWithWindow("22:00:00", "01:00:00", false)])
    const [entry] = entriesByIsoDate.get("2026-06-21") ?? []
    expect(entry).toMatchObject({ startMinutes: 1320, endMinutes: 1500 })
    expect(hasClockWindow(entry)).toBe(false)
    expect(timeLabelOf(entry)).toBe("22:00 – 01:00")
  })
})
