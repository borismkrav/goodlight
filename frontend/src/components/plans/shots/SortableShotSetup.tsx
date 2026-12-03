import { useSortable } from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import type { ReactNode } from "react"
import { DragHandle } from "../../DragHandle.tsx"
import { setupDragId } from "../../../shots/shotDragIds.ts"

type SortableShotSetupProps = {
  shotSetupId: string
  setupLetter: string
  // Draws the setup's heading and shots. It receives the grip that picks the
  // whole setup up, so the heading decides where the grip goes.
  children: (dragHandle: ReactNode) => ReactNode
}

// One setup, heading and shots together, that can be dragged above or below the
// other setups. Its shots go along with it, and the letters of the setups
// change as soon as it is dropped, because a letter is the setup's place in the
// list and is not stored.
export function SortableShotSetup({ shotSetupId, setupLetter, children }: SortableShotSetupProps) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id: setupDragId(shotSetupId),
  })
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Translate.toString(transform), transition }}
      className={`flex flex-col gap-3 ${isDragging ? "opacity-40" : ""}`}
    >
      {children(
        <DragHandle
          ariaLabel={`Move setup ${setupLetter}`}
          setActivatorNodeRef={setActivatorNodeRef}
          attributes={attributes}
          listeners={listeners}
        />,
      )}
    </div>
  )
}
