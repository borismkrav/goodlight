// The profile the visitor picked on the home page. The id lives in
// `localStorage` so a refresh keeps the choice. `apiClient.ts` reads it for
// the `X-Person-Id` header, and `RequirePerson` redirects to `/` when it is
// missing.

const SELECTED_PERSON_STORAGE_KEY = "selectedPersonId"

export function readSelectedPersonId(): string | null {
  return window.localStorage.getItem(SELECTED_PERSON_STORAGE_KEY)
}

export function storeSelectedPersonId(personId: string): void {
  window.localStorage.setItem(SELECTED_PERSON_STORAGE_KEY, personId)
}

export function clearSelectedPersonId(): void {
  window.localStorage.removeItem(SELECTED_PERSON_STORAGE_KEY)
}
