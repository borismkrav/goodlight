import {
  MAX_TAGS_PER_REFERENCE,
  type PlanReference,
  type PlanReferenceFolder,
} from "../../../api/planReferenceTypes.ts"
import { ContextMenu, ContextMenuItem, ContextSubmenu } from "../../ContextMenu.tsx"
import type { ContextMenuPosition } from "../../contextMenuPosition.ts"
import type { ReferenceDetailsStartField } from "./ReferenceDetailsDialog.tsx"

type ReferenceContextMenuProps = {
  planReference: PlanReference
  folders: PlanReferenceFolder[]
  // Every tag used anywhere on the board, offered as tags to put on this picture.
  boardTags: string[]
  position: ContextMenuPosition
  // Opens the details dialog of the picture, with the cursor already in the
  // named field, or with nothing focused yet when it is null.
  onOpenDetails: (startField: ReferenceDetailsStartField | null) => void
  onChangeTags: (tags: string[]) => void
  onMoveToFolder: (planReferenceFolderId: string | null) => void
  onDelete: () => void
  onClose: () => void
}

// The right-click menu of one mood board picture (`ContextMenu`). It holds the
// same choices as the picture's details dialog (`ReferenceDetailsDialog`), so a
// picture can be changed without opening the dialog first:
//
// - "Open details" and "Edit caption" open the dialog, the second with the cursor
//   in the caption field, because a caption is typed and a menu has no room for a field.
// - "Tags" lists every tag on the board with a check mark on the ones this picture
//   has; choosing one adds or removes it. A picture that has the most tags allowed
//   (`MAX_TAGS_PER_REFERENCE`) can only lose one. "New tag" opens the dialog
//   with the tag field open, for a word no picture has yet.
// - "Move to folder" lists the unsorted pictures and every folder, with a check
//   mark on the one the picture is in. "New folder" opens the dialog with the new
//   folder's name field open.
// - "Delete picture" asks first (the caller shows the question), because a
//   picture deleted from a right-click is easy to choose by mistake.
export function ReferenceContextMenu({
  planReference,
  folders,
  boardTags,
  position,
  onOpenDetails,
  onChangeTags,
  onMoveToFolder,
  onDelete,
  onClose,
}: ReferenceContextMenuProps) {
  const hasReachedTagLimit = planReference.tags.length >= MAX_TAGS_PER_REFERENCE
  const currentFolderId = planReference.plan_reference_folder_id

  function toggleTag(tag: string) {
    const hasTag = planReference.tags.includes(tag)
    const nextTags = hasTag
      ? planReference.tags.filter((currentTag) => currentTag !== tag)
      : [...planReference.tags, tag]
    onChangeTags(nextTags)
  }

  return (
    <ContextMenu position={position} ariaLabel="Mood board picture" onClose={onClose}>
      <ContextMenuItem iconName="open_in_full" label="Open details" onSelect={() => onOpenDetails(null)} />
      <ContextMenuItem iconName="edit" label="Edit caption" onSelect={() => onOpenDetails("caption")} />
      <ContextSubmenu iconName="sell" label="Tags" submenuAriaLabel="Tags of this picture">
        {boardTags.map((tag) => {
          const hasTag = planReference.tags.includes(tag)
          return (
            <ContextMenuItem
              key={tag}
              iconName="sell"
              label={tag}
              isChecked={hasTag}
              isDisabled={!hasTag && hasReachedTagLimit}
              onSelect={() => toggleTag(tag)}
            />
          )
        })}
        <ContextMenuItem
          iconName="add"
          label="New tag"
          detail={hasReachedTagLimit ? `${MAX_TAGS_PER_REFERENCE} at most` : undefined}
          isDisabled={hasReachedTagLimit}
          onSelect={() => onOpenDetails("tags")}
        />
      </ContextSubmenu>
      <ContextSubmenu iconName="drive_file_move" label="Move to folder" submenuAriaLabel="Choose a folder">
        <ContextMenuItem
          iconName="photo_library"
          label="Unsorted"
          isChecked={currentFolderId === null}
          onSelect={() => onMoveToFolder(null)}
        />
        {folders.map((folder) => (
          <ContextMenuItem
            key={folder.plan_reference_folder_id}
            iconName="folder"
            label={folder.folder_name}
            isChecked={currentFolderId === folder.plan_reference_folder_id}
            onSelect={() => onMoveToFolder(folder.plan_reference_folder_id)}
          />
        ))}
        <ContextMenuItem iconName="create_new_folder" label="New folder" onSelect={() => onOpenDetails("new-folder")} />
      </ContextSubmenu>
      <ContextMenuItem iconName="delete" label="Delete picture" tone="danger" onSelect={onDelete} />
    </ContextMenu>
  )
}
