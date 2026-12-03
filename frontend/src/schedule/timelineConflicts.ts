import type { TimelineEntry } from "../api/timelineTypes.ts"
import { clockTimesAffectedByClockChange, type ClockChange } from "./clockChange.ts"
import type { MinuteRange } from "./scheduleMinutes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"

// The checks that flag a schedule problem without ever changing the schedule.
// Overlap is not always wrong (two locations may run at once on purpose), and a block
// outside its setup or the shoot window may be intended, so these only describe
// what they find. The chart marks the blocks and lists the findings under it.

export type TimelineConflict =
  // Two blocks of one row (one location) share time, and neither contains the other on purpose.
  | { conflictKind: "overlap"; timelineEntryIds: [string, string] }
  // A block that belongs inside the shoot window (a shot, a setup, a break or an
  // "other" activity such as cutting the cake) starts before it opens or ends
  // after it closes.
  | { conflictKind: "outside_shoot_window"; timelineEntryIds: [string] }
  // A shot block lies partly or wholly outside the block of its own setup.
  | { conflictKind: "outside_setup"; timelineEntryIds: [string, string] }
  // A block is in or across the hour the clocks skip or repeat on the shoot date,
  // so its clock times there are not real and its length is off by that hour.
  | { conflictKind: "clock_change"; timelineEntryIds: [string] }

function isActive(entry: TimelineEntry): boolean {
  return entry.timeline_status !== "removed"
}

// Whether a block is expected to sit inside the shoot window. Shots and setups
// are the shooting itself. A break and an "other" activity (the cake cutting at a
// wedding) happen during the shoot, so one that runs past the window's end is a
// schedule problem. Arriving, lighting setup, travel and packing up happen
// around the window on purpose, so they are never flagged for it.
function belongsInsideShootWindow(entry: TimelineEntry): boolean {
  const insideWindowKinds: TimelineEntry["entry_kind"][] = ["shot", "shot_setup", "break", "other"]
  return insideWindowKinds.includes(entry.entry_kind)
}

function rangesShareTime(first: TimelineEntry, second: TimelineEntry): boolean {
  return (
    first.start_minute_of_shoot_day < second.end_minute_of_shoot_day &&
    second.start_minute_of_shoot_day < first.end_minute_of_shoot_day
  )
}

// The setup block that holds the shot block, when the shot's setup is scheduled.
// A shot block inside its own setup block is where the setup gets its length
// from, so it is not an overlap. The two blocks are always in the same row,
// because both rows come from the location of that one setup
// (`scheduleRows.ts`), so the row is not compared here.
function findContainingSetupBlock(
  shotEntry: TimelineEntry,
  entries: TimelineEntry[],
  shotSetupIdByShotId: ReadonlyMap<string, string | null>,
): TimelineEntry | null {
  if (shotEntry.entry_kind !== "shot" || shotEntry.shot_id === null) {
    return null
  }
  const shotSetupId = shotSetupIdByShotId.get(shotEntry.shot_id) ?? null
  if (shotSetupId === null) {
    return null
  }
  return (
    entries.find(
      (entry) =>
        entry.entry_kind === "shot_setup" &&
        entry.shot_setup_id === shotSetupId &&
        isActive(entry),
    ) ?? null
  )
}

// Every problem on the schedule. `shotSetupIdByShotId` says which creative setup
// each shot belongs to, which decides whether a shot block sitting inside a
// setup block is intended. `shootWindow` is null when the plan has none yet.
// `rowKeyOfEntry` says which row each block is in: only two blocks of one row
// can overlap, because a different location is a different place to be.
// `clockChange` is the clocks changing on the shoot date (`clockChangeOnShootDate`),
// or null on an ordinary day.
export function findTimelineConflicts({
  entries,
  shootWindow,
  shotSetupIdByShotId,
  rowKeyOfEntry,
  clockChange,
}: {
  entries: TimelineEntry[]
  shootWindow: MinuteRange | null
  shotSetupIdByShotId: ReadonlyMap<string, string | null>
  rowKeyOfEntry: RowKeyOfEntry
  clockChange: ClockChange | null
}): TimelineConflict[] {
  const activeEntries = entries.filter(isActive)
  const conflicts: TimelineConflict[] = []

  for (let firstIndex = 0; firstIndex < activeEntries.length; firstIndex += 1) {
    const firstEntry = activeEntries[firstIndex]
    for (let secondIndex = firstIndex + 1; secondIndex < activeEntries.length; secondIndex += 1) {
      const secondEntry = activeEntries[secondIndex]
      const areInOneRow = rowKeyOfEntry(firstEntry) === rowKeyOfEntry(secondEntry)
      if (!areInOneRow || !rangesShareTime(firstEntry, secondEntry)) {
        continue
      }
      const firstIsInsideSecond =
        findContainingSetupBlock(firstEntry, activeEntries, shotSetupIdByShotId)?.timeline_entry_id ===
        secondEntry.timeline_entry_id
      const secondIsInsideFirst =
        findContainingSetupBlock(secondEntry, activeEntries, shotSetupIdByShotId)?.timeline_entry_id ===
        firstEntry.timeline_entry_id
      if (!firstIsInsideSecond && !secondIsInsideFirst) {
        conflicts.push({
          conflictKind: "overlap",
          timelineEntryIds: [firstEntry.timeline_entry_id, secondEntry.timeline_entry_id],
        })
      }
    }
  }

  if (shootWindow !== null) {
    for (const entry of activeEntries) {
      const startsBeforeWindow = entry.start_minute_of_shoot_day < shootWindow.startMinutes
      const endsAfterWindow = entry.end_minute_of_shoot_day > shootWindow.endMinutes
      if (belongsInsideShootWindow(entry) && (startsBeforeWindow || endsAfterWindow)) {
        conflicts.push({ conflictKind: "outside_shoot_window", timelineEntryIds: [entry.timeline_entry_id] })
      }
    }
  }

  for (const entry of activeEntries) {
    const setupBlock = findContainingSetupBlock(entry, activeEntries, shotSetupIdByShotId)
    if (setupBlock === null) {
      continue
    }
    const startsBeforeSetup = entry.start_minute_of_shoot_day < setupBlock.start_minute_of_shoot_day
    const endsAfterSetup = entry.end_minute_of_shoot_day > setupBlock.end_minute_of_shoot_day
    if (startsBeforeSetup || endsAfterSetup) {
      conflicts.push({
        conflictKind: "outside_setup",
        timelineEntryIds: [entry.timeline_entry_id, setupBlock.timeline_entry_id],
      })
    }
  }

  if (clockChange !== null) {
    const affectedClockTimes = clockTimesAffectedByClockChange(clockChange)
    for (const entry of activeEntries) {
      const touchesAffectedClockTimes =
        entry.start_minute_of_shoot_day < affectedClockTimes.endMinutes &&
        entry.end_minute_of_shoot_day > affectedClockTimes.startMinutes
      if (touchesAffectedClockTimes) {
        conflicts.push({ conflictKind: "clock_change", timelineEntryIds: [entry.timeline_entry_id] })
      }
    }
  }
  return conflicts
}

// The ids of the blocks named by any conflict, so the chart can ring them.
export function conflictedEntryIdsOf(conflicts: TimelineConflict[]): Set<string> {
  const conflictedEntryIds = new Set<string>()
  for (const conflict of conflicts) {
    for (const timelineEntryId of conflict.timelineEntryIds) {
      conflictedEntryIds.add(timelineEntryId)
    }
  }
  return conflictedEntryIds
}
