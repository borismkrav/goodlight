import { useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { deletePlan, setPlanArchived } from "../api/planClient.ts"
import type { Plan, PlanListItem } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { notifyPlanListChanged } from "../planListChanges.ts"

type PlanActionsOptions = {
  // Called with the stored plan after it is archived or restored.
  onPlanUpdated?: (updatedPlan: Plan) => void
  // Called with the plan's id after the server deletes it.
  onPlanDeleted: (deletedPlanId: string) => void
}

// The archive, restore, delete, and export actions for plans. The plans page,
// the left nav, and the plan page all offer them, so the requests, the pending
// flags, and the error messages live here once. After each success every plan
// list reloads through `notifyPlanListChanged`, so a change made in one place
// shows in the other. The session panel is told as well: an archived plan's sessions
// become read-only, and a deleted plan's open session closes. Export only opens
// and closes `PlanExportDialog`, which runs the export itself.
export function usePlanActions({ onPlanUpdated, onPlanDeleted }: PlanActionsOptions) {
  const { showUpdatedPlan, forgetPlan } = useSessionPanel()
  const [archivingPlanId, setArchivingPlanId] = useState<string | null>(null)
  const [archiveErrorMessage, setArchiveErrorMessage] = useState<string | null>(null)
  const [planPendingDelete, setPlanPendingDelete] = useState<PlanListItem | null>(null)
  const [isDeletePending, setIsDeletePending] = useState(false)
  const [deleteErrorMessage, setDeleteErrorMessage] = useState<string | null>(null)
  const [planPendingExport, setPlanPendingExport] = useState<PlanListItem | null>(null)

  async function archivePlan(plan: PlanListItem) {
    if (archivingPlanId !== null) {
      return
    }
    setArchivingPlanId(plan.plan_id)
    setArchiveErrorMessage(null)
    try {
      const updatedPlan = await setPlanArchived(plan.plan_id, !plan.is_archived)
      showUpdatedPlan(updatedPlan)
      onPlanUpdated?.(updatedPlan)
      notifyPlanListChanged()
    } catch (error: unknown) {
      if (isRequestCancelled(error)) {
        return
      }
      setArchiveErrorMessage(errorText(error, "The plan could not be archived."))
    } finally {
      setArchivingPlanId(null)
    }
  }

  function askToDeletePlan(plan: PlanListItem) {
    setDeleteErrorMessage(null)
    setPlanPendingDelete(plan)
  }

  function cancelDeletePlan() {
    if (isDeletePending) {
      return
    }
    setPlanPendingDelete(null)
    setDeleteErrorMessage(null)
  }

  async function confirmDeletePlan() {
    if (planPendingDelete === null || isDeletePending) {
      return
    }
    const planId = planPendingDelete.plan_id
    setIsDeletePending(true)
    setDeleteErrorMessage(null)
    try {
      await deletePlan(planId)
      forgetPlan(planId)
      onPlanDeleted(planId)
      setPlanPendingDelete((currentPlan) => (currentPlan?.plan_id === planId ? null : currentPlan))
      notifyPlanListChanged()
    } catch (error: unknown) {
      if (isRequestCancelled(error)) {
        return
      }
      setDeleteErrorMessage(errorText(error, "The plan could not be deleted."))
    } finally {
      setIsDeletePending(false)
    }
  }

  function askToExportPlan(plan: PlanListItem) {
    setPlanPendingExport(plan)
  }

  function closeExportDialog() {
    setPlanPendingExport(null)
  }

  return {
    archivingPlanId,
    archiveErrorMessage,
    planPendingDelete,
    isDeletePending,
    deleteErrorMessage,
    planPendingExport,
    archivePlan,
    askToDeletePlan,
    cancelDeletePlan,
    confirmDeletePlan,
    askToExportPlan,
    closeExportDialog,
  }
}

export type PlanActions = ReturnType<typeof usePlanActions>
