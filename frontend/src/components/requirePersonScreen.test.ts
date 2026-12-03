import { describe, expect, it } from "vitest"
import {
  personCheckForFailedRequest,
  screenForPersonCheck,
  shouldForgetSelectedPerson,
} from "./requirePersonScreen.ts"

const knownPersonId = "6c9df9b5-47c0-4a0b-aea1-a8c48b801e52"

describe("screenForPersonCheck", () => {
  it("shows the loading skeleton while the server has not answered, never an empty screen", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: knownPersonId,
      personCheck: "checking",
      hasLoadedPerson: false,
    })
    expect(screen).toBe("show_loading")
  })

  it("keeps showing loading when the check says confirmed but the person is not in state yet", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: knownPersonId,
      personCheck: "confirmed",
      hasLoadedPerson: false,
    })
    expect(screen).toBe("show_loading")
  })

  it("shows the page once the person is loaded", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: knownPersonId,
      personCheck: "confirmed",
      hasLoadedPerson: true,
    })
    expect(screen).toBe("show_page")
  })

  it("goes to the home page when no profile was picked, even though the check is still waiting", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: null,
      personCheck: "checking",
      hasLoadedPerson: false,
    })
    expect(screen).toBe("go_to_home_page")
  })

  it("goes to the home page when the server refused the profile", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: knownPersonId,
      personCheck: "rejected",
      hasLoadedPerson: false,
    })
    expect(screen).toBe("go_to_home_page")
  })
})

describe("screenForPersonCheck when the server cannot be reached", () => {
  it("shows the unreachable screen and keeps the profile instead of going home", () => {
    const screen = screenForPersonCheck({
      selectedPersonId: knownPersonId,
      personCheck: "unreachable",
      hasLoadedPerson: false,
    })
    expect(screen).toBe("show_server_unreachable")
  })
})

describe("personCheckForFailedRequest", () => {
  it("rejects the profile when the server says no person has the id (404)", () => {
    expect(personCheckForFailedRequest(404)).toBe("rejected")
  })

  it("rejects the profile when the stored id is not a valid id (422)", () => {
    expect(personCheckForFailedRequest(422)).toBe("rejected")
  })

  it("treats a timeout or dropped connection (no status code) as unreachable", () => {
    expect(personCheckForFailedRequest(null)).toBe("unreachable")
  })

  it("treats a server failure (500, 502, 503) as unreachable", () => {
    expect(personCheckForFailedRequest(500)).toBe("unreachable")
    expect(personCheckForFailedRequest(502)).toBe("unreachable")
    expect(personCheckForFailedRequest(503)).toBe("unreachable")
  })
})

describe("shouldForgetSelectedPerson", () => {
  it("keeps the remembered profile after a timeout, a network error or a server error", () => {
    const checkAfterTimeout = personCheckForFailedRequest(null)
    expect(shouldForgetSelectedPerson(checkAfterTimeout)).toBe(false)
  })

  it("forgets the remembered profile only when the server rejected it", () => {
    expect(shouldForgetSelectedPerson(personCheckForFailedRequest(404))).toBe(true)
    expect(shouldForgetSelectedPerson("confirmed")).toBe(false)
    expect(shouldForgetSelectedPerson("checking")).toBe(false)
  })
})
