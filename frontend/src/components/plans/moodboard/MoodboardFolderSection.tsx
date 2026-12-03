import { useDraggable, useDroppable } from "@dnd-kit/core"
import type { PlanReferenceFolder } from "../../../api/planReferenceTypes.ts"
import { folderIdOfGroup, referenceIdsMovedWith, type BoardGroup } from "../../../moodboard/moodboardBoard.ts"
import { folderDragId, type MoodboardDragItem } from "../../../moodboard/moodboardDragIds.ts"
import type { FolderDropIndicator, ReferenceDropIndicator } from "../../../hooks/useMoodboardDrag.ts"
import type { ReferenceSelection } from "../../../hooks/useReferenceSelection.ts"
import { dropZoneProps } from "../../../hooks/useFileDropTarget.ts"
import { Collapsible } from "../../Collapsible.tsx"
import type { ContextMenuPosition } from "../../contextMenuPosition.ts"
import { DragHandle } from "../../DragHandle.tsx"
import { MoodboardFolderHeader } from "./MoodboardFolderHeader.tsx"
import { MoodboardMasonry } from "./MoodboardMasonry.tsx"
import { MoodboardReferenceList } from "./MoodboardReferenceList.tsx"
import type { MoodboardView } from "./MoodboardViewToggle.tsx"

type MoodboardFolderSectionProps = {
  // The folder and its pictures. The pictures are the ones to draw, so a tag
  // filter has already removed the others.
  group: BoardGroup
  // The pictures the group holds, with or without the filter, for the count.
  pictureCount: number
  // False for the unsorted pictures while the board has no folders: then the
  // pictures are the whole board and need no heading.
  hasHeading: boolean
  // Whether the pictures are drawn as rows or as a masonry layout of cards.
  moodboardView: MoodboardView
  isCollapsed: boolean
  isFilterActive: boolean
  isDragEnabled: boolean
  // True while picture files from the computer are held over this folder.
  isFileDropTarget: boolean
  activeDragItem: MoodboardDragItem | null
  overItem: MoodboardDragItem | null
  dropIndicator: ReferenceDropIndicator | null
  folderDropIndicator: FolderDropIndicator | null
  selection: ReferenceSelection
  onToggleCollapsed: (planReferenceFolderId: string | null) => void
  onOpenDetails: (planReferenceId: string) => void
  onOpenReferenceMenu: (planReferenceId: string, position: ContextMenuPosition) => void
  onRenameFolder: (planReferenceFolderId: string, folderName: string) => Promise<string | null>
  onDeleteFolder: (folder: PlanReferenceFolder) => void
}

