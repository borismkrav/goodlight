import { describe, expect, it } from "vitest"
import { legalNameShownUnderDisplayNameOf, participantInitialsOf, participantNameOf, sortParticipantsByName } from "./participantNames.ts"

const maya = { first_name: "Maya", last_name: "Lin", display_name: null }

describe("participantNameOf", () => {
  it("joins the first and last name", () => {
    expect(participantNameOf(maya)).toBe("Maya Lin")
  })

  it("shows only the name that is present", () => {
    expect(participantNameOf({ first_name: "Maya", last_name: null, display_name: null })).toBe("Maya")
    expect(participantNameOf({ first_name: null, last_name: "Lin", display_name: null })).toBe("Lin")
  })

  it("prefers the display name", () => {
    expect(participantNameOf({ ...maya, display_name: "MJ" })).toBe("MJ")
  })
})

describe("legalNameShownUnderDisplayNameOf", () => {
  it("returns the real name only when a display name replaces it", () => {
    expect(legalNameShownUnderDisplayNameOf({ ...maya, display_name: "MJ" })).toBe("Maya Lin")
    expect(legalNameShownUnderDisplayNameOf(maya)).toBeNull()
  })
})

describe("participantInitialsOf", () => {
  it("uses the first letter of the first and last name", () => {
    expect(participantInitialsOf(maya)).toBe("ML")
  })

  it("uses one letter for a contact with one name", () => {
    expect(participantInitialsOf({ first_name: "maya", last_name: null, display_name: "MJ" })).toBe("M")
  })

  it("keeps a whole emoji when the name starts with one", () => {
    expect(participantInitialsOf({ first_name: "🎉Party", last_name: "Crew", display_name: null })).toBe("🎉C")
  })

  it("takes the first letter of each Arabic and Japanese name part", () => {
    expect(participantInitialsOf({ first_name: "لا", last_name: "نور", display_name: null })).toBe("لن")
    expect(participantInitialsOf({ first_name: "田中", last_name: "愛子", display_name: null })).toBe("田愛")
  })
})

describe("sortParticipantsByName", () => {
  it("orders by the shown name, ignoring case, without changing the input", () => {
    const participants = [
      { first_name: "zoe", last_name: null, display_name: null },
      { first_name: "Adam", last_name: null, display_name: null },
      { first_name: "Maya", last_name: null, display_name: "Bea" },
    ]

    const sortedParticipants = sortParticipantsByName(participants)

    expect(sortedParticipants.map(participantNameOf)).toEqual(["Adam", "Bea", "zoe"])
    expect(participants[0].first_name).toBe("zoe")
  })
})
