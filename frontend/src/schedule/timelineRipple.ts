import type { TimelineEntry, TimelineTimeChange } from "../api/timelineTypes.ts"
import { MINUTES_IN_SCHEDULE } from "./scheduleMinutes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"

// The ripple rule of the Shoot Day schedule. When the person moves or resizes a
// block, the blocks after it in the same row may need to shift by the same
// amount so the gaps between them stay the same. This file decides which blocks
// would shift and whether the shift is safe. It never sends anything: the screen
// shows the result, asks the person when the plan's "Ripple shots" setting is
// off, and then sends one batch of time changes.
//
// The rule, in one place so the screen, the preview, and the tests agree:
// - The ripple amount is the change in the edited block's END time. Moving a
//   block 20 minutes later shifts the later blocks 20 minutes later. Stretching
//   its end by 15 minutes shifts them 15 minutes later. Dragging only its start
//   edge leaves the end where it was, so nothing ripples.
// - Only blocks in the edited block's row ripple. A row is a location of the
//   shot list (`scheduleRows.ts`), and the shots of one location follow each
//   other, while the shots of another location are a different sequence that a
//   move here must not push around. A block never changes row in an edit, so the
//   row is the same before and after.
// - Only shot and setup blocks ripple. They are the "shots" of the schedule.
// - Anchors never move silently: an activity (arrive, travel, break, ...) and
//   any locked block are anchors. A block that would be pushed into an anchor, or
//   off the ends of the schedule, makes the ripple blocked, and the person must
//   resolve it.

// The block as the person wants it to end up.
export type EditedBlock = {
  timelineEntryId: string
  startMinute: number
  endMinute: number
}

export type TimelineChangePlan = {
  // The edited block's own change, ready to send.
  editedChange: TimelineTimeChange
  // The later blocks that would shift, with their new times, in schedule order.
  // Empty when the edit does not move the block's end, or has no later shot in
  // the row.
  laterShotChanges: TimelineTimeChange[]
  // One sentence for each reason the ripple cannot be applied as it is. When
  // this is not empty, the later blocks must stay where they are.
  blockedReasons: string[]
  // How far the later blocks would shift, in minutes. Negative means earlier.
  rippleMinutes: number
}

function isShotLikeBlock(entry: TimelineEntry): boolean {
  return entry.entry_kind === "shot" || entry.entry_kind === "shot_setup"
}

// A block a ripple may not move: an activity, or a block the person locked.
function isAnchorBlock(entry: TimelineEntry): boolean {
  return !isShotLikeBlock(entry) || entry.is_locked
}

function blocksShareTime(firstStart: number, firstEnd: number, secondStart: number, secondEnd: number): boolean {
  return firstStart < secondEnd && secondStart < firstEnd
}

