import { apiClient } from "./apiClient.ts"
import type {
  ContactChannel,
  ContactChannelEntryRequest,
  CreatePersonRequest,
  Person,
  UpdatePersonAgentRequest,
  UpdatePersonFontPreferenceRequest,
  UpdatePersonUnitsRequest,
  UpdatePersonRequest,
  UpdatePersonThemeColorsRequest,
  UpdatePersonThemePreferenceRequest,
} from "./types.ts"

// One function per people route. The home page lists people to choose
// between its profile picker and its create-profile card, onboarding creates
// the person at its last step, the route guard reads the chosen person to
// confirm the stored id still exists, the settings page saves the profile,
// the color theme, the theme colors and the font, uploads or removes the photo, and lists,
// adds, edits, and deletes the person's contact channels, and the Agent
// settings page saves the session personality and the agent name. Errors arrive
// as `ApiError` from the response interceptor in `apiClient.ts`. The photo
// itself is never fetched here: avatars load `person.photo_url` in an `<img>`
// tag.

export async function listPeople(signal?: AbortSignal): Promise<Person[]> {
  const response = await apiClient.get<Person[]>("/people", { signal })
  return response.data
}

export async function getPerson(personId: string, signal?: AbortSignal): Promise<Person> {
  const response = await apiClient.get<Person>(`/people/${personId}`, { signal })
  return response.data
}

export async function createPerson(
  request: CreatePersonRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.post<Person>("/people", request, { signal })
  return response.data
}

export async function updatePerson(
  personId: string,
  request: UpdatePersonRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}`, request, { signal })
  return response.data
}

export async function updatePersonAgent(
  personId: string,
  request: UpdatePersonAgentRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}/agent`, request, { signal })
  return response.data
}

export async function updatePersonThemePreference(
  personId: string,
  request: UpdatePersonThemePreferenceRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}/theme-preference`, request, { signal })
  return response.data
}

export async function updatePersonFontPreference(
  personId: string,
  request: UpdatePersonFontPreferenceRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}/font-preference`, request, { signal })
  return response.data
}

export async function updatePersonUnits(
  personId: string,
  request: UpdatePersonUnitsRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}/units`, request, { signal })
  return response.data
}

export async function updatePersonThemeColors(
  personId: string,
  request: UpdatePersonThemeColorsRequest,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.put<Person>(`/people/${personId}/theme-colors`, request, { signal })
  return response.data
}

// Sends the picked file as `multipart/form-data` in the field `photo`.
// `putForm` sets that content type, which replaces the shared JSON one;
// with the JSON type Axios would turn the file into JSON text.
export async function uploadPersonPhoto(
  personId: string,
  photoFile: File,
  signal?: AbortSignal,
): Promise<Person> {
  const response = await apiClient.putForm<Person>(`/people/${personId}/photo`, { photo: photoFile }, { signal })
  return response.data
}

export async function removePersonPhoto(personId: string, signal?: AbortSignal): Promise<Person> {
  const response = await apiClient.delete<Person>(`/people/${personId}/photo`, { signal })
  return response.data
}

export async function listContactChannels(personId: string, signal?: AbortSignal): Promise<ContactChannel[]> {
  const response = await apiClient.get<ContactChannel[]>(`/people/${personId}/contact-channels`, { signal })
  return response.data
}

export async function addContactChannel(
  personId: string,
  request: ContactChannelEntryRequest,
  signal?: AbortSignal,
): Promise<ContactChannel> {
  const response = await apiClient.post<ContactChannel>(`/people/${personId}/contact-channels`, request, { signal })
  return response.data
}

export async function updateContactChannel(
  personId: string,
  contactChannelId: string,
  request: ContactChannelEntryRequest,
  signal?: AbortSignal,
): Promise<ContactChannel> {
  const response = await apiClient.put<ContactChannel>(
    `/people/${personId}/contact-channels/${contactChannelId}`,
    request,
    { signal },
  )
  return response.data
}

export async function deleteContactChannel(
  personId: string,
  contactChannelId: string,
  signal?: AbortSignal,
): Promise<void> {
  await apiClient.delete(`/people/${personId}/contact-channels/${contactChannelId}`, { signal })
}
