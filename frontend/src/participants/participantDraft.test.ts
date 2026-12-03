import { describe, expect, it } from "vitest"
import type { Participant } from "../api/participantTypes.ts"
import { buildDraftOf, buildEntryRequestOf, hasFirstOrLastName, namesOf } from "./participantDraft.ts"

const storedParticipant: Participant = {
  participant_id: "participant-1",
  owner_person_id: "person-1",
  first_name: "Maya",
  last_name: null,
  display_name: "MJ",
  notes_json: { root: {} },
  notes_text: "Allergic to latex",
  is_archived: false,
  created_at: "2026-10-27T12:00:00Z",
  updated_at: "2026-10-27T12:00:00Z",
  contact_channels: [
    {
      contact_channel_id: "channel-1",
      person_id: null,
      participant_id: "participant-1",
      channel_type: "instagram",
      contact_address: "maya.shoots",
      created_at: "2026-10-27T12:00:00Z",
    },
  ],
  plan_count: 2,
  photo_updated_at: null,
  photo_url: null,
}

describe("buildDraftOf", () => {
  it("starts empty for a new contact", () => {
    const draft = buildDraftOf(null)

    expect(draft.firstName).toBe("")
    expect(draft.contactChannelDrafts).toEqual([])
    expect(draft.notesDraft.contentJson).toBeNull()
  })

  it("turns stored nulls into empty fields and keeps the channels and notes", () => {
    const draft = buildDraftOf(storedParticipant)

    expect(draft.lastName).toBe("")
    expect(draft.displayName).toBe("MJ")
    expect(draft.contactChannelDrafts[0]).toEqual({
      draftKey: "channel-1",
      channelType: "instagram",
      contactAddress: "maya.shoots",
    })
    expect(draft.notesDraft.contentText).toBe("Allergic to latex")
  })
})

describe("hasFirstOrLastName", () => {
  it("accepts either name", () => {
    expect(hasFirstOrLastName({ ...buildDraftOf(null), firstName: "Maya" })).toBe(true)
    expect(hasFirstOrLastName({ ...buildDraftOf(null), lastName: "Lin" })).toBe(true)
  })

  it("refuses spaces and a display name alone", () => {
    expect(hasFirstOrLastName({ ...buildDraftOf(null), firstName: "   ", displayName: "MJ" })).toBe(false)
  })
})

describe("buildEntryRequestOf", () => {
  it("drops channel rows with no address", () => {
    const draft = buildDraftOf(storedParticipant)
    draft.contactChannelDrafts.push({ draftKey: "new-1", channelType: "email", contactAddress: "  " })

    const request = buildEntryRequestOf(draft)

    expect(request.contact_channels).toEqual([{ channel_type: "instagram", contact_address: "maya.shoots" }])
  })

  it("sends notes with no words as no notes", () => {
    const draft = buildDraftOf(storedParticipant)
    draft.notesDraft = { contentJson: { root: { children: [] } }, contentText: "  " }

    const request = buildEntryRequestOf(draft)

    expect(request.notes_json).toBeNull()
    expect(request.notes_text).toBe("")
  })

  it("keeps notes that have words", () => {
    const request = buildEntryRequestOf(buildDraftOf(storedParticipant))

    expect(request.notes_json).toEqual({ root: {} })
    expect(request.notes_text).toBe("Allergic to latex")
  })
})

describe("namesOf", () => {
  it("turns blank and padded fields into null and trimmed names", () => {
    const draft = { ...buildDraftOf(null), firstName: " Maya ", lastName: "  ", displayName: "" }

    expect(namesOf(draft)).toEqual({ first_name: "Maya", last_name: null, display_name: null })
  })
})
