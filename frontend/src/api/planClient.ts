import { apiClient } from "./apiClient.ts"
import type {
  AddressSuggestion,
  Session,
  SessionDetail,
  PhotoDisplayMode,
  Plan,
  PlanListItem,
  SameDayPlan,
  PlanDescriptionUpdate,
  ShootScheduleEdit,
  ShootScheduleLocationEntry,
  SunChart,
  WeatherChart,
} from "./types.ts"

// One function per plan route. Pages call these and never touch Axios. Errors
// arrive as `ApiError` from the response interceptor in `apiClient.ts`. Every
// plan action that writes into a session names the `sessionId`, because a plan has
// one or more sessions, and returns that session as a `SessionDetail`. Reading a session
// and sending it a message are in `sessionClient.ts`, for every session with or
// without a plan.

// Calls that run the model or the location search can take longer than the
// default timeout in `apiClient.ts`.
const LONG_REQUEST_TIMEOUT_MS = 180_000

async function postSession(
  url: string,
  body?: object,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  const response = await apiClient.post<SessionDetail>(url, body, {
    signal,
    timeout: LONG_REQUEST_TIMEOUT_MS,
  })
  return response.data
}

export function createPlan(userRequest: string, signal?: AbortSignal): Promise<SessionDetail> {
  return postSession("/plans", { user_request: userRequest }, signal)
}

// Every plan of the person. Only `planListStore.ts` calls this, so the left nav
// and the plans page share one download of the list.
export async function listPlans(): Promise<PlanListItem[]> {
  const response = await apiClient.get<PlanListItem[]>("/plans")
  return response.data
}

// The person's other confirmed shoots on this plan's shoot day, for the warning
// that a day is already booked. An empty list means the day is free, or the plan
// has no date yet.
export async function listSameDayPlans(planId: string, signal?: AbortSignal): Promise<SameDayPlan[]> {
  const response = await apiClient.get<SameDayPlan[]>(`/plans/${planId}/same-day-plans`, { signal })
  return response.data
}

export async function updatePlanName(
  planId: string,
  planName: string,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.patch<Plan>(
    `/plans/${planId}`,
    { plan_name: planName },
    { signal },
  )
  return response.data
}

// Saves a change of the subject, the date, or the time. The server adds a new
// confirmed schedule version, keeps the approved location, and returns the plan
// with that version as its current one. A 409 carries the reason, such as a date
// that has already passed.
export async function editShootSchedule(
  planId: string,
  shootScheduleEdit: ShootScheduleEdit,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.patch<Plan>(
    `/plans/${planId}/shoot-schedule`,
    shootScheduleEdit,
    { signal },
  )
  return response.data
}

// Makes an address the person picked in the Enter Location box the plan's
// approved location, with no scouting. The server stores the address, saves a
// new confirmed schedule version for it, and returns the plan. A 409 carries the
// reason, such as a location search that is still running.
export async function enterShootLocation(
  planId: string,
  addressSuggestion: AddressSuggestion,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.post<Plan>(
    `/plans/${planId}/entered-location`,
    addressSuggestion,
    { signal },
  )
  return response.data
}

export async function setPlanArchived(
  planId: string,
  isArchived: boolean,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.post<Plan>(
    `/plans/${planId}/archive`,
    { is_archived: isArchived },
    { signal },
  )
  return response.data
}

export async function setPlanPhotoDisplayMode(
  planId: string,
  photoDisplayMode: PhotoDisplayMode,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.put<Plan>(
    `/plans/${planId}/photo-display-mode`,
    { photo_display_mode: photoDisplayMode },
    { signal },
  )
  return response.data
}

// Sends the picked file as `multipart/form-data` in the field `image`. `putForm`
// sets that content type, which replaces the shared JSON one; with the JSON type
// Axios would turn the file into JSON text. The server also switches the plan's
// hero to the custom picture, and a second upload replaces the first.
export async function uploadPlanCustomImage(planId: string, imageFile: File, signal?: AbortSignal): Promise<Plan> {
  const response = await apiClient.putForm<Plan>(`/plans/${planId}/custom-image`, { image: imageFile }, { signal })
  return response.data
}

export async function setPlanRippleShots(
  planId: string,
  rippleShots: boolean,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.put<Plan>(`/plans/${planId}/ripple-shots`, { ripple_shots: rippleShots }, { signal })
  return response.data
}

