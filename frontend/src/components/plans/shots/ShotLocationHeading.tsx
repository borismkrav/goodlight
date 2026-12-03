import { useState, type ReactNode } from "react"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { formatShotNumber } from "../../../shots/shotListLayout.ts"
import { Button } from "../../Button.tsx"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { CountChip } from "../../CountChip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { NAME_WITH_ACTIONS_CLASS_NAME, NameActionButton } from "../PlanItemParts.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type ShotLocationHeadingProps = {
  // The grip the location is dragged by, or null when it cannot be dragged (the
  // setups with no location are not a place and stay last).
  dragHandle: ReactNode | null
  // The name of the location the setups below are under, or null for the setups
  // with no location.
  locationName: string | null
  // The location's number in the list, counted from 1, or null with no location.
  locationNumber: number | null
  // How many setups the location holds. It stays visible while the location is
  // collapsed, so the person can see what is hidden.
  setupCount: number
  // True while the location's setups are hidden.
  isCollapsed: boolean
  onToggleCollapsed: () => void
  // Saves the new name of the location. Resolves to true when it was saved. Null
  // for "No location", which is not a place and has no name.
  onRename: ((locationName: string) => Promise<boolean>) | null
  // Opens the form that adds a setup under this location. Null for "No
  // location", which a new setup is not added to.
  onAddSetup: (() => void) | null
  // Deletes the location. Resolves to true when it was deleted. Null for "No
  // location", which cannot be deleted.
  onDelete: (() => Promise<boolean>) | null
}

// The heading above the setups of one location: "Location 01 — Rooftop". Setups
// with no location are grouped under "No location", so they are not read as
// belonging to the location above them. Pressing the name, or the chevron
// before it, collapses the location's setups or opens them again. The pencil,
// shown right after the name while the pointer is over it, turns the name into
// a text box: Enter or leaving the box saves it, and Escape keeps the old name.
// The plus next to it opens the form that adds a setup under the location. The
// bin after that deletes the location after a confirmation; its setups and
// their shots stay on the list, under "No location". The grip before the
// chevron drags the whole location above or below the other locations.
export function ShotLocationHeading({
  dragHandle,
  locationName,
  locationNumber,
  setupCount,
  isCollapsed,
  onToggleCollapsed,
  onRename,
  onAddSetup,
  onDelete,
}: ShotLocationHeadingProps) {
  const [isRenaming, setIsRenaming] = useState(false)
  const { save } = useConfirmedSave({ onSaved: () => setIsRenaming(false) })
  const [isConfirmingDelete, setIsConfirmingDelete] = useState(false)
  const { isSaving: isDeleting, save: deleteRequest } = useConfirmedSave({
    onSaved: () => setIsConfirmingDelete(false),
  })
  const [draftName, setDraftName] = useState(locationName ?? "")

  const hasPlace = locationName !== null && locationNumber !== null
  const headingText = hasPlace ? `Location ${formatShotNumber(locationNumber)} — ${locationName}` : "No location"

  async function deleteLocation() {
    if (onDelete === null) {
      return
    }
    await deleteRequest(onDelete)
  }

  function startRenaming() {
    setDraftName(locationName ?? "")
    setIsRenaming(true)
  }

  function stopRenaming() {
    setIsRenaming(false)
    setDraftName(locationName ?? "")
  }

  // Leaving the box also runs this once Enter has saved; `save` refuses to start
  // a second save while the first is running.
  async function saveName() {
    if (onRename === null) {
      return
    }
    const trimmedName = draftName.trim()
    if (trimmedName === "" || trimmedName === locationName) {
      stopRenaming()
      return
    }
    await save(() => onRename(trimmedName))
  }

  if (isRenaming && hasPlace) {
    return (
      <div className="flex items-center gap-3">
        <MaterialIcon size="lg" name="folder_open" className="shrink-0 text-outline" />
        <span className="shrink-0 text-title-lg font-semibold text-on-surface">
          Location {formatShotNumber(locationNumber)} —
        </span>
        <div className={`${textInputBoxClassName()} min-w-0 flex-1`}>
          <input
            type="text"
            value={draftName}
            maxLength={120}
            aria-label={`Name of location ${formatShotNumber(locationNumber)}`}
            className={TEXT_INPUT_CLASS_NAME}
            onChange={(changeEvent) => setDraftName(changeEvent.target.value)}
            onKeyDown={(keyEvent) => {
              if (keyEvent.key === "Enter") {
                void saveName()
              } else if (keyEvent.key === "Escape") {
                stopRenaming()
              }
            }}
            onBlur={() => void saveName()}
            // The name box opens only when the person asked to rename.
            autoFocus
          />
        </div>
      </div>
    )
  }

  return (
    <div className={NAME_WITH_ACTIONS_CLASS_NAME}>
      <h3 className="flex min-w-0 items-center gap-3 text-title-lg font-semibold text-on-surface">
        {dragHandle}
        <Button
          type="button"
          aria-expanded={!isCollapsed}
          aria-label={`${isCollapsed ? "Expand" : "Collapse"} ${headingText}`}
          className="flex min-w-0 cursor-pointer items-center gap-3 rounded-shape-sm text-left"
          onClick={onToggleCollapsed}
        >
          <MaterialIcon
            size="md"
            name="expand_more"
            className={`shrink-0 text-outline transition-transform duration-medium ease-standard ${isCollapsed ? "-rotate-90" : ""}`}
          />
          <MaterialIcon size="lg" name="folder_open" className="shrink-0 text-outline" />
          <TruncatedText as="span" text={headingText} className="min-w-0" />
          <CountChip label={setupCount} />
        </Button>
      </h3>
      {onRename === null || !hasPlace ? null : (
        <NameActionButton
          label="Rename this location"
          ariaLabel={`Rename ${headingText}`}
          iconName="edit"
          onPress={startRenaming}
        />
      )}
      {onAddSetup === null ? null : (
        <NameActionButton
          label="Add a setup to this location"
          ariaLabel={`Add a setup to ${headingText}`}
          iconName="add"
          onPress={onAddSetup}
        />
      )}
      {onDelete === null ? null : (
        <NameActionButton
          label="Delete this location"
          ariaLabel={`Delete ${headingText}`}
          iconName="delete"
          onPress={() => setIsConfirmingDelete(true)}
        />
      )}
      {isConfirmingDelete ? (
        <ConfirmDialog
          iconName="delete_forever"
          iconWellClassName="bg-error/15 text-error"
          heading={`Delete ${headingText}?`}
          body="The setups at this location, and the shots in them, stay on the shot list under No location. Only the location is removed."
          confirmLabel="Delete location"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeleting}
          onCancel={() => setIsConfirmingDelete(false)}
          onConfirm={() => {
            void deleteLocation()
          }}
        />
      ) : null}
    </div>
  )
}
