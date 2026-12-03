import { describe, expect, it } from "vitest"
import { participantNameOf } from "./participantNames.ts"
import { sortParticipants } from "./participantSortOrder.ts"

const participants = [
  { first_name: "Zoe", last_name: null, display_name: null, created_at: "2026-10-02T09:00:00Z" },
  { first_name: "Adam", last_name: null, display_name: null, created_at: "2026-10-03T09:00:00Z" },
  { first_name: "Maya", last_name: null, display_name: "Bea", created_at: "2026-10-01T09:00:00Z" },
]

function namesOf(sortedParticipants: typeof participants): string[] {
  return sortedParticipants.map(participantNameOf)
}

describe("sortParticipants", () => {
  it("orders A to Z by the shown name", () => {
    expect(namesOf(sortParticipants(participants, "name_ascending"))).toEqual(["Adam", "Bea", "Zoe"])
  })

  it("orders Z to A by the shown name", () => {
    expect(namesOf(sortParticipants(participants, "name_descending"))).toEqual(["Zoe", "Bea", "Adam"])
  })

  it("puts the most recently created contact first", () => {
    expect(namesOf(sortParticipants(participants, "newest_first"))).toEqual(["Adam", "Zoe", "Bea"])
  })

  it("puts the earliest created contact first", () => {
    expect(namesOf(sortParticipants(participants, "oldest_first"))).toEqual(["Bea", "Zoe", "Adam"])
  })

  it("keeps A to Z order between contacts created at the same moment", () => {
    const sameMomentParticipants = participants.map((participant) => ({
      ...participant,
      created_at: "2026-10-01T09:00:00Z",
    }))

    expect(namesOf(sortParticipants(sameMomentParticipants, "newest_first"))).toEqual(["Adam", "Bea", "Zoe"])
  })

  it("leaves the input list in its original order", () => {
    sortParticipants(participants, "oldest_first")

    expect(participants[0].first_name).toBe("Zoe")
  })
})
