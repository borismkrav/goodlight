import { listPlanGear, addPlanGear, getPlanGearUsage, setPlanGearStatus } from "../api/planGearClient.ts"
import type { NewPlanGear, PlanGearStatus } from "../api/planGearTypes.ts"
import { useLoadedPlanContent, usePlanContentChange } from "../planContentChanges.ts"

const LOAD_FAILURE_MESSAGE = "The kit list could not be loaded."

// The kit list of one plan, loaded again whenever Claude or the page changes
// it. Null while it loads. `loadErrorMessage` is set when the list could not be
// read, and `actionErrorMessage` when an add or a status change failed.
export function usePlanGear(planId: string) {
  const { content: planGear, loadErrorMessage } = useLoadedPlanContent(planId, "gear", listPlanGear, LOAD_FAILURE_MESSAGE)
  const { actionErrorMessage, runChange } = usePlanContentChange(planId, "gear")

  function addItem(newPlanGear: NewPlanGear): Promise<boolean> {
    return runChange(() => addPlanGear(planId, newPlanGear), "The item could not be added.")
  }

  function changeItemStatus(planGearId: string, planGearStatus: PlanGearStatus): Promise<boolean> {
    return runChange(
      () => setPlanGearStatus(planId, planGearId, planGearStatus),
      "The item could not be changed.",
    )
  }

  // The number of shots that plan the item, or null when it could not be read,
  // so the Kit tab can still ask for confirmation and word it without a number.
  async function readShotCountOf(planGearId: string): Promise<number | null> {
    try {
      const planGearUsage = await getPlanGearUsage(planId, planGearId)
      return planGearUsage.shot_count
    } catch {
      return null
    }
  }

  return { planGear, loadErrorMessage, actionErrorMessage, addItem, changeItemStatus, readShotCountOf }
}

// The number the Kit tab's chip shows: the items on the kit list, not the
// suggestions still waiting for an answer. Null while it loads, so the chip is
// not drawn with a wrong number.
export function useAcceptedPlanGearCount(planId: string): number | null {
  const { content: planGear } = useLoadedPlanContent(planId, "gear", listPlanGear, LOAD_FAILURE_MESSAGE)
  if (planGear === null) {
    return null
  }
  return planGear.filter((item) => item.plan_gear_status === "accepted").length
}
