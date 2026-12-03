import { referenceIdsMovedWith, type BoardGroup } from "../../../moodboard/moodboardBoard.ts"
import type { MoodboardDragItem } from "../../../moodboard/moodboardDragIds.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

type MoodboardDragOverlayContentProps = {
  activeDragItem: MoodboardDragItem | null
  boardGroups: BoardGroup[]
  // The pictures selected in select mode. Dragging one of them carries all of them.
  selectedReferenceIds: string[]
}

// What follows the pointer while something is dragged on the Moodboard tab.
// A picture is drawn as its own picture at a fixed width, at its own shape, so
// the person sees what they hold; when a whole selection is carried, a badge on
// the picture says how many pictures move with it. A folder is drawn as a small
// label with its name and not as its whole section, which can be taller than
// the screen. The original stays in the board, faded, and this copy is drawn by
// the `DragOverlay`, which is why it is not the tile itself.
export function MoodboardDragOverlayContent({
  activeDragItem,
  boardGroups,
  selectedReferenceIds,
}: MoodboardDragOverlayContentProps) {
  if (activeDragItem === null) {
    return null
  }
  if (activeDragItem.kind === "reference") {
    const allReferences = boardGroups.flatMap((group) => group.references)
    const draggedReference = allReferences.find(
      (reference) => reference.plan_reference_id === activeDragItem.planReferenceId,
    )
    if (draggedReference === undefined) {
      return null
    }
    const carriedReferenceCount = referenceIdsMovedWith(activeDragItem.planReferenceId, selectedReferenceIds).length
    return (
      <div className="relative w-48">
        <img
          alt=""
          src={draggedReference.image_url}
          style={{ aspectRatio: `${draggedReference.image_width_px} / ${draggedReference.image_height_px}` }}
          className="w-full cursor-grabbing rounded-shape-md object-cover shadow-overlay"
        />
        {carriedReferenceCount > 1 ? (
          <span className="absolute -top-2 -right-2 flex size-control-sm items-center justify-center rounded-full bg-primary-container text-label-lg font-semibold text-on-primary-container shadow-floating">
            {carriedReferenceCount}
          </span>
        ) : null}
      </div>
    )
  }
  const draggedGroup = boardGroups.find(
    (group) => group.folder?.plan_reference_folder_id === activeDragItem.planReferenceFolderId,
  )
  if (draggedGroup === undefined || draggedGroup.folder === null) {
    return null
  }
  return (
    <div className="flex max-w-64 cursor-grabbing items-center gap-2 rounded-shape-md border border-surface-container-high bg-surface-container px-4 py-3 shadow-overlay">
      <MaterialIcon size="md" name="folder" className="shrink-0 text-primary" />
      <TruncatedText as="span" text={draggedGroup.folder.folder_name} className="text-title-md font-semibold text-on-surface" />
    </div>
  )
}
