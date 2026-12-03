import { formatCalendarDateRange } from "../../../dateFormat.ts"

// Date helpers for the plan calendar. Every date here is a local calendar day.
// A plan's `shoot_date` is a plain day with no timezone, so building dates from
// local parts (never `toISOString`, which converts to UTC) keeps a day from
// moving to the one before or after it.

function padTwoDigits(value: number): string {
  return String(value).padStart(2, "0")
}

// "2026-10-09", the same form as `ShootSchedule.shoot_date`, so it can be a lookup key.
export function isoDateOf(date: Date): string {
  return `${date.getFullYear()}-${padTwoDigits(date.getMonth() + 1)}-${padTwoDigits(date.getDate())}`
}

// The local calendar day that "2026-10-09" names, the reverse of `isoDateOf`.
// Built from its parts and not with `new Date("2026-10-09")`, which reads the
// text as UTC midnight and shows the day before in a timezone west of UTC.
export function dateOfIso(isoDate: string): Date {
  const [year, month, day] = isoDate.split("-").map(Number)
  return new Date(year, month - 1, day)
}

export function todayDate(): Date {
  const now = new Date()
  return new Date(now.getFullYear(), now.getMonth(), now.getDate())
}

export function addDays(date: Date, dayCount: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + dayCount)
}

export function addMonths(date: Date, monthCount: number): Date {
  // Day 1 avoids Jan 31 + 1 month rolling over into March.
  return new Date(date.getFullYear(), date.getMonth() + monthCount, 1)
}

// Weeks start on Monday, as in the design.
export function mondayOfWeek(date: Date): Date {
  const daysSinceMonday = (date.getDay() + 6) % 7
  return addDays(date, -daysSinceMonday)
}

// The weeks that cover one month. Days of the neighbouring months fill the first
// and last week, so every row has seven days.
export function weeksOfMonth(year: number, monthIndex: number): Date[][] {
  const firstDayOfMonth = new Date(year, monthIndex, 1)
  const lastDayOfMonth = new Date(year, monthIndex + 1, 0)
  const weeks: Date[][] = []
  let weekStart = mondayOfWeek(firstDayOfMonth)
  while (weekStart <= lastDayOfMonth) {
    const week: Date[] = []
    for (let dayOffset = 0; dayOffset < 7; dayOffset += 1) {
      week.push(addDays(weekStart, dayOffset))
    }
    weeks.push(week)
    weekStart = addDays(weekStart, 7)
  }
  return weeks
}

export function daysOfWeek(dateInWeek: Date): Date[] {
  const weekStart = mondayOfWeek(dateInWeek)
  return [0, 1, 2, 3, 4, 5, 6].map((dayOffset) => addDays(weekStart, dayOffset))
}

// The week as one range in the browser's language, such as "Oct 19 – 25, 2026", or
// "Oct 26 – Nov 1, 2026" when the week crosses a month.
export function weekRangeLabel(dateInWeek: Date): string {
  const weekDays = daysOfWeek(dateInWeek)
  return formatCalendarDateRange(isoDateOf(weekDays[0]), isoDateOf(weekDays[6]))
}