// One folder of the mood board with its pictures, as a list of rows or in a
// masonry layout of cards (`moodboardView`), or the pictures that are in no
// folder. The whole section is a drop target, so a picture dropped anywhere on
// a folder (its heading, its empty space, the gap between pictures) is filed at
// the end of that folder. A folder's section is also what is picked up when the
// folder is moved, by the grip in its heading.
// While a folder is carried over this one, a line above or below the section
// shows which side the folder will land on, and the section is not highlighted,
// because a folder is never dropped inside another folder. A folder's section is
// also a drop zone for picture files from the computer (`dropZoneProps`): files
// dropped on it are uploaded straight into that folder, and the section is
// highlighted while they are held over it.
//
// The pictures sit inside `Collapsible`, the same component every other
// collapsing section uses, so a folder opens and closes with the standard height
// and fade animation. The space between the heading and the pictures is padding
// inside the collapsing content, not a gap on the section, so it grows and
// shrinks with the content instead of appearing in one frame.
//
// The unsorted pictures have a section too, because dragging a picture out of a
// folder needs a place to drop it. While a picture is dragged, and the unsorted
// group has none, the section shows a dashed drop zone, so the way out of a
// folder is visible exactly when it is needed.
export function MoodboardFolderSection({
  group,
  pictureCount,
  hasHeading,
  moodboardView,
  isCollapsed,
  isFilterActive,
  isDragEnabled,
  isFileDropTarget,
  activeDragItem,
  overItem,
  dropIndicator,
  folderDropIndicator,
  selection,
  onToggleCollapsed,
  onOpenDetails,
  onOpenReferenceMenu,
  onRenameFolder,
  onDeleteFolder,
}: MoodboardFolderSectionProps) {
  const folderId = folderIdOfGroup(group)
  const dragId = folderDragId(folderId)
  const {
    attributes,
    listeners,
    setNodeRef: setDraggableNodeRef,
    setActivatorNodeRef,
    isDragging,
  } = useDraggable({ id: dragId, disabled: !isDragEnabled || group.folder === null })
  const { setNodeRef: setDroppableNodeRef } = useDroppable({ id: dragId })

  function setNodeRef(element: HTMLElement | null) {
    setDraggableNodeRef(element)
    setDroppableNodeRef(element)
  }

  const isReferenceBeingDragged = activeDragItem?.kind === "reference"
  // Only a picture can be dropped into a folder, so only a picture highlights
  // the folder under it. A dragged folder gets a line beside this section instead.
  const isDropTarget =
    isReferenceBeingDragged && overItem?.kind === "folder" && overItem.planReferenceFolderId === folderId
  const folderDropSide =
    folderId !== null && folderDropIndicator?.planReferenceFolderId === folderId ? folderDropIndicator.side : null
  // The pictures that travel with the dragged one: the whole selection when the
  // dragged picture is selected, so all of them fade together.
  const carriedReferenceIds =
    activeDragItem?.kind === "reference"
      ? referenceIdsMovedWith(activeDragItem.planReferenceId, selection.selectedReferenceIds)
      : []
  const isEmpty = group.references.length === 0
  const isHiddenWhileEmpty = group.folder === null && isEmpty && !isReferenceBeingDragged
  if (isHiddenWhileEmpty) {
    // The hooks above stay registered, so the section is ready the moment a
    // picture is picked up and this component draws the drop zone.
    return <div ref={setNodeRef} />
  }

  const dropHighlightClassName = isDropTarget || isFileDropTarget
    ? "border-primary-container bg-primary-container/10"
    : "border-transparent"
  const dragFadeClassName = isDragging ? "opacity-40" : ""

  function renderBody() {
    if (!isEmpty) {
      const PicturesLayout = moodboardView === "list" ? MoodboardReferenceList : MoodboardMasonry
      return (
        <PicturesLayout
          planReferences={group.references}
          isDragEnabled={isDragEnabled}
          carriedReferenceIds={carriedReferenceIds}
          dropIndicator={dropIndicator}
          selection={selection}
          onOpenDetails={onOpenDetails}
          onOpenMenu={onOpenReferenceMenu}
        />
      )
    }
    if (isFilterActive) {
      return <p className="text-body-md text-outline">No picture here has these tags.</p>
    }
    const emptyMessage =
      group.folder === null
        ? "Drop here to take the picture out of its folder."
        : "Empty. Drag pictures here, or choose this folder in a picture's details."
    return (
      <p className="rounded-shape-md border-2 border-dashed border-surface-container-high px-4 py-6 text-center text-body-md text-outline">
        {emptyMessage}
      </p>
    )
  }

  return (
    <section
      ref={setNodeRef}
      {...dropZoneProps(folderId)}
      aria-label={group.folder === null ? "Unsorted pictures" : `Folder ${group.folder.folder_name}`}
      className={`relative flex flex-col rounded-shape-md border-2 p-2 transition-colors duration-short ease-standard ${dropHighlightClassName} ${dragFadeClassName}`}
    >
      {folderDropSide === null ? null : (
        <span
          aria-hidden="true"
          className={`pointer-events-none absolute inset-x-0 h-1 rounded-full bg-primary-container shadow-glow-sm layer-raised ${
            folderDropSide === "before" ? "-top-3" : "-bottom-3"
          }`}
        />
      )}
      {hasHeading ? (
        <MoodboardFolderHeader
          folder={group.folder}
          pictureCount={pictureCount}
          isCollapsed={isCollapsed}
          dragHandle={
            isDragEnabled && group.folder !== null ? (
              <DragHandle
                ariaLabel={`Move folder ${group.folder.folder_name}`}
                setActivatorNodeRef={setActivatorNodeRef}
                attributes={attributes}
                listeners={listeners}
              />
            ) : null
          }
          onToggleCollapsed={() => onToggleCollapsed(folderId)}
          onRename={onRenameFolder}
          onDelete={onDeleteFolder}
        />
      ) : null}
      <Collapsible isOpen={!isCollapsed}>
        <div className={hasHeading ? "pt-3" : ""}>{renderBody()}</div>
      </Collapsible>
    </section>
  )
}
