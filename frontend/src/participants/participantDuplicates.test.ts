import { describe, expect, it } from "vitest"
import type { Participant } from "../api/participantTypes.ts"
import { buildDraftOf, type ParticipantDraft } from "./participantDraft.ts"
import { findContactWithSameName, idsOfContactsSharingAName } from "./participantDuplicates.ts"

function contactNamed(participantId: string, firstName: string, lastName: string, displayName: string | null = null) {
  return {
    participant_id: participantId,
    first_name: firstName,
    last_name: lastName,
    display_name: displayName,
  } as unknown as Participant
}

function draftNamed(firstName: string, lastName: string, displayName = ""): ParticipantDraft {
  return { ...buildDraftOf(null), firstName, lastName, displayName }
}

const anaSilva = contactNamed("ana", "Ana", "Silva")

describe("findContactWithSameName", () => {
  it("finds a contact with the same name, ignoring capitals and extra spaces", () => {
    expect(findContactWithSameName([anaSilva], draftNamed(" ana ", "SILVA"), null)).toBe(anaSilva)
  })

  it("finds a contact by the display name it shows", () => {
    const nickname = contactNamed("lou", "Louis", "Armstrong", "Satchmo")
    expect(findContactWithSameName([nickname], draftNamed("", "", "satchmo"), null)).toBe(nickname)
  })

  it("finds nothing for a different name", () => {
    expect(findContactWithSameName([anaSilva], draftNamed("Ana", "Costa"), null)).toBeNull()
  })

  it("skips the contact being edited", () => {
    expect(findContactWithSameName([anaSilva], draftNamed("Ana", "Silva"), "ana")).toBeNull()
  })

  it("finds nothing while the draft has no name", () => {
    expect(findContactWithSameName([anaSilva], draftNamed("", ""), null)).toBeNull()
  })
})

describe("idsOfContactsSharingAName", () => {
  it("marks both contacts that share a name, ignoring capitals, accents and extra spaces", () => {
    const first = contactNamed("first", "Maria", "Garcia")
    const second = contactNamed("second", " maria ", "GARCIA")
    const other = contactNamed("other", "Maria", "Lopez")
    expect([...idsOfContactsSharingAName([first, second, other])].sort()).toEqual(["first", "second"])
  })

  it("matches an accented name with its plain spelling", () => {
    const accented = contactNamed("accented", "Zoë", "Ng")
    const plain = contactNamed("plain", "Zoe", "Ng")
    expect([...idsOfContactsSharingAName([accented, plain])].sort()).toEqual(["accented", "plain"])
  })

  it("matches a display name against another contact's real name", () => {
    const nickname = contactNamed("nickname", "Louis", "Armstrong", "Ana Silva")
    expect([...idsOfContactsSharingAName([anaSilva, nickname])].sort()).toEqual(["ana", "nickname"])
  })

  it("marks nobody when every name is different", () => {
    expect(idsOfContactsSharingAName([anaSilva, contactNamed("costa", "Ana", "Costa")]).size).toBe(0)
  })

  it("does not mark a contact against itself", () => {
    expect(idsOfContactsSharingAName([anaSilva]).size).toBe(0)
  })
})
