import { describe, expect, it } from "vitest"
import {
  describeWhyNothingCanBeAdded,
  isDraftBlank,
  isDraftComplete,
  type PlanParticipantDraft,
} from "./planParticipantDrafts.ts"

function draftOf(participantId: string, role: string): PlanParticipantDraft {
  return { draftId: `${participantId}-${role}`, participantId, role }
}

function nameOfParticipant(participantId: string): string {
  return `Contact ${participantId}`
}

describe("isDraftBlank", () => {
  it("is true for a row with no contact and only spaces as the role", () => {
    expect(isDraftBlank(draftOf("", "  "))).toBe(true)
  })

  it("is false once a contact or a role is given", () => {
    expect(isDraftBlank(draftOf("a", ""))).toBe(false)
    expect(isDraftBlank(draftOf("", "Model"))).toBe(false)
  })
})

describe("isDraftComplete", () => {
  it("needs both a contact and a role that is not only spaces", () => {
    expect(isDraftComplete(draftOf("a", "Model"))).toBe(true)
    expect(isDraftComplete(draftOf("a", "  "))).toBe(false)
    expect(isDraftComplete(draftOf("", "Model"))).toBe(false)
  })
})

describe("describeWhyNothingCanBeAdded", () => {
  it("is null when one row is complete, even beside a half-filled row", () => {
    expect(describeWhyNothingCanBeAdded([draftOf("a", "Model"), draftOf("b", "")], nameOfParticipant)).toBeNull()
  })

  it("asks for something to be filled in when every row is blank", () => {
    expect(describeWhyNothingCanBeAdded([draftOf("", ""), draftOf("", "")], nameOfParticipant)).toBe(
      "Choose a contact and a role for at least one person.",
    )
  })

  it("names the contact that has no role", () => {
    expect(describeWhyNothingCanBeAdded([draftOf("", ""), draftOf("b", " ")], nameOfParticipant)).toBe(
      "Choose a role for Contact b.",
    )
  })

  it("names the role that has no contact", () => {
    expect(describeWhyNothingCanBeAdded([draftOf("", " Client ")], nameOfParticipant)).toBe(
      'Choose a contact for the role "Client".',
    )
  })
})
