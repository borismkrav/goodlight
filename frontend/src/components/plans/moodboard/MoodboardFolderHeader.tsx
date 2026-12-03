import { useRef, useState, type KeyboardEvent, type ReactNode } from "react"
import { MAX_FOLDER_NAME_LENGTH, type PlanReferenceFolder } from "../../../api/planReferenceTypes.ts"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { CountChip } from "../../CountChip.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type MoodboardFolderHeaderProps = {
  // The folder this heading belongs to, or null for the unsorted pictures,
  // which cannot be renamed, deleted, or moved.
  folder: PlanReferenceFolder | null
  // The number of pictures in the group, counting the ones a tag filter hides.
  pictureCount: number
  isCollapsed: boolean
  // The grip that picks the folder up, or null when dragging is off.
  dragHandle: ReactNode
  onToggleCollapsed: () => void
  // Resolves to the error sentence to show here, or null when the rename worked.
  onRename: (planReferenceFolderId: string, folderName: string) => Promise<string | null>
  onDelete: (folder: PlanReferenceFolder) => void
}

const ICON_BUTTON_CLASS_NAME =
  "inline-flex cursor-pointer rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"

// The heading row of one folder of the mood board, or of the unsorted
// pictures: the grip, the name, the picture count, and the buttons that collapse
// or delete the folder. The name is edited in place: press it, type, and press
// Enter or leave the field to save, or Escape to cancel. A blank or unchanged
// name closes the field without a request, and a failed save keeps the field
// open with the reason.
export function MoodboardFolderHeader({
  folder,
  pictureCount,
  isCollapsed,
  dragHandle,
  onToggleCollapsed,
  onRename,
  onDelete,
}: MoodboardFolderHeaderProps) {
  const [draftName, setDraftName] = useState<string | null>(null)
  const { isSaving, save } = useConfirmedSave({ onSaved: endEditing })
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  // True from the moment an edit ends until the next edit starts. Closing the
  // field fires a last blur event that still holds the old draft, and without
  // this the blur would save a draft the person cancelled, or save a saved one twice.
  const hasEditEndedRef = useRef(false)
  const isEditing = draftName !== null
  const folderName = folder === null ? "Unsorted" : folder.folder_name

  function startEditing() {
    hasEditEndedRef.current = false
    setErrorMessage(null)
    setDraftName(folderName)
  }

  function endEditing() {
    hasEditEndedRef.current = true
    setDraftName(null)
    setErrorMessage(null)
  }

  async function saveName() {
    if (folder === null || draftName === null || hasEditEndedRef.current) {
      return
    }
    const trimmedName = draftName.trim()
    if (trimmedName === "" || trimmedName === folder.folder_name) {
      endEditing()
      return
    }
    await save(async () => {
      const renameErrorMessage = await onRename(folder.plan_reference_folder_id, trimmedName)
      if (renameErrorMessage !== null) {
        setErrorMessage(renameErrorMessage)
      }
      return renameErrorMessage === null
    })
  }

  function handleKeyDown(keyEvent: KeyboardEvent<HTMLInputElement>) {
    if (keyEvent.key === "Enter") {
      keyEvent.preventDefault()
      void saveName()
    }
    if (keyEvent.key === "Escape") {
      endEditing()
    }
  }

  function renderFolderName(): ReactNode {
    if (isEditing) {
      return (
        <div className={textInputBoxClassName({ heightClassName: "h-control-sm" })}>
          <input
            type="text"
            autoFocus
            value={draftName ?? ""}
            maxLength={MAX_FOLDER_NAME_LENGTH}
            disabled={isSaving}
            aria-label="Folder name"
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => setDraftName(changeEvent.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={() => void saveName()}
          />
        </div>
      )
    }
    if (folder === null) {
      return <h3 className="text-title-md font-semibold text-on-surface">{folderName}</h3>
    }
    return (
      <h3 className="min-w-0">
        <Button
          type="button"
          aria-label={`Rename folder ${folderName}`}
          className="block max-w-full cursor-pointer rounded-shape-sm text-left transition-colors hover:text-primary"
          onClick={startEditing}
        >
          <TruncatedText as="span" text={folderName} className="block text-title-md font-semibold text-on-surface" />
        </Button>
      </h3>
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        {dragHandle}
        <MaterialIcon
          size="md"
          name={folder === null ? "photo_library" : "folder"}
          className="shrink-0 text-primary"
        />
        {renderFolderName()}
        <CountChip label={pictureCount} />
        <div className="ml-auto flex items-center gap-1">
          {folder === null ? null : (
            <HoverTooltip label="Delete this folder">
              <Button
                type="button"
                aria-label={`Delete folder ${folderName}`}
                className={`${ICON_BUTTON_CLASS_NAME} hover:text-error`}
                onClick={() => onDelete(folder)}
              >
                <MaterialIcon size="md" name="delete" />
              </Button>
            </HoverTooltip>
          )}
          <HoverTooltip label={isCollapsed ? "Show pictures" : "Hide pictures"}>
            <Button
              type="button"
              aria-label={`${isCollapsed ? "Show" : "Hide"} the pictures of ${folderName}`}
              aria-expanded={!isCollapsed}
              className={ICON_BUTTON_CLASS_NAME}
              onClick={onToggleCollapsed}
            >
              <MaterialIcon
                size="md"
                name="expand_more"
                className={`transition-transform duration-medium ease-standard ${isCollapsed ? "" : "rotate-180"}`}
              />
            </Button>
          </HoverTooltip>
        </div>
      </div>
      {errorMessage === null ? null : (
        <p role="alert" className="text-label-md text-error">
          {errorMessage}
        </p>
      )}
    </div>
  )
}
