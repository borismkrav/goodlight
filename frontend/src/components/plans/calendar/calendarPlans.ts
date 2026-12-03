import type { PlanListItem, ShootSchedule, TimeOfDay } from "../../../api/types.ts"
import {
  MINUTES_PER_DAY,
  shootWindowMinuteRange,
  shootWindowStartMinute,
} from "../../../schedule/scheduleMinutes.ts"
import { planListStatusOf, type PlanListStatus } from "../planStatusLabels.ts"
import { addDays, dateOfIso, isoDateOf } from "./calendarDates.ts"

// One plan placed on one calendar day: the day its shoot starts. The minutes are
// minutes since midnight of `isoDate` in the shoot's local time; an end past
// 1440 is on the next morning. They are null when the plan has no clock window yet.
export type CalendarEntry = {
  plan: PlanListItem
  isoDate: string
  startMinutes: number | null
  endMinutes: number | null
}

const timeOfDayLabels: Record<TimeOfDay, string> = {
  morning: "Morning",
  afternoon: "Afternoon",
  golden_hour: "Golden hour",
  sunset: "Sunset",
  night: "Night",
}

// Colors for a plan block, keyed by the same status the list and cards show, so a
// plan has the same color in every view. Past and archived plans are grey, as in
// the list.
export const calendarToneByPlanListStatus: Record<PlanListStatus, { dotClassName: string; borderClassName: string }> = {
  started: { dotClassName: "bg-primary", borderClassName: "border-primary/25 hover:border-primary/50" },
  gathering_schedule: { dotClassName: "bg-info", borderClassName: "border-info/30 hover:border-info/60" },
  schedule_collected: { dotClassName: "bg-primary", borderClassName: "border-primary/25 hover:border-primary/50" },
  schedule_confirmed: { dotClassName: "bg-primary", borderClassName: "border-primary/25 hover:border-primary/50" },
  gathering_draft: { dotClassName: "bg-outline", borderClassName: "border-surface-container-high hover:border-outline/50" },
  draft_submitted: { dotClassName: "bg-outline", borderClassName: "border-surface-container-high hover:border-outline/50" },
  approved: { dotClassName: "bg-tertiary", borderClassName: "border-tertiary/25 hover:border-tertiary/50" },
  failed: { dotClassName: "bg-error", borderClassName: "border-error/25 hover:border-error/60" },
  past: { dotClassName: "bg-outline/60", borderClassName: "border-surface-container-high opacity-75 hover:border-outline/50" },
  archived: { dotClassName: "bg-outline/60", borderClassName: "border-surface-container-high opacity-75 hover:border-outline/50" },
}

export function calendarToneOf(plan: PlanListItem) {
  return calendarToneByPlanListStatus[planListStatusOf(plan)]
}

