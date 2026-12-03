import { useState } from "react"
import type { TimelineEntry, TimelineTimeChange } from "../api/timelineTypes.ts"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"
import { planLinkedResize } from "../schedule/linkedResize.ts"
import type { RowKeyOfEntry } from "../schedule/scheduleRows.ts"
import { completeSetupChanges, limitSetupResizeToShots } from "../schedule/setupBlockFit.ts"
import {
  buildUndoChanges,
  planTimelineChange,
  type EditedBlock,
  type TimelineChangePlan,
} from "../schedule/timelineRipple.ts"
import type { DragEdge } from "./useScheduleDrag.ts"

// What happens after the person moves or resizes a block on the Shoot Day chart.
// `planTimelineChange` works out which later shots would shift. This hook then
// follows the plan's "Ripple shots" setting:
//
// 1. Nothing would shift (no later shot in the row, or the edit does not move
//    the block's end): the edit is saved at once, with no question.
// 2. The ripple is blocked (a locked block, an activity, or the end of the
//    schedule is in the way): the person is told why, and may keep the later
//    blocks where they are or cancel.
// 3. Ripple shots is on: the edit and the shift are saved together, at once.
// 4. Ripple shots is off: the person is asked "Shift later shots?" and nothing
//    is saved until they answer.
//
// A resize with Command held (`requestLinkedResize`) skips these questions: the
// shot that touches the dragged edge trades minutes with the dragged shot, so no
// later block moves and there is no ripple to ask about.
//
// A setup block dragged shorter than its shots allow is stopped first
// (`limitSetupResizeToShots`), so the ripple follows the length it really gets.
//
// Before anything is saved, the batch is completed with `completeSetupChanges`: a
// setup that moves takes its shots along, a setup that is resized shares the
// change equally over its shots, and a setup grows or shrinks to the shots it
// holds. Every saved change shows a notice with Undo. One batch holds the edit,
// its ripple, and the setup changes, so Undo puts all of them back together.

export type RippleDecision = "shift_later_shots" | "keep_their_times" | "cancel"

// A question waiting for the person's answer.
export type PendingRippleDecision = {
  changePlan: TimelineChangePlan
  // The name of the block the person edited, such as "Skyline".
  editedBlockName: string
  // The names of the blocks that would shift, in schedule order.
  laterBlockNames: string[]
}

type TimelineChangeOptions = {
  entries: TimelineEntry[]
  // The plan's saved "Ripple shots" setting.
  rippleShots: boolean
  // Saves a batch of time changes. Resolves to whether it was saved.
  moveEntries: (timeChanges: TimelineTimeChange[]) => Promise<boolean>
  // Words a block the way the chart does, such as a shot's title.
  nameOfEntry: (entry: TimelineEntry) => string
  // Which setup each shot belongs to, so a setup block and its shots move together.
  shotSetupIdByShotId: ReadonlyMap<string, string | null>
  // Which chart row (location) each block is in. A ripple only shifts the later
  // shots of the edited block's own row.
  rowKeyOfEntry: RowKeyOfEntry
}

function pluralLaterShots(count: number): string {
  return count === 1 ? "1 later shot" : `${count} later shots`
}

