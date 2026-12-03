import { useSortable } from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import type { CSSProperties, ReactNode, Ref } from "react"
import { DragHandle } from "../../DragHandle.tsx"

// What the chart needs from the sortable row to draw it: where to attach the
// row's outer element, the style that moves it, and the grip that picks it up.
export type SortableLocationRowParts = {
  rowRef: Ref<HTMLDivElement>
  rowStyle: CSSProperties
  isDragging: boolean
  dragHandle: ReactNode
}

type SortableLocationRowProps = {
  shotLocationId: string
  // The name used to label the grip for a screen reader, such as "Rooftop".
  locationName: string
  // Draws the chart row. It receives the pieces above, so the chart decides
  // where the grip goes inside the row.
  children: (parts: SortableLocationRowParts) => ReactNode
}

// One location row of the Shoot Day chart that can be dragged above or below
// the other location rows. The drag moves the whole row, name cell and time
// area together, so the blocks of the location travel with its name. The
// row's place is the location's `sequence` on the shot list, so the new order
// is also the order on the Shots tab.
export function SortableLocationRow({ shotLocationId, locationName, children }: SortableLocationRowProps) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id: shotLocationId,
  })
  return children({
    rowRef: setNodeRef,
    rowStyle: { transform: CSS.Translate.toString(transform), transition },
    isDragging,
    dragHandle: (
      <DragHandle
        ariaLabel={`Move location ${locationName}`}
        setActivatorNodeRef={setActivatorNodeRef}
        attributes={attributes}
        listeners={listeners}
      />
    ),
  })
}
