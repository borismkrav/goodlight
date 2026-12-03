import { apiClient } from "./apiClient.ts"
import type { PlanNote, PlanNoteContentUpdate, PlanNoteSummary } from "./planNoteTypes.ts"

// One function per plan note route. The Notes tab calls these and never
// touches Axios.

export async function listPlanNotes(planId: string, signal?: AbortSignal): Promise<PlanNoteSummary[]> {
  const response = await apiClient.get<PlanNoteSummary[]>(`/plans/${planId}/notes`, { signal })
  return response.data
}

export async function getPlanNote(planId: string, planNoteId: string, signal?: AbortSignal): Promise<PlanNote> {
  const response = await apiClient.get<PlanNote>(`/plans/${planId}/notes/${planNoteId}`, { signal })
  return response.data
}

// Adds an empty note and returns it.
export async function createPlanNote(planId: string): Promise<PlanNote> {
  const response = await apiClient.post<PlanNote>(`/plans/${planId}/notes`)
  return response.data
}

// Replaces the whole content of the note. The editor calls it on every autosave.
export async function savePlanNoteContent(
  planId: string,
  planNoteId: string,
  planNoteContentUpdate: PlanNoteContentUpdate,
): Promise<PlanNote> {
  const response = await apiClient.put<PlanNote>(
    `/plans/${planId}/notes/${planNoteId}/content`,
    planNoteContentUpdate,
  )
  return response.data
}

export async function renamePlanNote(planId: string, planNoteId: string, title: string): Promise<PlanNote> {
  const response = await apiClient.patch<PlanNote>(`/plans/${planId}/notes/${planNoteId}/title`, { title })
  return response.data
}

export async function deletePlanNote(planId: string, planNoteId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/notes/${planNoteId}`)
}
