import { useId, useState } from "react"
import type { PlanReferenceFolder } from "../../../api/planReferenceTypes.ts"
import { useShowSnackbar } from "../../../contexts/snackbarContext.ts"
import { Button } from "../../Button.tsx"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME } from "./moodboardToolbarClassNames.ts"
import { NewFolderControl } from "./NewFolderControl.tsx"
import { SelectionTagsButton } from "./SelectionTagsButton.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type MoodboardSelectionActionsProps = {
  selectedCount: number
  folders: PlanReferenceFolder[]
  // The tags every selected picture has, and every tag used on the board.
  commonTags: string[]
  suggestedTags: string[]
  // Each resolves to the error sentence to show, or null when it worked.
  onMoveToFolder: (planReferenceFolderId: string | null) => Promise<string | null>
  onCreateFolder: (folderName: string) => Promise<string | null>
  onChangeTags: (tags: string[]) => Promise<string | null>
  onDeleteSelected: () => Promise<string | null>
}

// The choice the folder list shows while nothing has been picked. Picking a folder
// moves the pictures at once, so the list never keeps a folder as its value.
const MOVE_PROMPT_VALUE = "move-prompt"
// The value for "not in a folder". Folder ids are UUIDs, so this cannot be one.
const UNSORTED_VALUE = "unsorted"

// What can be done with the selected pictures of the Moodboard tab, drawn in
// the header next to the Done button while select mode is on:
//
// - a folder list, where choosing a folder (or Unsorted) moves them all there,
//   the same list the picture details dialog has;
// - "New folder", which makes a folder and moves them into it;
// - "Tags", a panel that edits the tags of all of them (`SelectionTagsButton`);
// - Delete, which asks first (`ConfirmDialog`) and says how many pictures go.
//   It asks because "Select all" makes it two presses to delete a whole board,
//   and a deleted picture cannot be brought back.
//
// All four are drawn from the moment select mode starts and are greyed out
// until a picture is selected. If they only appeared with the first selected
// picture, the row would change width at that moment and its other controls
// would move. A move that fails says why in a snackbar (a message at the
// bottom of the page), which also leaves the row as it is; a delete that
// fails says why in its dialog. Dragging the
// selection onto a folder moves it as well. While the page is under 840px wide,
// New folder and Delete show only their icons, so the row stays on one line.
export function MoodboardSelectionActions({
  selectedCount,
  folders,
  commonTags,
  suggestedTags,
  onMoveToFolder,
  onCreateFolder,
  onChangeTags,
  onDeleteSelected,
}: MoodboardSelectionActionsProps) {
  const moveLabelId = useId()
  const showSnackbar = useShowSnackbar()
  const [isDeleteConfirmOpen, setIsDeleteConfirmOpen] = useState(false)
  const { isSaving: isDeleting, save: deleteRequest } = useConfirmedSave({
    onSaved: () => setIsDeleteConfirmOpen(false),
  })
  const [deleteErrorMessage, setDeleteErrorMessage] = useState<string | null>(null)
  const isNothingSelected = selectedCount === 0

  const folderChoices: DropdownSelectChoice<string>[] = [
    { value: MOVE_PROMPT_VALUE, label: "Move to folder", leadingIcon: <MaterialIcon size="md" name="folder_open" /> },
    { value: UNSORTED_VALUE, label: "Unsorted" },
    ...folders.map((folder) => ({ value: folder.plan_reference_folder_id, label: folder.folder_name })),
  ]

  function showFailure(failureMessage: string | null) {
    if (failureMessage !== null) {
      showSnackbar({ tone: "error", message: failureMessage })
    }
  }

  async function moveSelectedToChosenFolder(chosenValue: string) {
    if (chosenValue === MOVE_PROMPT_VALUE) {
      return
    }
    const chosenFolderId = chosenValue === UNSORTED_VALUE ? null : chosenValue
    showFailure(await onMoveToFolder(chosenFolderId))
  }

  async function deleteSelected() {
    await deleteRequest(async () => {
      const failureMessage = await onDeleteSelected()
      setDeleteErrorMessage(failureMessage)
      return failureMessage === null
    })
  }

  return (
    <div role="group" aria-label="Selected pictures" className="ml-auto flex flex-wrap items-center justify-end gap-3">
      <span id={moveLabelId} className="sr-only">
        Move the selected pictures to a folder
      </span>
      {/* The shared list has no greyed-out look of its own, so the wrapper gives it one. */}
      <div className={isNothingSelected ? "pointer-events-none opacity-60" : ""}>
        <DropdownSelect
          labelId={moveLabelId}
          choices={folderChoices}
          selectedValue={MOVE_PROMPT_VALUE}
          isDisabled={isNothingSelected}
          onSelect={(chosenValue) => void moveSelectedToChosenFolder(chosenValue)}
          widthClassName="w-48"
        />
      </div>
      <NewFolderControl
        existingFolderNames={folders.map((folder) => folder.folder_name)}
        formPlacement="panel-under-button-end"
        panelHint="The selected pictures are moved into the new folder."
        buttonTooltip="Move the selected pictures into a new folder"
        isLabelHiddenOnNarrowPage
        isDisabled={isNothingSelected}
        onCreate={onCreateFolder}
      />
      <SelectionTagsButton
        commonTags={commonTags}
        suggestedTags={suggestedTags}
        isDisabled={isNothingSelected}
        onChangeTags={onChangeTags}
      />
      <HoverTooltip label="Delete the selected pictures">
        <Button
          type="button"
          aria-label="Delete"
          disabled={isNothingSelected || isDeleting}
          className="flex h-control-md shrink-0 cursor-pointer items-center gap-2 rounded-shape-sm px-4 text-label-lg text-error transition-colors hover:bg-error/10 disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:bg-transparent"
          onClick={() => {
            setDeleteErrorMessage(null)
            setIsDeleteConfirmOpen(true)
          }}
        >
          <MaterialIcon size="md" name="delete" />
          <span className={LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME}>Delete</span>
        </Button>
      </HoverTooltip>
      {isDeleteConfirmOpen ? (
        <ConfirmDialog
          iconName="delete"
          iconWellClassName="bg-error/15 text-error"
          heading={selectedCount === 1 ? "Delete this picture?" : `Delete ${selectedCount} pictures?`}
          body="The selected pictures are removed from the mood board. This cannot be undone."
          confirmLabel="Delete"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeleting}
          errorMessage={deleteErrorMessage}
          onCancel={() => setIsDeleteConfirmOpen(false)}
          onConfirm={() => void deleteSelected()}
        />
      ) : null}
    </div>
  )
}
