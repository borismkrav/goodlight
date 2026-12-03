import { describe, expect, it } from "vitest"
import { clockChangeOnShootDate, clockTimesAffectedByClockChange } from "./clockChange.ts"

describe("clockChangeOnShootDate", () => {
  it("finds New York's clocks going forward at 02:00 on 14 March 2027", () => {
    expect(clockChangeOnShootDate("America/New_York", "2027-03-14")).toEqual({ changeMinute: 120, shiftMinutes: 60 })
  })

  it("finds New York's clocks going back at 02:00 on 7 November 2027", () => {
    expect(clockChangeOnShootDate("America/New_York", "2027-11-07")).toEqual({ changeMinute: 120, shiftMinutes: -60 })
  })

  it("finds London's clocks going forward at 01:00 on 28 March 2027", () => {
    expect(clockChangeOnShootDate("Europe/London", "2027-03-28")).toEqual({ changeMinute: 60, shiftMinutes: 60 })
  })

  it("finds no change on an ordinary day or in a place with no daylight saving", () => {
    expect(clockChangeOnShootDate("America/New_York", "2027-03-13")).toBeNull()
    expect(clockChangeOnShootDate("Asia/Tokyo", "2027-03-14")).toBeNull()
  })
})

describe("clockTimesAffectedByClockChange", () => {
  it("is the skipped hour going forward and the repeated hour going back", () => {
    expect(clockTimesAffectedByClockChange({ changeMinute: 120, shiftMinutes: 60 })).toEqual({
      startMinutes: 120,
      endMinutes: 180,
    })
    expect(clockTimesAffectedByClockChange({ changeMinute: 120, shiftMinutes: -60 })).toEqual({
      startMinutes: 60,
      endMinutes: 120,
    })
  })
})
