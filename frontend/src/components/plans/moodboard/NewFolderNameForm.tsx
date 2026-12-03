import { useState, type KeyboardEvent } from "react"
import { MAX_FOLDER_NAME_LENGTH } from "../../../api/planReferenceTypes.ts"
import { buildNameTakenMessage, isNameTaken } from "../../../duplicateName.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"

type NewFolderNameFormProps = {
  // The names of the board's folders, so the field can refuse a name already in use.
  existingFolderNames: string[]
  // Resolves to the error sentence to show here, or null when the folder was created.
  onCreate: (folderName: string) => Promise<string | null>
  // Called when the form is finished: the folder was created, or the person cancelled.
  onClose: () => void
}

// The name field of a new mood board folder, with its Cancel and Create
// buttons. `NewFolderControl` shows it, in a panel under the "New folder"
// button or in place of that button. The form is mounted when it opens and
// unmounted when it closes, so the typed name starts empty every time.
//
// Enter or Create makes the folder, Escape or Cancel closes the form. A blank
// name does nothing, because the API would refuse it. A name that a folder on
// the board already has is refused here, with a sentence under the field and
// the Create button greyed out, so two folders never share a name. A refusal
// from the API (for example, too many folders) is shown under the field with
// the name kept, so the person does not retype it.
export function NewFolderNameForm({ existingFolderNames, onCreate, onClose }: NewFolderNameFormProps) {
  const [draftName, setDraftName] = useState("")
  const [isCreating, setIsCreating] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const isDraftNameTaken = isNameTaken(existingFolderNames, draftName)

  async function createFolder() {
    const trimmedName = draftName.trim()
    if (trimmedName === "" || isDraftNameTaken || isCreating) {
      return
    }
    setIsCreating(true)
    const createErrorMessage = await onCreate(trimmedName)
    setIsCreating(false)
    if (createErrorMessage === null) {
      onClose()
    } else {
      setErrorMessage(createErrorMessage)
    }
  }

  function handleKeyDown(keyEvent: KeyboardEvent<HTMLDivElement>) {
    if (keyEvent.key === "Enter" && keyEvent.target instanceof HTMLInputElement) {
      keyEvent.preventDefault()
      void createFolder()
    }
    if (keyEvent.key === "Escape") {
      // Without this, the same press would also close a details dialog around
      // the form, or turn select mode off.
      keyEvent.stopPropagation()
      onClose()
    }
  }

  return (
    <div className="flex flex-col gap-2" onKeyDown={handleKeyDown}>
      <div className={textInputBoxClassName()}>
          <input
            type="text"
            autoFocus
            value={draftName}
            maxLength={MAX_FOLDER_NAME_LENGTH}
            disabled={isCreating}
            placeholder="Folder name"
            aria-label="New folder name"
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => setDraftName(changeEvent.target.value)}
        />
      </div>
      <div className="flex items-center justify-end gap-2 pt-1">
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} disabled={isCreating} onClick={onClose}>
          Cancel
        </Button>
        <Button
          type="button"
          className={PRIMARY_BUTTON_CLASS_NAME}
          disabled={isCreating || draftName.trim() === "" || isDraftNameTaken}
          onClick={() => void createFolder()}
        >
          Create
        </Button>
      </div>
      {isDraftNameTaken ? (
        <p role="alert" className="text-label-md text-error">
          {buildNameTakenMessage("folder", draftName)}
        </p>
      ) : null}
      {errorMessage === null || isDraftNameTaken ? null : (
        <p role="alert" className="text-label-md text-error">
          {errorMessage}
        </p>
      )}
    </div>
  )
}
