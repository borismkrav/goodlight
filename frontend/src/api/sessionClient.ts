import { apiClient } from "./apiClient.ts"
import type { Session, SessionDetail, SessionListFilter } from "./types.ts"

// One function per session route. Pages call these and never touch Axios. Errors
// arrive as `ApiError` from the response interceptor in `apiClient.ts`.
//
// Every function works on every session of the person, with or without a plan.
// `getSession` and `addSessionMessage` return a `SessionDetail`, whose `plan` is set
// once the session belongs to a plan. The plan's card buttons are in
// `planClient.ts`. The gear card buttons are here, because gear cards belong
// to a session with no plan.

// A message runs the model, and may also collect a plan's shoot schedule, so
// it can take longer than the default timeout in `apiClient.ts`.
const LONG_REQUEST_TIMEOUT_MS = 180_000

// The person's sessions that the filter and the search text keep, newest first.
// `planId` is only sent with the `this_plan` filter, which needs it.
export async function listSessions(
  sessionListFilter: SessionListFilter,
  planId: string | null,
  searchText: string,
  signal?: AbortSignal,
): Promise<Session[]> {
  const response = await apiClient.get<Session[]>("/sessions", {
    params: {
      session_list_filter: sessionListFilter,
      plan_id: sessionListFilter === "this_plan" ? (planId ?? undefined) : undefined,
      search: searchText,
    },
    signal,
  })
  return response.data
}

export async function createSession(signal?: AbortSignal): Promise<Session> {
  const response = await apiClient.post<Session>("/sessions", undefined, { signal })
  return response.data
}

// The Gear page's Add Item button. The session has no plan and already holds the
// question "What gear would you like to add?".
export async function startAddGearSession(signal?: AbortSignal): Promise<Session> {
  const response = await apiClient.post<Session>("/sessions/add-gear", undefined, { signal })
  return response.data
}

export async function getSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  const response = await apiClient.get<SessionDetail>(
    `/sessions/${sessionId}/messages`,
    { signal },
  )
  return response.data
}

export async function addSessionMessage(
  sessionId: string,
  message: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  const response = await apiClient.post<SessionDetail>(
    `/sessions/${sessionId}/messages`,
    { message },
    { signal, timeout: LONG_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

// The path ends in `/name` because each PATCH route changes exactly the field
// its path names.
export async function updateSessionName(
  sessionId: string,
  sessionName: string,
  signal?: AbortSignal,
): Promise<Session> {
  const response = await apiClient.patch<Session>(
    `/sessions/${sessionId}/name`,
    { session_name: sessionName },
    { signal },
  )
  return response.data
}

// Archives a session, or puts an archived session back in the list. The turns stay
// stored either way.
export async function setSessionArchived(
  sessionId: string,
  isArchived: boolean,
  signal?: AbortSignal,
): Promise<Session> {
  const response = await apiClient.post<Session>(
    `/sessions/${sessionId}/archive`,
    { is_archived: isArchived },
    { signal },
  )
  return response.data
}

// Presses Save on a gear card. `quantity` is the count the person set with the
// card's "+" and "-" buttons, at least 1. The reply is the whole session, so the
// card redraws from its new state.
export async function saveGearCard(
  sessionId: string,
  gearProposalId: string,
  quantity: number,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  const response = await apiClient.post<SessionDetail>(
    `/sessions/${sessionId}/gear-proposals/${gearProposalId}/save`,
    { quantity },
    { signal },
  )
  return response.data
}

// Presses Unarchive on a gear card: the archived item is back in the person's
// gear with the count it had before.
export async function unarchiveGearCard(
  sessionId: string,
  gearProposalId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  const response = await apiClient.post<SessionDetail>(
    `/sessions/${sessionId}/gear-proposals/${gearProposalId}/unarchive`,
    undefined,
    { signal },
  )
  return response.data
}
