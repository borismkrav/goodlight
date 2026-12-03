import { useDraggable, useDroppable } from "@dnd-kit/core"
import type { PlanReference } from "../../../api/planReferenceTypes.ts"
import type { DropSide } from "../../../moodboard/moodboardBoard.ts"
import { referenceDragId } from "../../../moodboard/moodboardDragIds.ts"
import { contextMenuPositionAtPointer, type ContextMenuPosition } from "../../contextMenuPosition.ts"
import { DragHandle } from "../../DragHandle.tsx"
import type { MoodboardView } from "./MoodboardViewToggle.tsx"
import { ReferenceListRow } from "./ReferenceListRow.tsx"
import { ReferenceTile } from "./ReferenceTile.tsx"

type DraggableReferenceTileProps = {
  planReference: PlanReference
  // "cards" draws the picture at its own shape (`ReferenceTile`), "list" draws a
  // row with a thumbnail, the caption and the tags (`ReferenceListRow`).
  view: MoodboardView
  // False while a tag filter is applied: the board shows only some pictures, so
  // a drop could not say where among the hidden ones the picture belongs.
  isDragEnabled: boolean
  // The side of this tile on which the dragged picture will land, or null when
  // nothing is dropping here. A line is drawn in the gap on that side: beside the
  // tile in the cards view, above or below the row in the list view. "before"
  // is the left or top side, "after" the right or bottom side.
  dropSide: DropSide | null
  // True while select mode is on, and for a tile that is selected.
  isSelecting: boolean
  isSelected: boolean
  // True while this tile is being carried with a dragged selection, so every
  // selected tile fades and not only the one the pointer holds.
  isCarriedWithSelection: boolean
  onOpenDetails: (planReferenceId: string) => void
  // Opens the picture's right-click menu at the pointer.
  onOpenMenu: (planReferenceId: string, position: ContextMenuPosition) => void
  onToggleSelected: (planReferenceId: string) => void
}

// A picture that can be picked up by its grip and dropped on another
// picture, which takes that picture's place. It is a tile in the cards view and
// a row in the list view; the drag and drop works the same in both, so one
// component holds it. While a picture is carried over this one, a line in the gap
// beside it shows which side the picture will land on. The same element is also
// a drop target, which is why one node is given to both `useDraggable` and
// `useDroppable`. In the cards view the wrapper is given the picture's aspect
// ratio, so the masonry layout and the browser agree on the tile's height before
// the picture has loaded; a row has a height of its own. While the picture is
// carried it stays in the board, faded, and the carried copy is drawn by the
// `DragOverlay` in the tab.
//
// In select mode the whole tile is also a place to pick it up, so a picture is
// dragged by its image and not only by its grip. A press that does not move
// still reaches the tile's button and selects it, because a drag starts only
// after the pointer has moved a few pixels.
//
// A right-click on the tile or the row opens the picture's menu
// (`ReferenceContextMenu`) in place of the browser's own, in both views and in
// select mode too.
export function DraggableReferenceTile({
  planReference,
  view,
  isDragEnabled,
  dropSide,
  isSelecting,
  isSelected,
  isCarriedWithSelection,
  onOpenDetails,
  onOpenMenu,
  onToggleSelected,
}: DraggableReferenceTileProps) {
  const dragId = referenceDragId(planReference.plan_reference_id)
  const {
    attributes,
    listeners,
    setNodeRef: setDraggableNodeRef,
    setActivatorNodeRef,
    isDragging,
  } = useDraggable({ id: dragId, disabled: !isDragEnabled })
  const { setNodeRef: setDroppableNodeRef } = useDroppable({ id: dragId })

  function setNodeRef(element: HTMLElement | null) {
    setDraggableNodeRef(element)
    setDroppableNodeRef(element)
  }

  const isListView = view === "list"
  const stateClassName = isDragging || isCarriedWithSelection ? "opacity-40" : ""
  const captionWords = planReference.caption === "" ? "picture" : planReference.caption
  const wholeTileDragListeners = isSelecting && isDragEnabled ? listeners : undefined
  const wrapperStyle = isListView
    ? undefined
    : { aspectRatio: `${planReference.image_width_px} / ${planReference.image_height_px}` }
  const dropLineClassName = isListView
    ? `inset-x-0 h-1 ${dropSide === "before" ? "-top-2" : "-bottom-2"}`
    : `inset-y-0 w-1 ${dropSide === "before" ? "-left-2" : "-right-2"}`
  const dragHandle = isDragEnabled ? (
    <DragHandle
      ariaLabel={`Move ${captionWords}`}
      setActivatorNodeRef={setActivatorNodeRef}
      attributes={attributes}
      listeners={listeners}
    />
  ) : null

  return (
    <div
      ref={setNodeRef}
      style={wrapperStyle}
      className={`relative w-full rounded-shape-md ${stateClassName}`}
      {...wholeTileDragListeners}
      onContextMenu={(contextMenuEvent) =>
        onOpenMenu(planReference.plan_reference_id, contextMenuPositionAtPointer(contextMenuEvent))
      }
    >
      {dropSide === null ? null : (
        <span
          aria-hidden="true"
          className={`pointer-events-none absolute rounded-full bg-primary-container shadow-glow-sm layer-raised ${dropLineClassName}`}
        />
      )}
      {isListView ? (
        <ReferenceListRow
          planReference={planReference}
          onOpenDetails={onOpenDetails}
          isSelecting={isSelecting}
          isSelected={isSelected}
          onToggleSelected={onToggleSelected}
          dragHandle={dragHandle}
        />
      ) : (
        <ReferenceTile
          planReference={planReference}
          onOpenDetails={onOpenDetails}
          isSelecting={isSelecting}
          isSelected={isSelected}
          onToggleSelected={onToggleSelected}
          dragHandle={dragHandle}
        />
      )}
    </div>
  )
}
