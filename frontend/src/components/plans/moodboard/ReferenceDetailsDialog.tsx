import { useId, useRef, useState, type KeyboardEvent } from "react"
import { createPortal } from "react-dom"
import {
  MAX_REFERENCE_CAPTION_LENGTH,
  type PlanReference,
  type PlanReferenceFolder,
} from "../../../api/planReferenceTypes.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { NewFolderControl } from "./NewFolderControl.tsx"
import { ReferenceTagEditor } from "./ReferenceTagEditor.tsx"
import { useBodyScrollLock } from "../../../hooks/useBodyScrollLock.ts"
import { useCloseOnEscape } from "../../../hooks/useCloseOnEscape.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"
import { useDialogFocus } from "../../../hooks/useDialogFocus.ts"

// The field the cursor starts in when the dialog opens from the picture's
// right-click menu: the caption, the tag field (open), or the name field of a new
// folder (open).
export type ReferenceDetailsStartField = "caption" | "tags" | "new-folder"

type ReferenceDetailsDialogProps = {
  planReference: PlanReference
  // The field to put the cursor in on open, or null to start on the first control.
  startField: ReferenceDetailsStartField | null
  folders: PlanReferenceFolder[]
  suggestedTags: string[]
  onClose: () => void
  // Each resolves to the error sentence to show here, or null when it worked.
  onChangeCaption: (planReferenceId: string, caption: string) => Promise<string | null>
  onChangeTags: (planReferenceId: string, tags: string[]) => Promise<string | null>
  onMoveToFolder: (planReferenceId: string, planReferenceFolderId: string | null) => Promise<string | null>
  // Creates a folder with this name and files the picture in it.
  onCreateFolderForReference: (planReferenceId: string, folderName: string) => Promise<string | null>
  onDelete: (planReferenceId: string) => Promise<string | null>
}

// The value the folder list uses for "not in a folder". Folder ids are UUIDs, so
// an empty string cannot be one.
const UNSORTED_CHOICE_VALUE = ""

