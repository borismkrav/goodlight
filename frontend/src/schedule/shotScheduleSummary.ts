import type { TimelineEntry } from "../api/timelineTypes.ts"
import type { Shot } from "../api/shotTypes.ts"
import { formatMinuteRange } from "./scheduleMinutes.ts"

// What the Shot List shows about when a shot is scheduled. The shot has no time
// of its own, so the Shot List reads the Shoot Day schedule and shows what it
// finds as read-only text. The Shoot Day is the only place a time is edited.

export type ShotScheduleSummary =
  // The shot has a block of its own on the schedule.
  | { summaryKind: "own_block"; timelineEntryId: string; timeRangeText: string }
  // The shot has no block, but its setup does, so the shot is shot inside that time.
  | { summaryKind: "in_scheduled_setup"; timelineEntryId: string; timeRangeText: string }
  // Nothing on the schedule mentions the shot or its setup.
  | { summaryKind: "unscheduled" }

function findActiveBlock(entries: TimelineEntry[], matches: (entry: TimelineEntry) => boolean): TimelineEntry | null {
  return entries.find((entry) => entry.timeline_status !== "removed" && matches(entry)) ?? null
}

// Finds where one shot sits on the schedule: its own block first, then the block
// of its setup, and otherwise nothing.
export function summarizeShotSchedule(shot: Shot, entries: TimelineEntry[]): ShotScheduleSummary {
  const ownBlock = findActiveBlock(entries, (entry) => entry.shot_id === shot.shot_id)
  if (ownBlock !== null) {
    return {
      summaryKind: "own_block",
      timelineEntryId: ownBlock.timeline_entry_id,
      timeRangeText: formatMinuteRange(ownBlock.start_minute_of_shoot_day, ownBlock.end_minute_of_shoot_day),
    }
  }
  if (shot.shot_setup_id !== null) {
    const setupBlock = findActiveBlock(
      entries,
      (entry) => entry.entry_kind === "shot_setup" && entry.shot_setup_id === shot.shot_setup_id,
    )
    if (setupBlock !== null) {
      return {
        summaryKind: "in_scheduled_setup",
        timelineEntryId: setupBlock.timeline_entry_id,
        timeRangeText: formatMinuteRange(setupBlock.start_minute_of_shoot_day, setupBlock.end_minute_of_shoot_day),
      }
    }
  }
  return { summaryKind: "unscheduled" }
}

// The block that deleting a shot removes from the schedule, or null when the
// shot is not scheduled. The delete dialog uses it to warn the person.
export function findOwnBlockOfShot(shot: Shot, entries: TimelineEntry[]): TimelineEntry | null {
  return findActiveBlock(entries, (entry) => entry.shot_id === shot.shot_id)
}

// The block of a setup on the schedule, or null when the setup is not scheduled.
export function findBlockOfSetup(shotSetupId: string, entries: TimelineEntry[]): TimelineEntry | null {
  return findActiveBlock(entries, (entry) => entry.shot_setup_id === shotSetupId)
}
