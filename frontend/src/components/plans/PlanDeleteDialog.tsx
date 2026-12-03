import type { PlanActions } from "../../hooks/usePlanActions.ts"
import { ConfirmDialog } from "../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "./planListParts.tsx"

// The "Delete plan?" confirmation. It shows only while `planActions` holds a plan
// waiting for confirmation, so the plans page and the left nav can both render it.
export function PlanDeleteDialog({ planActions }: { planActions: PlanActions }) {
  const { planPendingDelete } = planActions
  if (planPendingDelete === null) {
    return null
  }
  return (
    <ConfirmDialog
      iconName="delete_forever"
      iconWellClassName="bg-error/15 text-error"
      heading="Delete plan?"
      body={
        <>
          <span className="block">
            This action cannot be undone and will permanently remove all location analysis, shot lists,
            and notes.
          </span>
          <span className="mt-4 block">
            Are you sure you want to delete{" "}
            <strong className="font-semibold text-on-surface">{planPendingDelete.plan_name}</strong>?
          </span>
        </>
      }
      confirmLabel="Delete Plan"
      confirmIconName="delete"
      confirmClassName={deleteConfirmButtonClassName}
      isConfirmPending={planActions.isDeletePending}
      errorMessage={planActions.deleteErrorMessage}
      onCancel={planActions.cancelDeletePlan}
      onConfirm={() => {
        void planActions.confirmDeletePlan()
      }}
    />
  )
}
