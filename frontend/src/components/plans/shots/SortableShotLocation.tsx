import { useSortable } from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import type { ReactNode } from "react"
import { DragHandle } from "../../DragHandle.tsx"
import { locationDragId } from "../../../shots/shotDragIds.ts"

type SortableShotLocationProps = {
  shotLocationId: string
  // The name used to label the grip for a screen reader, such as "Rooftop".
  locationName: string
  // Draws the location's heading and setups. It receives the grip that picks the
  // whole location up, so the heading decides where the grip goes.
  children: (dragHandle: ReactNode) => ReactNode
}

// One location, heading and setups together, that can be dragged above or below
// the other locations. Its setups and their shots go along with it, and the
// numbers of the locations ("Location 01") change as soon as it is dropped,
// because a number is the location's place in the list and is not stored. The
// whole location is also what a dragged setup is dropped on to move into it, so
// a location with no setup can still take one.
export function SortableShotLocation({ shotLocationId, locationName, children }: SortableShotLocationProps) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id: locationDragId(shotLocationId),
  })
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Translate.toString(transform), transition }}
      className={`flex flex-col gap-4 ${isDragging ? "opacity-40" : ""}`}
    >
      {children(
        <DragHandle
          ariaLabel={`Move location ${locationName}`}
          setActivatorNodeRef={setActivatorNodeRef}
          attributes={attributes}
          listeners={listeners}
        />,
      )}
    </div>
  )
}