export function useTimelineChange({
  entries,
  rippleShots,
  moveEntries,
  nameOfEntry,
  shotSetupIdByShotId,
  rowKeyOfEntry,
}: TimelineChangeOptions) {
  const showSnackbar = useShowSnackbar()
  const [pendingDecision, setPendingDecision] = useState<PendingRippleDecision | null>(null)

  async function saveChanges(timeChanges: TimelineTimeChange[], noticeMessage: string) {
    const completedChanges = completeSetupChanges(entries, timeChanges, shotSetupIdByShotId)
    const undoChanges = buildUndoChanges(entries, completedChanges)
    const wasSaved = await moveEntries(completedChanges)
    if (wasSaved) {
      showSnackbar({
        tone: "success",
        message: noticeMessage,
        action: { label: "Undo", onClick: () => void moveEntries(undoChanges) },
      })
    }
  }

  function describeEdit(editedBlock: EditedBlock, storedEntry: TimelineEntry | undefined): string {
    if (storedEntry === undefined) {
      return "Updated"
    }
    const storedDuration = storedEntry.end_minute_of_shoot_day - storedEntry.start_minute_of_shoot_day
    const editedDuration = editedBlock.endMinute - editedBlock.startMinute
    return storedDuration === editedDuration ? "Moved" : "Resized"
  }

  // Applies the edit the person made, following the ripple rules above.
  function requestBlockChange(requestedBlock: EditedBlock) {
    const editedBlock = limitSetupResizeToShots(entries, requestedBlock, shotSetupIdByShotId)
    const storedEntry = entries.find((entry) => entry.timeline_entry_id === editedBlock.timelineEntryId)
    const changePlan = planTimelineChange({ entries, editedBlock, nameOfEntry, rowKeyOfEntry })
    const editedBlockName = storedEntry === undefined ? "the block" : nameOfEntry(storedEntry)
    const editVerb = describeEdit(editedBlock, storedEntry)
    const hasLaterShotsToShift = changePlan.laterShotChanges.length > 0
    if (!hasLaterShotsToShift) {
      void saveChanges([changePlan.editedChange], `${editVerb} ${editedBlockName}.`)
      return
    }
    const laterBlockNames = changePlan.laterShotChanges.map((laterChange) => {
      const laterEntry = entries.find((entry) => entry.timeline_entry_id === laterChange.timeline_entry_id)
      return laterEntry === undefined ? "a block" : nameOfEntry(laterEntry)
    })
    const rippleIsBlocked = changePlan.blockedReasons.length > 0
    if (!rippleIsBlocked && rippleShots) {
      void saveChanges(
        [changePlan.editedChange, ...changePlan.laterShotChanges],
        `${editVerb} ${editedBlockName} and shifted ${pluralLaterShots(laterBlockNames.length)}.`,
      )
      return
    }
    setPendingDecision({ changePlan, editedBlockName, laterBlockNames })
  }

  // Applies a resize made with Command held: the dragged shot's edge and the edge
  // of the shot touching it move together (see `planLinkedResize`), and nothing
  // else changes. When no shot touches that edge it is an ordinary resize.
  function requestLinkedResize(editedBlock: EditedBlock, linkedEdge: DragEdge) {
    const linkedPlan = planLinkedResize({ entries, editedBlock, linkedEdge, rowKeyOfEntry })
    if (linkedPlan === null) {
      requestBlockChange(editedBlock)
      return
    }
    const nameOfEntryById = (timelineEntryId: string) => {
      const entry = entries.find((candidate) => candidate.timeline_entry_id === timelineEntryId)
      return entry === undefined ? "a block" : nameOfEntry(entry)
    }
    const editedBlockName = nameOfEntryById(linkedPlan.editedChange.timeline_entry_id)
    const neighborName = nameOfEntryById(linkedPlan.neighborChange.timeline_entry_id)
    void saveChanges(
      [linkedPlan.editedChange, linkedPlan.neighborChange],
      `Resized ${editedBlockName} and ${neighborName}.`,
    )
  }

  // Answers the question the dialog asked.
  function answerPendingDecision(decision: RippleDecision) {
    if (pendingDecision === null) {
      return
    }
    const { changePlan, editedBlockName, laterBlockNames } = pendingDecision
    setPendingDecision(null)
    if (decision === "cancel") {
      return
    }
    if (decision === "keep_their_times") {
      void saveChanges([changePlan.editedChange], `Moved ${editedBlockName}. Later shots kept their times.`)
      return
    }
    void saveChanges(
      [changePlan.editedChange, ...changePlan.laterShotChanges],
      `Moved ${editedBlockName} and shifted ${pluralLaterShots(laterBlockNames.length)}.`,
    )
  }

  return { requestBlockChange, requestLinkedResize, pendingDecision, answerPendingDecision }
}
