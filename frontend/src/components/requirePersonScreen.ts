// Where the profile check stands.
// - "checking": the app asked the server and is waiting.
// - "confirmed": the server knows the person.
// - "rejected": the server said this profile id is not a person.
// - "unreachable": the server did not give an answer about the person (the
//   request timed out, the network is down, or the server failed). Nothing
//   says the profile is gone, so the app keeps it.
export type PersonCheck = "checking" | "confirmed" | "rejected" | "unreachable"

// What `RequirePerson` puts on the screen.
// - "go_to_home_page": there is no usable profile, so the visitor picks one.
// - "show_loading": the server has not answered yet. The screen shows a loading
//   skeleton, never an empty page, because a slow server would otherwise leave
//   the visitor looking at a white window with nothing to say it is working.
// - "show_server_unreachable": the check failed without an answer about the
//   profile. The screen says the server could not be reached and has a Retry
//   button; the remembered profile stays.
// - "show_page": the person is loaded and the page below can draw.
export type RequirePersonScreen =
  | "go_to_home_page"
  | "show_loading"
  | "show_server_unreachable"
  | "show_page"

type RequirePersonScreenInputs = {
  // The profile id this browser remembers, or null when none was picked.
  selectedPersonId: string | null
  personCheck: PersonCheck
  // True once the person from the server is held in state.
  hasLoadedPerson: boolean
}

// The API answers `GET /people/{id}` with 404 when no person has the id, and
// with 422 when the id is not a UUID at all (a damaged browser value). Both
// mean "this id will never work", so forgetting it is right.
const STATUS_CODES_MEANING_PROFILE_IS_GONE: readonly number[] = [404, 422]

// Turns a failed profile request into the check result. Only an answer from
// the server that the id is not a person counts as "rejected". A timeout and a
// dropped connection have no status code (null), and a 5xx means the server
// failed, so none of them says anything about the profile: they are
// "unreachable", and the app keeps the remembered profile. Forgetting it on a
// slow server would send the person back to the profile picker.
export function personCheckForFailedRequest(statusCode: number | null): PersonCheck {
  if (statusCode !== null && STATUS_CODES_MEANING_PROFILE_IS_GONE.includes(statusCode)) {
    return "rejected"
  }
  return "unreachable"
}

// Whether the remembered profile id must be erased. Only a "rejected" check
// erases it; the home page then lists the profiles that exist.
export function shouldForgetSelectedPerson(personCheck: PersonCheck): boolean {
  return personCheck === "rejected"
}

// Decides what `RequirePerson` shows. It is a function of its inputs and
// touches no React, so a test can pin each case: in particular that a pending
// check is "show_loading" and not an empty screen, and that an unreachable
// server is not treated as a missing profile.
export function screenForPersonCheck({
  selectedPersonId,
  personCheck,
  hasLoadedPerson,
}: RequirePersonScreenInputs): RequirePersonScreen {
  if (selectedPersonId === null || personCheck === "rejected") {
    return "go_to_home_page"
  }
  if (personCheck === "unreachable") {
    return "show_server_unreachable"
  }
  if (personCheck === "checking" || !hasLoadedPerson) {
    return "show_loading"
  }
  return "show_page"
}
