import {
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type Announcements,
  type DragEndEvent,
  type Modifier,
} from "@dnd-kit/core"
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable"

// How far a pointer must move, in pixels, before a press on a grip becomes a
// drag. Without it, every click on the grip would start one.
const POINTER_DRAG_DISTANCE_PX = 6

// Keeps a dragged row in its column: the row follows the pointer up and down
// and never sideways, because a row only changes places with other rows.
const keepDragVertical: Modifier = ({ transform }) => ({ ...transform, x: 0 })

// Runs the drag of the location rows of the Shoot Day chart. `locationRows` are
// the rows that can be dragged, in the order the chart draws them. When a row is
// dropped on another row, `onLocationRowMoved` is told which location moved and
// the index it lands at (the index the other row had), and the chart does not
// reorder anything itself: the Shoot Day tab saves the new order, and the rows
// are drawn again from it.
export function useLocationRowDrag(
  locationRows: { rowKey: string; rowName: string }[],
  onLocationRowMoved: (shotLocationId: string, targetIndex: number) => void,
) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: POINTER_DRAG_DISTANCE_PX } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  )

  function finishDrag(dragEndEvent: DragEndEvent) {
    if (dragEndEvent.over === null || dragEndEvent.over.id === dragEndEvent.active.id) {
      return
    }
    const targetIndex = locationRows.findIndex((row) => row.rowKey === dragEndEvent.over?.id)
    if (targetIndex === -1) {
      return
    }
    onLocationRowMoved(String(dragEndEvent.active.id), targetIndex)
  }

  // What a screen reader says for a dragged row: the location's name, where the
  // library would otherwise read out the internal id.
  function describeRow(dragId: string | number): string {
    const row = locationRows.find((candidateRow) => candidateRow.rowKey === dragId)
    return row === undefined ? "location" : `location ${row.rowName}`
  }

  const announcements: Announcements = {
    onDragStart: ({ active }) => `Picked up ${describeRow(active.id)}.`,
    onDragOver: ({ active, over }) =>
      over === null ? undefined : `${describeRow(active.id)} is over ${describeRow(over.id)}.`,
    onDragEnd: ({ active, over }) =>
      over === null
        ? `${describeRow(active.id)} was dropped where it started.`
        : `${describeRow(active.id)} was dropped on ${describeRow(over.id)}.`,
    onDragCancel: ({ active }) => `Moving ${describeRow(active.id)} was cancelled.`,
  }

  return { sensors, announcements, modifiers: [keepDragVertical], finishDrag }
}
