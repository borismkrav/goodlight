import type { TimelineEntry, TimelineTimeChange } from "../api/timelineTypes.ts"
import type { DragEdge } from "../hooks/useScheduleDrag.ts"
import { SHORTEST_SHOT_BLOCK_MINUTES } from "./scheduleMinutes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"
import type { EditedBlock } from "./timelineRipple.ts"

// The linked resize of the Shoot Day schedule. While the person drags the edge
// of a shot block with Command held, the shot block that shares that border moves
// the border with it. Dragging the end edge of the left shot to the right makes
// the shot on its right start later, so it gets shorter by the same amount;
// dragging it to the left makes that shot start earlier, so it gets longer. The
// start edge works the same way with the shot on the left, whose end follows.
//
// Only the two blocks at the border change. This is not the ripple of
// `timelineRipple.ts`, which moves every later shot of the row and keeps their
// lengths: here the lengths of the two shots trade minutes, and every block
// farther away stays where it is.
//
// The shots must touch: the neighbor's near edge is at the same minute as the
// dragged edge when the drag starts. With a gap between them there is no shared
// border to move, so the drag is an ordinary resize. A locked neighbor is never
// changed by a drag, so it makes the drag an ordinary resize too. The border
// also stops moving once the neighbor is down to the shortest a shot can be.

export type LinkedResizePlan = {
  // The dragged shot's own change, with the edge stopped where the neighbor ran
  // out of room.
  editedChange: TimelineTimeChange
  // The neighbor's change: its near edge sits at the dragged shot's new edge.
  neighborChange: TimelineTimeChange
}

function isActiveShotBlock(entry: TimelineEntry): boolean {
  return entry.entry_kind === "shot" && entry.timeline_status !== "removed"
}

// The shot block on the far side of the dragged edge that touches it, or
// undefined when there is none or the person locked it. Two shots that touch in
// time but belong to different locations do not share a border: the crew moves
// between them, so only a shot in the same row counts as the neighbor.
function findTouchingNeighbor({
  entries,
  draggedEntry,
  linkedEdge,
  rowKeyOfEntry,
}: {
  entries: TimelineEntry[]
  draggedEntry: TimelineEntry
  linkedEdge: DragEdge
  rowKeyOfEntry: RowKeyOfEntry
}): TimelineEntry | undefined {
  const rowKeyOfDraggedEntry = rowKeyOfEntry(draggedEntry)
  return entries.find((candidate) => {
    if (
      candidate.timeline_entry_id === draggedEntry.timeline_entry_id ||
      !isActiveShotBlock(candidate) ||
      candidate.is_locked ||
      rowKeyOfEntry(candidate) !== rowKeyOfDraggedEntry
    ) {
      return false
    }
    return linkedEdge === "end"
      ? candidate.start_minute_of_shoot_day === draggedEntry.end_minute_of_shoot_day
      : candidate.end_minute_of_shoot_day === draggedEntry.start_minute_of_shoot_day
  })
}

// Works out the two changes of a linked resize, or returns null when the drag
// has to be an ordinary resize (the block is not a shot, or it has no unlocked
// shot touching `linkedEdge` in its row).
//
// `entries` are the blocks as stored now. `editedBlock` is where the person
// dragged the shot's edge to. `linkedEdge` is the edge being dragged.
// `rowKeyOfEntry` says which row each block is in.
export function planLinkedResize({
  entries,
  editedBlock,
  linkedEdge,
  rowKeyOfEntry,
}: {
  entries: TimelineEntry[]
  editedBlock: EditedBlock
  linkedEdge: DragEdge
  rowKeyOfEntry: RowKeyOfEntry
}): LinkedResizePlan | null {
  const storedEntry = entries.find((entry) => entry.timeline_entry_id === editedBlock.timelineEntryId)
  if (storedEntry === undefined || !isActiveShotBlock(storedEntry)) {
    return null
  }
  const neighborEntry = findTouchingNeighbor({ entries, draggedEntry: storedEntry, linkedEdge, rowKeyOfEntry })
  if (neighborEntry === undefined) {
    return null
  }

  // Positive `movedByMinutes` moves the shared border later in the day. The
  // neighbor shrinks when the border moves into it, which is later for the end
  // edge and earlier for the start edge.
  const storedBorderMinute =
    linkedEdge === "end" ? storedEntry.end_minute_of_shoot_day : storedEntry.start_minute_of_shoot_day
  const draggedBorderMinute = linkedEdge === "end" ? editedBlock.endMinute : editedBlock.startMinute
  const movedByMinutes = draggedBorderMinute - storedBorderMinute
  const neighborDurationMinutes = neighborEntry.end_minute_of_shoot_day - neighborEntry.start_minute_of_shoot_day
  const mostTheNeighborCanShrinkMinutes = neighborDurationMinutes - SHORTEST_SHOT_BLOCK_MINUTES
  const neighborShrinksByMinutes = linkedEdge === "end" ? movedByMinutes : -movedByMinutes
  const allowedShrinkMinutes = Math.min(neighborShrinksByMinutes, mostTheNeighborCanShrinkMinutes)
  const allowedMovedByMinutes = linkedEdge === "end" ? allowedShrinkMinutes : -allowedShrinkMinutes

  if (linkedEdge === "end") {
    return {
      editedChange: {
        timeline_entry_id: storedEntry.timeline_entry_id,
        start_minute_of_shoot_day: storedEntry.start_minute_of_shoot_day,
        end_minute_of_shoot_day: storedEntry.end_minute_of_shoot_day + allowedMovedByMinutes,
      },
      neighborChange: {
        timeline_entry_id: neighborEntry.timeline_entry_id,
        start_minute_of_shoot_day: neighborEntry.start_minute_of_shoot_day + allowedMovedByMinutes,
        end_minute_of_shoot_day: neighborEntry.end_minute_of_shoot_day,
      },
    }
  }
  return {
    editedChange: {
      timeline_entry_id: storedEntry.timeline_entry_id,
      start_minute_of_shoot_day: storedEntry.start_minute_of_shoot_day + allowedMovedByMinutes,
      end_minute_of_shoot_day: storedEntry.end_minute_of_shoot_day,
    },
    neighborChange: {
      timeline_entry_id: neighborEntry.timeline_entry_id,
      start_minute_of_shoot_day: neighborEntry.start_minute_of_shoot_day,
      end_minute_of_shoot_day: neighborEntry.end_minute_of_shoot_day + allowedMovedByMinutes,
    },
  }
}
