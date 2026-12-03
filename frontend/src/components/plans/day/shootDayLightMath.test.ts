import { describe, expect, it } from "vitest"
import type { Plan } from "../../../api/types.ts"
import { scheduleRangeOf, shootWindowMinutesOfPlan } from "./shootDayLightMath.ts"

// A plan with only the fields the window math reads. The rest are left out on
// purpose, so a rule that starts reading another field fails here and gets a test.
function confirmedPlanWithWindow(windowStartLocal: string, windowEndLocal: string, startsNextDay: boolean): Plan {
  return {
    shoot_schedule_status: "confirmed",
    shoot_schedule: {
      shoot_date: "2026-06-21",
      window_start_local: windowStartLocal,
      window_end_local: windowEndLocal,
      window_starts_next_day: startsNextDay,
    },
  } as unknown as Plan
}

describe("shootWindowMinutesOfPlan", () => {
  it("places a window that starts the next day after midnight of the shoot date", () => {
    // Reykjavik, sunset on 21 June is at 00:02 on 22 June.
    const reykjavikSunsetPlan = confirmedPlanWithWindow("00:02:00", "00:32:00", true)
    expect(shootWindowMinutesOfPlan(reykjavikSunsetPlan)).toEqual({ startMinutes: 1442, endMinutes: 1472 })
  })

  it("reads an end equal to the start as the next day", () => {
    const wholeDayPlan = confirmedPlanWithWindow("17:00:00", "17:00:00", false)
    expect(shootWindowMinutesOfPlan(wholeDayPlan)).toEqual({ startMinutes: 1020, endMinutes: 2460 })
  })

  it("has no window while the schedule is not confirmed", () => {
    const draftPlan = { ...confirmedPlanWithWindow("17:00:00", "18:00:00", false), shoot_schedule_status: "schedule_collected" }
    expect(shootWindowMinutesOfPlan(draftPlan as Plan)).toBeNull()
  })
})

describe("scheduleRangeOf", () => {
  it("draws the hours after midnight for a window that starts the next day", () => {
    const shootWindow = shootWindowMinutesOfPlan(confirmedPlanWithWindow("00:02:00", "00:32:00", true))
    expect(scheduleRangeOf({ shootDay: null, shootWindow, entries: [] })).toEqual({
      startMinutes: 1380,
      endMinutes: 1560,
    })
  })
})
