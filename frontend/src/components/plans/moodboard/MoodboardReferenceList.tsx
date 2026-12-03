import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import type { ReferenceSelection } from "../../../hooks/useReferenceSelection.ts"
import type { ReferenceDropIndicator } from "../../../hooks/useMoodboardDrag.ts"
import type { ContextMenuPosition } from "../../contextMenuPosition.ts"
import { DraggableReferenceTile } from "./DraggableReferenceTile.tsx"

type MoodboardReferenceListProps = {
  planReferences: PlanReference[]
  isDragEnabled: boolean
  // The pictures carried with the dragged one, which fade while it is held, and
  // where the dragged picture will land, so the row beside that place can draw a line.
  carriedReferenceIds: string[]
  dropIndicator: ReferenceDropIndicator | null
  selection: ReferenceSelection
  onOpenDetails: (planReferenceId: string) => void
  // Opens the picture's right-click menu at the pointer.
  onOpenMenu: (planReferenceId: string, position: ContextMenuPosition) => void
}

// The pictures of one folder as a single column of rows, in the order of the
// folder. It takes the same props as `MoodboardMasonry`, so a folder section
// swaps one for the other when the person changes the view, and dragging,
// selecting and opening work the same in both.
export function MoodboardReferenceList({
  planReferences,
  isDragEnabled,
  carriedReferenceIds,
  dropIndicator,
  selection,
  onOpenDetails,
  onOpenMenu,
}: MoodboardReferenceListProps) {
  return (
    <div className="flex flex-col gap-3">
      {planReferences.map((planReference) => (
        <DraggableReferenceTile
          key={planReference.plan_reference_id}
          view="list"
          planReference={planReference}
          isDragEnabled={isDragEnabled}
          dropSide={planReference.plan_reference_id === dropIndicator?.planReferenceId ? dropIndicator.side : null}
          isSelecting={selection.isSelecting}
          isSelected={selection.selectedReferenceIds.includes(planReference.plan_reference_id)}
          isCarriedWithSelection={carriedReferenceIds.includes(planReference.plan_reference_id)}
          onOpenDetails={onOpenDetails}
          onOpenMenu={onOpenMenu}
          onToggleSelected={selection.toggleReference}
        />
      ))}
    </div>
  )
}