// Stores the plan's description, always the whole text. The server removes the
// description when `description_text` is blank, and returns the stored plan.
export async function setPlanDescription(
  planId: string,
  planDescriptionUpdate: PlanDescriptionUpdate,
  signal?: AbortSignal,
): Promise<Plan> {
  const response = await apiClient.put<Plan>(`/plans/${planId}/description`, planDescriptionUpdate, { signal })
  return response.data
}

export async function deletePlan(planId: string, signal?: AbortSignal): Promise<void> {
  await apiClient.delete(`/plans/${planId}`, { signal })
}

export async function getPlan(planId: string, signal?: AbortSignal): Promise<Plan> {
  const response = await apiClient.get<Plan>(`/plans/${planId}`, { signal })
  return response.data
}

function sessionUrl(planId: string, sessionId: string): string {
  return `/plans/${planId}/sessions/${sessionId}`
}

// Opens a new session on the plan. Without a name the server calls it "New Session".
// The session has no turns yet, so this returns the session row and not a
// `SessionDetail`.
export async function createPlanSession(
  planId: string,
  sessionName?: string,
  signal?: AbortSignal,
): Promise<Session> {
  const response = await apiClient.post<Session>(
    `/plans/${planId}/sessions`,
    { session_name: sessionName },
    { signal },
  )
  return response.data
}

export function confirmShootSchedule(
  planId: string,
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/confirm-shoot-schedule`,
    undefined,
    signal,
  )
}

// Builds the location cards in a session. `userRequest` is the user's words for
// the search, sent by the session's "Scout in a new session" button. Without it the
// search uses the schedule alone.
export function buildLocationOptions(
  planId: string,
  sessionId: string,
  userRequest?: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/build-location-options`,
    userRequest === undefined ? undefined : { user_request: userRequest },
    signal,
  )
}

export function retryLocationOptions(
  planId: string,
  sessionId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/location-options/retry`,
    undefined,
    signal,
  )
}

export function approveLocationOption(
  planId: string,
  sessionId: string,
  locationOptionId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/location-options/${locationOptionId}/approve`,
    undefined,
    signal,
  )
}

export function rejectLocationOption(
  planId: string,
  sessionId: string,
  locationOptionId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/location-options/${locationOptionId}/reject`,
    undefined,
    signal,
  )
}

// Makes the schedule version Claude proposed the plan's confirmed schedule.
// Only this call changes the plan's schedule. The last approval wins.
export function approveShootScheduleProposal(
  planId: string,
  sessionId: string,
  proposedShootScheduleId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/shoot-schedule-proposals/${proposedShootScheduleId}/approve`,
    undefined,
    signal,
  )
}

// The plan's current pairing and every earlier pairing of a confirmed
// schedule, newest first.
export async function listShootScheduleLocations(
  planId: string,
  signal?: AbortSignal,
): Promise<ShootScheduleLocationEntry[]> {
  const response = await apiClient.get<ShootScheduleLocationEntry[]>(
    `/plans/${planId}/shoot-schedule-locations`,
    { signal },
  )
  return response.data
}

// Brings an earlier schedule and its location back as the current ones.
export function restoreShootScheduleLocation(
  planId: string,
  sessionId: string,
  shootScheduleLocationId: string,
  signal?: AbortSignal,
): Promise<SessionDetail> {
  return postSession(
    `${sessionUrl(planId, sessionId)}/shoot-schedule-locations/${shootScheduleLocationId}/restore`,
    undefined,
    signal,
  )
}

// The sun's path around the shoot window for the plan's approved location.
// Answers 409 until the plan has an approved location and a full time window.
export async function getSunChart(planId: string, signal?: AbortSignal): Promise<SunChart> {
  const response = await apiClient.get<SunChart>(`/plans/${planId}/sun-chart`, { signal })
  return response.data
}

// The forecast around the shoot window for the plan's approved location.
// Answers 409 until the plan has an approved location and a full time window,
// and also while the shoot is further away than the forecast reaches. That
// second 409 carries `available_on`, the date the forecast opens.
export async function getWeatherChart(planId: string, signal?: AbortSignal): Promise<WeatherChart> {
  const response = await apiClient.get<WeatherChart>(`/plans/${planId}/weather-chart`, { signal })
  return response.data
}
