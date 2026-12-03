import { apiClient } from "./apiClient.ts"
import type { AddedPlanParticipant, AddPlanParticipantsRequest, PlanParticipant } from "./participantTypes.ts"

// One function per plan participant route. The People tab, the tab's count
// chip, and the print page call these and never touch Axios.

// The plan's people in the order they were added, archived contacts included.
export async function listPlanParticipants(planId: string, signal?: AbortSignal): Promise<PlanParticipant[]> {
  const response = await apiClient.get<PlanParticipant[]>(`/plans/${planId}/participants`, { signal })
  return response.data
}

// Puts several of the person's contacts on the plan in one request. The API
// answers 409 with a sentence, and adds nobody, when any contact is archived or
// already on the plan.
export async function addPlanParticipants(
  planId: string,
  addPlanParticipantsRequest: AddPlanParticipantsRequest,
): Promise<AddedPlanParticipant[]> {
  const response = await apiClient.post<AddedPlanParticipant[]>(
    `/plans/${planId}/participants`,
    addPlanParticipantsRequest,
  )
  return response.data
}

export async function changePlanParticipantRole(
  planId: string,
  planParticipantId: string,
  planRole: string,
): Promise<PlanParticipant> {
  const response = await apiClient.patch<PlanParticipant>(
    `/plans/${planId}/participants/${planParticipantId}/role`,
    { plan_role: planRole },
  )
  return response.data
}

// Takes the person off the plan. The contact stays in the contact list.
export async function removePlanParticipant(planId: string, planParticipantId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/participants/${planParticipantId}`)
}
