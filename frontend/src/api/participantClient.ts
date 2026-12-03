import { apiClient } from "./apiClient.ts"
import type { Participant, ParticipantEntryRequest } from "./participantTypes.ts"

// One function per contact route. The Contacts page and the People tab call
// these and never touch Axios. Every route is scoped to the person in
// `X-Person-Id`, which `apiClient` adds, so a person only ever sees their own
// contacts.

// Every contact of the person, archived ones included, oldest first.
export async function listParticipants(signal?: AbortSignal): Promise<Participant[]> {
  const response = await apiClient.get<Participant[]>("/participants", { signal })
  return response.data
}

export async function createParticipant(participantEntry: ParticipantEntryRequest): Promise<Participant> {
  const response = await apiClient.post<Participant>("/participants", participantEntry)
  return response.data
}

// Replaces the contact's names, notes, and list of channels.
export async function updateParticipant(
  participantId: string,
  participantEntry: ParticipantEntryRequest,
): Promise<Participant> {
  const response = await apiClient.put<Participant>(`/participants/${participantId}`, participantEntry)
  return response.data
}

export async function setParticipantArchived(participantId: string, isArchived: boolean): Promise<Participant> {
  const response = await apiClient.put<Participant>(`/participants/${participantId}/archived`, {
    is_archived: isArchived,
  })
  return response.data
}

// Sends the picked file as `multipart/form-data` in the field `photo`.
// `putForm` sets that content type, which replaces the shared JSON one; with
// the JSON type Axios would turn the file into JSON text. The contact that
// comes back carries the new `photo_url`.
export async function uploadParticipantPhoto(participantId: string, photoFile: File): Promise<Participant> {
  const response = await apiClient.putForm<Participant>(`/participants/${participantId}/photo`, { photo: photoFile })
  return response.data
}

// Removing a photo the contact does not have succeeds, because the contact ends
// up in the state that was asked for.
export async function removeParticipantPhoto(participantId: string): Promise<Participant> {
  const response = await apiClient.delete<Participant>(`/participants/${participantId}/photo`)
  return response.data
}

// Deletes the contact, and with it the person's place on every plan.
export async function deleteParticipant(participantId: string): Promise<void> {
  await apiClient.delete(`/participants/${participantId}`)
}
