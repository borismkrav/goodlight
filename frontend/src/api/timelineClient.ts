import { apiClient } from "./apiClient.ts"
import type {
  NewTimelineEntry,
  ShootDay,
  Timeline,
  TimelineEntry,
  TimelineEntryUpdate,
  TimelineStatus,
  TimelineTimeChange,
} from "./timelineTypes.ts"

// One function per timeline route. The Shoot Day tab calls these and never
// touches Axios. The timeline leaves out removed blocks.

export async function getTimeline(planId: string, signal?: AbortSignal): Promise<Timeline> {
  const response = await apiClient.get<Timeline>(`/plans/${planId}/timeline`, { signal })
  return response.data
}

export async function addTimelineEntry(planId: string, newEntry: NewTimelineEntry): Promise<TimelineEntry> {
  const response = await apiClient.post<TimelineEntry>(`/plans/${planId}/timeline`, newEntry)
  return response.data
}

export async function updateTimelineEntry(
  planId: string,
  timelineEntryId: string,
  entryUpdate: TimelineEntryUpdate,
): Promise<TimelineEntry> {
  const response = await apiClient.patch<TimelineEntry>(`/plans/${planId}/timeline/${timelineEntryId}`, entryUpdate)
  return response.data
}

// Moves or resizes several blocks in one request. The server applies all of
// them or none, so a ripple or an Undo is never half-done.
export async function setTimelineEntryTimes(
  planId: string,
  timeChanges: TimelineTimeChange[],
): Promise<TimelineEntry[]> {
  const response = await apiClient.put<TimelineEntry[]>(`/plans/${planId}/timeline/times`, {
    changes: timeChanges,
  })
  return response.data
}

// Accept a suggested block, or unschedule one. Unscheduling never deletes the
// shot or setup the block stood for.
export async function setTimelineEntryStatus(
  planId: string,
  timelineEntryId: string,
  timelineStatus: TimelineStatus,
): Promise<TimelineEntry> {
  const response = await apiClient.post<TimelineEntry>(`/plans/${planId}/timeline/${timelineEntryId}/status`, {
    timeline_status: timelineStatus,
  })
  return response.data
}

// Every sun event of the shoot date and the confirmed window. The route answers
// 409 with the reason when the plan has no approved location, date, or time window.
export async function getShootDay(planId: string, signal?: AbortSignal): Promise<ShootDay> {
  const response = await apiClient.get<ShootDay>(`/plans/${planId}/shoot-day`, { signal })
  return response.data
}
