import { useState, type ReactNode } from "react"
import type { ShotSetup } from "../../../api/shotTypes.ts"
import { Button } from "../../Button.tsx"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { CountChip } from "../../CountChip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { NAME_WITH_ACTIONS_CLASS_NAME, NameActionButton } from "../PlanItemParts.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

type ShotSetupHeadingProps = {
  setup: ShotSetup
  // The setup's letter, worked out from its place in the list: "A", "B", ...
  setupLetter: string
  // The grip the setup is dragged by, or null when it cannot be dragged.
  dragHandle: ReactNode | null
  // How many shots the setup holds. It stays visible while the setup is
  // collapsed, so the person can see what is hidden.
  shotCount: number
  // True when the setup has a block on the Shoot Day schedule. Deleting the
  // setup removes that block, and the delete dialog says so.
  isOnShootDaySchedule: boolean
  // True while the setup's shots are hidden.
  isCollapsed: boolean
  onToggleCollapsed: () => void
  onEdit: () => void
  // Opens the form that adds a shot to this setup.
  onAddShot: () => void
  // Resolves to true when the setup was copied.
  onDuplicate: () => Promise<boolean>
  // Resolves to true when the setup was deleted.
  onDelete: () => Promise<boolean>
}

// The heading above the shots of one setup: "Setup A — Natural light" and a
// count of its shots. A pencil to edit the setup, a plus to add a shot to it, a
// copy button to duplicate it, and a bin to delete it sit right after the name
// and show while the pointer is over the name. Duplicate puts a copy of the
// setup, with a copy of each of its shots, right below it. A shot can also be
// added from the Shots tab's own Add shot button, which has a Setup list.
// Pressing the name, or the chevron before it, collapses the setup's shots or
// opens them again. The grip stays outside that button, because a button cannot
// sit inside a button. Deleting a setup that holds shots asks first, because the
// setup's name and place are lost, and so is its block on the Shoot Day schedule
// if it has one; its shots are not, and the dialog says so. An empty setup is
// deleted without asking.
export function ShotSetupHeading({
  setup,
  setupLetter,
  dragHandle,
  shotCount,
  isOnShootDaySchedule,
  isCollapsed,
  onToggleCollapsed,
  onEdit,
  onAddShot,
  onDuplicate,
  onDelete,
}: ShotSetupHeadingProps) {
  const [isConfirmingDelete, setIsConfirmingDelete] = useState(false)
  const { isSaving: isDeleting, save: deleteRequest } = useConfirmedSave({
    onSaved: () => setIsConfirmingDelete(false),
  })

  async function deleteSetup() {
    await deleteRequest(onDelete)
  }

  // A setup with no shots has nothing to lose but its name and place, so it is
  // deleted at once. A setup with shots asks first.
  function askToDeleteSetup() {
    if (shotCount === 0) {
      void onDelete()
      return
    }
    setIsConfirmingDelete(true)
  }

  return (
    <div className="flex items-center justify-between gap-3">
      <div className={NAME_WITH_ACTIONS_CLASS_NAME}>
        <h4 className="flex min-w-0 items-center gap-3 text-title-md font-semibold text-on-surface">
          {dragHandle}
          <Button
            type="button"
            aria-expanded={!isCollapsed}
            aria-label={`${isCollapsed ? "Expand" : "Collapse"} setup ${setupLetter}`}
            className="flex min-w-0 cursor-pointer items-center gap-3 rounded-shape-sm text-left"
            onClick={onToggleCollapsed}
          >
            <MaterialIcon
              size="md"
              name="expand_more"
              className={`shrink-0 text-outline transition-transform duration-medium ease-standard ${isCollapsed ? "-rotate-90" : ""}`}
            />
            <MaterialIcon size="md" name="layers" className="shrink-0 text-outline" />
            <TruncatedText as="span" text={`Setup ${setupLetter} — ${setup.setup_name}`} className="min-w-0" />
            <CountChip label={shotCount} />
          </Button>
        </h4>
        <NameActionButton
          label="Edit this setup"
          ariaLabel={`Edit setup ${setupLetter}`}
          iconName="edit"
          onPress={onEdit}
        />
        <NameActionButton
          label="Add a shot to this setup"
          ariaLabel={`Add a shot to setup ${setupLetter}`}
          iconName="add"
          onPress={onAddShot}
        />
        <NameActionButton
          label="Duplicate this setup"
          ariaLabel={`Duplicate setup ${setupLetter}`}
          iconName="content_copy"
          onPress={() => void onDuplicate()}
        />
        <NameActionButton
          label="Delete this setup"
          ariaLabel={`Delete setup ${setupLetter}`}
          iconName="delete"
          onPress={askToDeleteSetup}
        />
      </div>
      {isConfirmingDelete ? (
        <ConfirmDialog
          iconName="delete_forever"
          iconWellClassName="bg-error/15 text-error"
          heading={`Delete setup ${setupLetter}?`}
          body={
            isOnShootDaySchedule
              ? "The shots in this setup stay on the shot list, with no setup. Only the setup's name and place are removed. Its block on the Timeline is removed too, and its shots stay on the list."
              : "The shots in this setup stay on the shot list, with no setup. Only the setup's name and place are removed."
          }
          confirmLabel="Delete setup"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeleting}
          onCancel={() => setIsConfirmingDelete(false)}
          onConfirm={() => {
            void deleteSetup()
          }}
        />
      ) : null}
    </div>
  )
}