// "16:30" for 990 minutes after midnight, on the 24-hour clock.
function clockLabel(minutes: number): string {
  const hour = Math.floor(minutes / 60) % 24
  const minute = minutes % 60
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`
}

// "16:30 – 18:00".
export function timeRangeLabel(startMinutes: number, endMinutes: number): string {
  return `${clockLabel(startMinutes)} – ${clockLabel(endMinutes)}`
}

// The short time text for a month cell: the clock window if the plan has one,
// otherwise the word the user gave ("Golden hour"), otherwise nothing.
export function timeLabelOf(entry: CalendarEntry): string | null {
  if (entry.startMinutes !== null && entry.endMinutes !== null) {
    return timeRangeLabel(entry.startMinutes, entry.endMinutes)
  }
  const timeOfDay = entry.plan.shoot_schedule?.time_of_day ?? null
  return timeOfDay === null ? null : timeOfDayLabels[timeOfDay]
}

// True when the entry can be drawn as a block on the week's hour grid. Both ends
// are needed because a block has a top and a height, and the block must end by
// midnight of its own day, because a day column stops there. A window that runs
// past midnight (22:00 to 01:00) goes in the "All day" row instead.
export function hasClockWindow(entry: CalendarEntry): boolean {
  return (
    entry.startMinutes !== null &&
    entry.endMinutes !== null &&
    entry.endMinutes > entry.startMinutes &&
    entry.endMinutes <= MINUTES_PER_DAY
  )
}

// A plan placed on the calendar day its shoot starts. That is the shoot date,
// except for a window that starts after midnight (`window_starts_next_day`): a
// Reykjavik sunset shoot dated 21 June that starts at 00:02 sits in the early
// hours of 22 June, which is when the person must be there. The minutes are
// counted from midnight of that day, from the same `shootWindowMinuteRange` the
// other screens read.
function calendarEntryOf(plan: PlanListItem, shootSchedule: ShootSchedule, shootDateIso: string): CalendarEntry {
  const startMinuteOfShootDay = shootWindowStartMinute(shootSchedule)
  const shootWindow = shootWindowMinuteRange(shootSchedule)
  const daysFromShootDateToStart =
    startMinuteOfShootDay === null ? 0 : Math.floor(startMinuteOfShootDay / MINUTES_PER_DAY)
  const startDayFirstMinute = daysFromShootDateToStart * MINUTES_PER_DAY
  return {
    plan,
    isoDate: isoDateOf(addDays(dateOfIso(shootDateIso), daysFromShootDateToStart)),
    startMinutes: startMinuteOfShootDay === null ? null : startMinuteOfShootDay - startDayFirstMinute,
    endMinutes: shootWindow === null ? null : shootWindow.endMinutes - startDayFirstMinute,
  }
}

function compareEntriesByStart(firstEntry: CalendarEntry, secondEntry: CalendarEntry): number {
  const firstStart = firstEntry.startMinutes ?? Number.MAX_SAFE_INTEGER
  const secondStart = secondEntry.startMinutes ?? Number.MAX_SAFE_INTEGER
  return firstStart - secondStart
}

// Groups plans by the ISO day their shoot starts (see `calendarEntryOf`). A plan
// with no `shoot_date` (still asking for a day, or only "next Friday") has no
// square to sit in, so it is left out; `undatedPlanCount` lets the page say so.
export function groupPlansByDay(plans: PlanListItem[]): { entriesByIsoDate: Map<string, CalendarEntry[]>; undatedPlanCount: number } {
  const entriesByIsoDate = new Map<string, CalendarEntry[]>()
  let undatedPlanCount = 0
  for (const plan of plans) {
    const shootSchedule = plan.shoot_schedule
    const isoDate = shootSchedule?.shoot_date ?? null
    if (shootSchedule === null || isoDate === null) {
      undatedPlanCount += 1
      continue
    }
    const entry = calendarEntryOf(plan, shootSchedule, isoDate)
    const entriesOfDay = entriesByIsoDate.get(entry.isoDate) ?? []
    entriesOfDay.push(entry)
    entriesByIsoDate.set(entry.isoDate, entriesOfDay)
  }
  for (const entriesOfDay of entriesByIsoDate.values()) {
    entriesOfDay.sort(compareEntriesByStart)
  }
  return { entriesByIsoDate, undatedPlanCount }
}

// One block on the week grid and where it sits among blocks that overlap it in time.
export type PositionedEntry = { entry: CalendarEntry; columnIndex: number; columnCount: number }

// Puts overlapping blocks side by side, like Google Calendar. Entries are walked in
// start order. A run of entries that overlap each other is one cluster; inside a
// cluster each entry takes the first column whose last block has already ended.
// Every entry of the cluster then shares the cluster's column count as its width.
export function positionOverlappingEntries(timedEntries: CalendarEntry[]): PositionedEntry[] {
  const positionedEntries: PositionedEntry[] = []
  let clusterEntries: { entry: CalendarEntry; columnIndex: number }[] = []
  let columnEndMinutes: number[] = []
  let clusterEndMinutes = -1

  function finishCluster() {
    for (const clusterEntry of clusterEntries) {
      positionedEntries.push({ ...clusterEntry, columnCount: columnEndMinutes.length })
    }
    clusterEntries = []
    columnEndMinutes = []
  }

  for (const entry of timedEntries) {
    const startMinutes = entry.startMinutes as number
    const endMinutes = entry.endMinutes as number
    if (startMinutes >= clusterEndMinutes) {
      finishCluster()
    }
    let columnIndex = columnEndMinutes.findIndex((columnEnd) => columnEnd <= startMinutes)
    if (columnIndex === -1) {
      columnIndex = columnEndMinutes.length
      columnEndMinutes.push(endMinutes)
    } else {
      columnEndMinutes[columnIndex] = endMinutes
    }
    clusterEntries.push({ entry, columnIndex })
    clusterEndMinutes = Math.max(clusterEndMinutes, endMinutes)
  }
  finishCluster()
  return positionedEntries
}
