// Says how another plan's shoot window sits against this plan's on the same
// date: at the same time, or apart. The "same day" warning uses it, because a
// shoot from 09:00 to 11:00 and another from 15:00 to 17:00 are both on one day
// and still do not collide, while two shoots from 09:00 to 11:00 and 10:00 to
// 12:00 do.

import { shootWindowMinuteRange, type ShootWindowClockTimes } from "./scheduleMinutes.ts"

// How two windows on one date relate.
// - "overlaps": some minute is inside both windows.
// - "separate": one window ends before or when the other starts.
// - "unknown": one of the plans has no start or no end time yet, so nothing can be compared.
export type SameDayRelation = "overlaps" | "separate" | "unknown"

// Compares this plan's window with another plan's window. Both are turned into
// minutes of the shoot date by `shootWindowMinuteRange`, so a window that ends
// after midnight (22:00 to 01:00) or starts after it (00:02 on the next day) is
// compared at its real time. Windows that only touch (one ends at 11:00 and the
// other starts at 11:00) are "separate", because no minute is in both. A plan
// with no schedule (null) is "unknown".
export function relationOfSameDayWindows(
  ownWindow: ShootWindowClockTimes | null,
  otherWindow: ShootWindowClockTimes | null,
): SameDayRelation {
  const ownRange = ownWindow === null ? null : shootWindowMinuteRange(ownWindow)
  const otherRange = otherWindow === null ? null : shootWindowMinuteRange(otherWindow)
  if (ownRange === null || otherRange === null) {
    return "unknown"
  }
  const startsBeforeOtherEnds = ownRange.startMinutes < otherRange.endMinutes
  const endsAfterOtherStarts = otherRange.startMinutes < ownRange.endMinutes
  return startsBeforeOtherEnds && endsAfterOtherStarts ? "overlaps" : "separate"
}

// The sentence above the list of other shoots. It names the worst case among
// them, because one overlapping shoot is what the person must act on even when
// another shoot that day is apart. When no times are known it keeps the plain
// wording that says only that the day is taken.
export function sameDayHeadlineFor(relations: SameDayRelation[]): string {
  if (relations.includes("overlaps")) {
    return "You already have a confirmed shoot at the same time as this one."
  }
  const everyTimeIsKnown = relations.length > 0 && relations.every((relation) => relation === "separate")
  if (everyTimeIsKnown) {
    return "You already have a confirmed shoot on this day, at a different time."
  }
  return "You already have a confirmed shoot on this day."
}
