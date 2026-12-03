import { useDroppable } from "@dnd-kit/core"
import { rectSortingStrategy, SortableContext } from "@dnd-kit/sortable"
import type { ReactNode } from "react"
import { groupDragId, shotDragId } from "../../../shots/shotDragIds.ts"

// The cards of one group are stacked, one shot per row at every page width. A
// card is a single compact row (grip, small picture, two or three lines of
// text), so a shot list reads top to bottom like a checklist. A form that opens
// in place of a card takes the row of that card. `gap-3` is the 12px step of the
// spacing scale.
export const SHOT_GRID_CLASS_NAME = "flex flex-col gap-3"

type ShotGroupAreaProps = {
  // The setup these shots belong to, or null for the shots that are in no setup.
  shotSetupId: string | null
  // The ids of the shots that can be dragged here, in order. A shot whose card is
  // open as an edit form is left out, because a form cannot be dragged.
  shotIds: string[]
  // How many cards and forms the group shows. It is not the same as `shotIds`
  // while a form is open in a group that holds only that shot.
  shownCardCount: number
  // True while a shot is being dragged, so the area shows that it can take it.
  isShotBeingDragged: boolean
  // What an empty group says. An empty group is still a place to drop a shot.
  emptyMessage: string
  children: ReactNode
}

// The stack of shot cards of one group, and the place a dragged shot can be
// dropped on. It is a drop target even when it holds no cards, which is how a
// shot is dragged into a setup that has none yet, or out of every setup.
export function ShotGroupArea({
  shotSetupId,
  shotIds,
  shownCardCount,
  isShotBeingDragged,
  emptyMessage,
  children,
}: ShotGroupAreaProps) {
  const { setNodeRef, isOver } = useDroppable({ id: groupDragId(shotSetupId) })
  const highlightClassName =
    isShotBeingDragged && isOver ? "bg-primary-container/5 ring-1 ring-primary-container/25" : ""
  return (
    <SortableContext items={shotIds.map(shotDragId)} strategy={rectSortingStrategy}>
      <div
        ref={setNodeRef}
        className={`rounded-shape-md transition-colors duration-short ease-standard ${highlightClassName}`}
      >
        {shownCardCount === 0 ? (
          <p className="flex min-h-20 items-center justify-center px-4 text-center text-body-md text-outline">
            {emptyMessage}
          </p>
        ) : (
          <div className={SHOT_GRID_CLASS_NAME}>{children}</div>
        )}
      </div>
    </SortableContext>
  )
}
