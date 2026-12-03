import type { TimelineEntry } from "../api/timelineTypes.ts"
import { formatDurationMinutes } from "./scheduleMinutes.ts"

// The numbers shown while a person drags an edge on the Shoot Day chart, so they
// can see how much longer or shorter the block gets. For a shot, that is the shot's
// length and what it does to its setup's total: the shot's text is drawn beside
// the shot's block and the setup's text beside the setup's block. For a setup, it is
// the setup's own new total, drawn beside the setup's block. Each reads like
// "8 min (+3 min)".

type ShotSetupIdByShotId = ReadonlyMap<string, string | null>

export type ResizeReadout = {
  // The dragged block's new length: the shot's, or the setup's own total.
  draggedBlockText: string
  // The setup block that follows a dragged shot, with its name and new total, or
  // null for both when the shot is in no setup that is on the schedule, or when the
  // dragged block is a setup.
  setupEntryId: string | null
  setupText: string | null
}

function durationMinutesOf(entry: TimelineEntry): number {
  return entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day
}

// "8 min", or "8 min (+3 min)" / "8 min (−2 min)" when the length changed.
export function formatDurationWithChange(durationMinutes: number, changeMinutes: number): string {
  const durationText = formatDurationMinutes(durationMinutes)
  if (changeMinutes === 0) {
    return durationText
  }
  const signText = changeMinutes > 0 ? "+" : "−"
  return `${durationText} (${signText}${formatDurationMinutes(Math.abs(changeMinutes))})`
}

// Builds the readout for a shot or setup block whose edge is being dragged.
// `drawnEntries` are the blocks as the chart draws them (the dragged block already
// at its dragged length, a shot's setup already following), and `savedEntries` are
// the same blocks before the drag. Returns null for any other block.
export function buildResizeReadout({
  draggedEntryId,
  drawnEntries,
  savedEntries,
  shotSetupIdByShotId,
  setupNameById,
}: {
  draggedEntryId: string
  drawnEntries: TimelineEntry[]
  savedEntries: TimelineEntry[]
  shotSetupIdByShotId: ShotSetupIdByShotId
  setupNameById: ReadonlyMap<string, string>
}): ResizeReadout | null {
  const drawnShot = drawnEntries.find((entry) => entry.timeline_entry_id === draggedEntryId)
  const savedShot = savedEntries.find((entry) => entry.timeline_entry_id === draggedEntryId)
  if (
    drawnShot === undefined ||
    savedShot === undefined ||
    (drawnShot.entry_kind !== "shot" && drawnShot.entry_kind !== "shot_setup")
  ) {
    return null
  }
  const draggedBlockText = formatDurationWithChange(
    durationMinutesOf(drawnShot),
    durationMinutesOf(drawnShot) - durationMinutesOf(savedShot),
  )
  if (drawnShot.entry_kind === "shot_setup") {
    return { draggedBlockText, setupEntryId: null, setupText: null }
  }

  const shotSetupId = drawnShot.shot_id === null ? null : (shotSetupIdByShotId.get(drawnShot.shot_id) ?? null)
  const isOfShotSetup = (entry: TimelineEntry) =>
    entry.entry_kind === "shot_setup" && entry.timeline_status === "accepted" && entry.shot_setup_id === shotSetupId
  const drawnSetupBlock = shotSetupId === null ? undefined : drawnEntries.find(isOfShotSetup)
  const savedSetupBlock = shotSetupId === null ? undefined : savedEntries.find(isOfShotSetup)
  if (shotSetupId === null || drawnSetupBlock === undefined || savedSetupBlock === undefined) {
    return { draggedBlockText, setupEntryId: null, setupText: null }
  }
  const setupName = setupNameById.get(shotSetupId) ?? "Setup"
  const setupTotalText = formatDurationWithChange(
    durationMinutesOf(drawnSetupBlock),
    durationMinutesOf(drawnSetupBlock) - durationMinutesOf(savedSetupBlock),
  )
  return {
    draggedBlockText,
    setupEntryId: drawnSetupBlock.timeline_entry_id,
    setupText: `${setupName} · ${setupTotalText}`,
  }
}
