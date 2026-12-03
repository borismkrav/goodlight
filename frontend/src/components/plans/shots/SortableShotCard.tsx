import { useSortable } from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import type { PlanGear } from "../../../api/planGearTypes.ts"
import type { Shot } from "../../../api/shotTypes.ts"
import type { ShotScheduleSummary } from "../../../schedule/shotScheduleSummary.ts"
import { ShotCard, type ShotCardActions } from "./ShotCard.tsx"
import { DragHandle } from "../../DragHandle.tsx"
import { shotDragId } from "../../../shots/shotDragIds.ts"

type SortableShotCardProps = {
  shot: Shot
  shotNumber: number | null
  plannedKitItems: PlanGear[]
  isExpanded: boolean
  actions: ShotCardActions
  scheduleSummary: ShotScheduleSummary
  dayTabHref: (timelineEntryId: string) => string
}

// A shot card that can be dragged to another place in its setup or into another
// setup. The grid sees this wrapper as the card, so the card keeps its column
// width. While it is being dragged the card stays in the grid, faded, and shows
// where the shot will land, and the picked-up copy follows the pointer.
export function SortableShotCard({
  shot,
  shotNumber,
  plannedKitItems,
  isExpanded,
  actions,
  scheduleSummary,
  dayTabHref,
}: SortableShotCardProps) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id: shotDragId(shot.shot_id),
  })
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Translate.toString(transform), transition }}
      className={isDragging ? "opacity-40" : ""}
    >
      <ShotCard
        shot={shot}
        shotNumber={shotNumber}
        plannedKitItems={plannedKitItems}
        isExpanded={isExpanded}
        actions={actions}
        scheduleSummary={scheduleSummary}
        dayTabHref={dayTabHref}
        dragHandle={
          <DragHandle
            ariaLabel={`Move ${shot.title}`}
            setActivatorNodeRef={setActivatorNodeRef}
            attributes={attributes}
            listeners={listeners}
          />
        }
      />
    </div>
  )
}
