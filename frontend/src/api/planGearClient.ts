import { apiClient } from "./apiClient.ts"
import type { NewPlanGear, OwnedGearChoice, PlanGear, PlanGearStatus, PlanGearUsage } from "./planGearTypes.ts"

// One function per plan gear route. The Kit tab calls these and never touches
// Axios. The list leaves out removed items.

export async function listPlanGear(planId: string, signal?: AbortSignal): Promise<PlanGear[]> {
  const response = await apiClient.get<PlanGear[]>(`/plans/${planId}/gear`, { signal })
  return response.data
}

// The items of the person's own gear that can still be added to the plan.
export async function listOwnedGearChoices(planId: string, signal?: AbortSignal): Promise<OwnedGearChoice[]> {
  const response = await apiClient.get<OwnedGearChoice[]>(`/plans/${planId}/gear/owned-choices`, { signal })
  return response.data
}

export async function addPlanGear(planId: string, newPlanGear: NewPlanGear): Promise<PlanGear> {
  const response = await apiClient.post<PlanGear>(`/plans/${planId}/gear`, newPlanGear)
  return response.data
}

// The shots that plan the item, read before a removal so the person can be told
// which shots lose it.
export async function getPlanGearUsage(planId: string, planGearId: string): Promise<PlanGearUsage> {
  const response = await apiClient.get<PlanGearUsage>(`/plans/${planId}/gear/${planGearId}/usage`)
  return response.data
}

// Accept a suggested item, or remove one from the kit list. Removing also
// takes the item off every shot that planned it.
export async function setPlanGearStatus(
  planId: string,
  planGearId: string,
  planGearStatus: PlanGearStatus,
): Promise<PlanGear> {
  const response = await apiClient.post<PlanGear>(`/plans/${planId}/gear/${planGearId}/status`, {
    plan_gear_status: planGearStatus,
  })
  return response.data
}