// Everything about one picture that does not fit on its tile: the picture shown
// large and uncropped, its caption, its tags, the folder it is in, and Delete.
// The folder list here is also the way to file a picture without dragging,
// for a keyboard or a screen reader. "New folder" under the list creates a
// folder and files the picture in it, so a picture that fits no folder yet does
// not have to be closed and dragged. Pressing Escape, the close button, or the
// dark area around the panel closes it. Opened from the picture's right-click
// menu, it can start with the cursor in one field (`startField`), so "Edit
// caption" or "New tag" there needs no second click.
//
// The caption is saved when Enter is pressed or the field loses focus, but only
// when it changed, and a failed save keeps the person's text and shows why. The
// tags and the folder are saved the moment they change. Delete closes the
// dialog once the picture is gone.
export function ReferenceDetailsDialog({
  planReference,
  startField,
  folders,
  suggestedTags,
  onClose,
  onChangeCaption,
  onChangeTags,
  onMoveToFolder,
  onCreateFolderForReference,
  onDelete,
}: ReferenceDetailsDialogProps) {
  const captionFieldId = useId()
  const folderLabelId = useId()
  const [draftCaption, setDraftCaption] = useState(planReference.caption)
  // The caption the server last accepted, so a blur right after Enter does not save it twice.
  const [savedCaption, setSavedCaption] = useState(planReference.caption)
  const { isSaving: isSavingCaption, save: saveCaptionRequest } = useConfirmedSave()
  const [captionErrorMessage, setCaptionErrorMessage] = useState<string | null>(null)
  const [folderErrorMessage, setFolderErrorMessage] = useState<string | null>(null)
  const { isSaving: isDeleting, save: deleteRequest } = useConfirmedSave({ onSaved: onClose })
  const [deleteErrorMessage, setDeleteErrorMessage] = useState<string | null>(null)

  useCloseOnEscape({ onClose })
  useBodyScrollLock()

  const folderChoices: DropdownSelectChoice<string>[] = [
    { value: UNSORTED_CHOICE_VALUE, label: "Unsorted" },
    ...folders.map((folder) => ({ value: folder.plan_reference_folder_id, label: folder.folder_name })),
  ]

  async function saveCaption() {
    const trimmedCaption = draftCaption.trim()
    if (trimmedCaption === savedCaption) {
      return
    }
    await saveCaptionRequest(async () => {
      const saveErrorMessage = await onChangeCaption(planReference.plan_reference_id, trimmedCaption)
      setCaptionErrorMessage(saveErrorMessage)
      if (saveErrorMessage !== null) {
        return false
      }
      setSavedCaption(trimmedCaption)
      setDraftCaption(trimmedCaption)
      return true
    })
  }

  function handleCaptionKeyDown(keyEvent: KeyboardEvent<HTMLInputElement>) {
    if (keyEvent.key === "Enter") {
      keyEvent.preventDefault()
      void saveCaption()
    }
  }

  const dialogBackdropRef = useRef<HTMLDivElement>(null)
  useDialogFocus(dialogBackdropRef)

  async function moveToFolder(chosenValue: string) {
    const chosenFolderId = chosenValue === UNSORTED_CHOICE_VALUE ? null : chosenValue
    setFolderErrorMessage(await onMoveToFolder(planReference.plan_reference_id, chosenFolderId))
  }

  async function deleteReference() {
    await deleteRequest(async () => {
      const failureMessage = await onDelete(planReference.plan_reference_id)
      setDeleteErrorMessage(failureMessage)
      return failureMessage === null
    })
  }

  return createPortal(
    <div
      ref={dialogBackdropRef}
      className="fixed inset-0 layer-dialog flex items-center justify-center bg-scrim/45 p-4 backdrop-blur-sm"
      onClick={(clickEvent) => {
        if (clickEvent.target === clickEvent.currentTarget) {
          onClose()
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Picture details"
        className="relative flex max-h-[90vh] w-full max-w-2xl flex-col gap-5 overflow-y-auto rounded-shape-lg border border-surface-container-high bg-surface-container p-6 shadow-overlay"
      >
        <div className="flex items-center justify-end gap-3">
          <Button
            type="button"
            aria-label="Close"
            className="cursor-pointer rounded-shape-sm p-1 text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface"
            onClick={onClose}
          >
            <MaterialIcon size="md" name="close" />
          </Button>
        </div>
        <div className="flex max-h-[50vh] items-center justify-center">
          <img
            alt={planReference.caption === "" ? "Mood board reference" : planReference.caption}
            src={planReference.image_url}
            className="max-h-[50vh] w-auto max-w-full rounded-shape-md object-contain"
          />
        </div>
        <div className="flex flex-col gap-2">
          <label htmlFor={captionFieldId} className="text-label-lg font-medium text-on-surface-variant">
            Caption
          </label>
          <div className={textInputBoxClassName()}>
            <input
              id={captionFieldId}
              data-autofocus={startField === "caption" ? true : undefined}
              type="text"
              value={draftCaption}
              maxLength={MAX_REFERENCE_CAPTION_LENGTH}
              disabled={isSavingCaption}
              placeholder="What to take from this picture"
              className={TEXT_INPUT_CLASS_NAME}
              onChange={(changeEvent) => setDraftCaption(changeEvent.target.value)}
              onKeyDown={handleCaptionKeyDown}
              onBlur={() => void saveCaption()}
            />
          </div>
          {captionErrorMessage === null ? null : (
            <p role="alert" className="text-label-md text-error">
              {captionErrorMessage}
            </p>
          )}
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-label-lg font-medium text-on-surface-variant">Tags</span>
          <ReferenceTagEditor
            tags={planReference.tags}
            suggestedTags={suggestedTags}
            isEntryOpenAtStart={startField === "tags"}
            onChangeTags={(tags) => onChangeTags(planReference.plan_reference_id, tags)}
          />
        </div>
        <div className="flex flex-col gap-2">
          <span id={folderLabelId} className="text-label-lg font-medium text-on-surface-variant">
            Folder
          </span>
          <DropdownSelect
            labelId={folderLabelId}
            choices={folderChoices}
            selectedValue={planReference.plan_reference_folder_id ?? UNSORTED_CHOICE_VALUE}
            onSelect={(chosenValue) => void moveToFolder(chosenValue)}
            widthClassName="w-full"
          />
          {folderErrorMessage === null ? null : (
            <p role="alert" className="text-label-md text-error">
              {folderErrorMessage}
            </p>
          )}
          <NewFolderControl
            existingFolderNames={folders.map((folder) => folder.folder_name)}
            formPlacement="in-place-of-button"
            buttonTooltip="Move this picture into a new folder"
            isFormOpenAtStart={startField === "new-folder"}
            onCreate={(folderName) => onCreateFolderForReference(planReference.plan_reference_id, folderName)}
          />
        </div>
        <div className="flex items-center justify-end gap-3 pt-2">
          {deleteErrorMessage === null ? null : (
            <p role="alert" className="text-label-md text-error">
              {deleteErrorMessage}
            </p>
          )}
          <Button
            type="button"
            disabled={isDeleting}
            className="flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm px-4 text-body-md font-medium text-error transition-colors hover:bg-error/10"
            onClick={() => void deleteReference()}
          >
            <MaterialIcon size="md" name="delete" />
            Delete picture
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
