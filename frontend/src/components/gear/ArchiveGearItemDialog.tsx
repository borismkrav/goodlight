import type { OwnedGearUsage } from "../../api/types.ts"
import { ConfirmDialog } from "../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "../plans/planListParts.tsx"

type ArchiveGearItemDialogProps = {
  // How many plans and shots use the item, or null when that could not be read.
  gearUsage: OwnedGearUsage | null
  isPending: boolean
  onCancel: () => void
  onConfirm: () => void
}

function countLabel(count: number, singularNoun: string): string {
  return count === 1 ? `1 ${singularNoun}` : `${count} ${singularNoun}s`
}

// The sentence that says where the item is removed from. Archiving an owned
// item removes it from the kit list of every plan that lists it and from every
// shot that planned it, so the person is told before it happens, with the
// numbers when they are known.
function describeAffectedPlans(gearUsage: OwnedGearUsage | null): string {
  if (gearUsage === null) {
    return "the kit list of any plan that uses it, and from any shots that plan it"
  }
  const planText = `the kit list of ${countLabel(gearUsage.plan_count, "plan")}`
  if (gearUsage.shot_count === 0) {
    return planText
  }
  return `${planText} and from ${countLabel(gearUsage.shot_count, "shot")}`
}

// Asks the person to confirm archiving a gear item, because the item also
// leaves their plans' kit lists and the shots that planned it.
export function ArchiveGearItemDialog({ gearUsage, isPending, onCancel, onConfirm }: ArchiveGearItemDialogProps) {
  return (
    <ConfirmDialog
      iconName="archive"
      iconWellClassName="bg-error/15 text-error"
      heading="Archive this item?"
      body={`An archived item counts as not owned, so it will also be removed from ${describeAffectedPlans(gearUsage)}. Unarchiving it does not put it back.`}
      confirmLabel="Archive"
      confirmIconName="archive"
      confirmClassName={deleteConfirmButtonClassName}
      isConfirmPending={isPending}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}
