import type { PlanGear } from "../../../api/planGearTypes.ts"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"

type RemoveKitItemDialogProps = {
  planGear: PlanGear
  // How many shots plan the item, or null when that could not be read.
  shotCount: number | null
  isPending: boolean
  onCancel: () => void
  onConfirm: () => void
}

// The sentence that says which shots lose the item. Removing a kit item also
// takes it off every shot that planned it, so the person is told before it
// happens, with the number when it is known.
function describeAffectedShots(shotCount: number | null): string {
  if (shotCount === null) {
    return "any shots that plan it"
  }
  return shotCount === 1 ? "the 1 shot that plans it" : `the ${shotCount} shots that plan it`
}

// Asks the person to confirm removing an item from the kit list, or dismissing
// a suggestion, because the item also leaves the shots that planned it. A shot
// may plan a suggestion before it is accepted, so dismissing one can affect
// shots too, and the words then say "dismiss".
export function RemoveKitItemDialog({ planGear, shotCount, isPending, onCancel, onConfirm }: RemoveKitItemDialogProps) {
  const isSuggestion = planGear.plan_gear_status === "suggested"
  const affectedShots = describeAffectedShots(shotCount)
  return (
    <ConfirmDialog
      iconName="inventory_2"
      iconWellClassName="bg-error/15 text-error"
      heading={isSuggestion ? "Dismiss the suggestion?" : "Remove from the kit?"}
      body={
        isSuggestion
          ? `${planGear.display_name} will be dismissed and taken off ${affectedShots}.`
          : `${planGear.display_name} will be removed from this plan's kit list and from ${affectedShots}.`
      }
      confirmLabel={isSuggestion ? "Dismiss" : "Remove"}
      confirmIconName="delete"
      confirmClassName={deleteConfirmButtonClassName}
      isConfirmPending={isPending}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}