// Decides what a move or a resize does to the later blocks of its row.
//
// `entries` are the blocks on the schedule now (removed blocks are ignored).
// `editedBlock` is where the person wants the edited block to be.
// `nameOfEntry` words a block in a blocked reason, such as "Skyline" or "Travel".
// `rowKeyOfEntry` says which row each block is in.
export function planTimelineChange({
  entries,
  editedBlock,
  nameOfEntry,
  rowKeyOfEntry,
}: {
  entries: TimelineEntry[]
  editedBlock: EditedBlock
  nameOfEntry: (entry: TimelineEntry) => string
  rowKeyOfEntry: RowKeyOfEntry
}): TimelineChangePlan {
  const editedChange: TimelineTimeChange = {
    timeline_entry_id: editedBlock.timelineEntryId,
    start_minute_of_shoot_day: editedBlock.startMinute,
    end_minute_of_shoot_day: editedBlock.endMinute,
  }
  const storedEntry = entries.find((entry) => entry.timeline_entry_id === editedBlock.timelineEntryId)
  const noRipple: TimelineChangePlan = { editedChange, laterShotChanges: [], blockedReasons: [], rippleMinutes: 0 }
  if (storedEntry === undefined) {
    return noRipple
  }
  const rippleMinutes = editedBlock.endMinute - storedEntry.end_minute_of_shoot_day
  if (rippleMinutes === 0) {
    return noRipple
  }

  const rowKeyOfEditedBlock = rowKeyOfEntry(storedEntry)
  const otherBlocksInRow = entries.filter(
    (entry) =>
      rowKeyOfEntry(entry) === rowKeyOfEditedBlock &&
      entry.timeline_status !== "removed" &&
      entry.timeline_entry_id !== storedEntry.timeline_entry_id,
  )
  const laterBlocks = otherBlocksInRow
    .filter((entry) => entry.start_minute_of_shoot_day >= storedEntry.end_minute_of_shoot_day)
    .sort((first, second) => first.start_minute_of_shoot_day - second.start_minute_of_shoot_day)
  const blocksThatShift = laterBlocks.filter((entry) => isShotLikeBlock(entry) && !isAnchorBlock(entry))
  if (blocksThatShift.length === 0) {
    return { ...noRipple, rippleMinutes }
  }

  const anchorBlocks = otherBlocksInRow.filter(isAnchorBlock)
  const blockedReasons: string[] = []
  const laterShotChanges: TimelineTimeChange[] = []
  for (const shiftedEntry of blocksThatShift) {
    const newStart = shiftedEntry.start_minute_of_shoot_day + rippleMinutes
    const newEnd = shiftedEntry.end_minute_of_shoot_day + rippleMinutes
    laterShotChanges.push({
      timeline_entry_id: shiftedEntry.timeline_entry_id,
      start_minute_of_shoot_day: newStart,
      end_minute_of_shoot_day: newEnd,
    })
    if (newStart < 0 || newEnd > MINUTES_IN_SCHEDULE) {
      blockedReasons.push(
        `${nameOfEntry(shiftedEntry)} would move past the end of the schedule.`,
      )
      continue
    }
    for (const anchorBlock of anchorBlocks) {
      const anchorIsAfterShiftedBlock =
        anchorBlock.start_minute_of_shoot_day >= shiftedEntry.end_minute_of_shoot_day
      const anchorIsBeforeShiftedBlock =
        anchorBlock.end_minute_of_shoot_day <= shiftedEntry.start_minute_of_shoot_day
      const anchorWasClearOfBlockBeforeShift = anchorIsAfterShiftedBlock || anchorIsBeforeShiftedBlock
      const nowRunsIntoAnchor = blocksShareTime(
        newStart,
        newEnd,
        anchorBlock.start_minute_of_shoot_day,
        anchorBlock.end_minute_of_shoot_day,
      )
      // A block that already shared time with the anchor before the shift is an
      // existing overlap, which the conflict list reports. Only a collision the
      // shift itself causes blocks the ripple.
      if (anchorWasClearOfBlockBeforeShift && nowRunsIntoAnchor) {
        const anchorKind = anchorBlock.is_locked ? "locked block" : "fixed activity"
        blockedReasons.push(
          `${nameOfEntry(shiftedEntry)} would run into the ${anchorKind} ${nameOfEntry(anchorBlock)}.`,
        )
      }
    }
  }
  return { editedChange, laterShotChanges, blockedReasons, rippleMinutes }
}

// The entries as they would look after a batch of time changes. The screen shows
// this at once, before the server answers, and the preview of a ripple is drawn
// from it.
export function applyTimeChanges(entries: TimelineEntry[], timeChanges: TimelineTimeChange[]): TimelineEntry[] {
  const changeByEntryId = new Map(timeChanges.map((change) => [change.timeline_entry_id, change]))
  return entries.map((entry) => {
    const change = changeByEntryId.get(entry.timeline_entry_id)
    if (change === undefined) {
      return entry
    }
    return {
      ...entry,
      start_minute_of_shoot_day: change.start_minute_of_shoot_day,
      end_minute_of_shoot_day: change.end_minute_of_shoot_day,
    }
  })
}

// The batch that puts every block of `timeChanges` back where it is in
// `entries`. Undo sends it, so one press restores the edit and its ripple together.
export function buildUndoChanges(entries: TimelineEntry[], timeChanges: TimelineTimeChange[]): TimelineTimeChange[] {
  const entryById = new Map(entries.map((entry) => [entry.timeline_entry_id, entry]))
  const undoChanges: TimelineTimeChange[] = []
  for (const change of timeChanges) {
    const storedEntry = entryById.get(change.timeline_entry_id)
    if (storedEntry !== undefined) {
      undoChanges.push({
        timeline_entry_id: storedEntry.timeline_entry_id,
        start_minute_of_shoot_day: storedEntry.start_minute_of_shoot_day,
        end_minute_of_shoot_day: storedEntry.end_minute_of_shoot_day,
      })
    }
  }
  return undoChanges
}
