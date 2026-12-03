import { describe, expect, it } from "vitest"
import { parseStoredNoteDraft, shouldRestoreStoredDraft } from "./noteDraftStorage.ts"

const draft = { contentJson: { root: { children: [] } }, contentText: "Hide 3, heron at dawn" }

describe("parseStoredNoteDraft", () => {
  it("reads back a draft that was stored, with the revision its words started from", () => {
    const storedDraft = { ...draft, baseContentRevision: 4 }
    expect(parseStoredNoteDraft(JSON.stringify(storedDraft))).toEqual(storedDraft)
  })

  it("reads a copy from an older app version, which has no revision, as revision null", () => {
    expect(parseStoredNoteDraft(JSON.stringify(draft))).toEqual({ ...draft, baseContentRevision: null })
  })

  it("returns null when nothing is stored", () => {
    expect(parseStoredNoteDraft(null)).toBeNull()
  })

  it("returns null for text that is not JSON", () => {
    expect(parseStoredNoteDraft("{not json")).toBeNull()
  })

  it("returns null when the words are missing or not text", () => {
    expect(parseStoredNoteDraft(JSON.stringify({ contentJson: draft.contentJson }))).toBeNull()
    expect(parseStoredNoteDraft(JSON.stringify({ contentJson: draft.contentJson, contentText: 7 }))).toBeNull()
  })

  it("returns null when the editor state has no root, which the server would refuse", () => {
    expect(parseStoredNoteDraft(JSON.stringify({ contentJson: {}, contentText: "x" }))).toBeNull()
    expect(parseStoredNoteDraft(JSON.stringify({ contentJson: null, contentText: "x" }))).toBeNull()
  })
})

describe("shouldRestoreStoredDraft", () => {
  it("restores words the server never stored", () => {
    expect(shouldRestoreStoredDraft({ storedDraft: draft, loadedContentText: "Hide 3" })).toBe(true)
  })

  it("does not restore a leftover copy of words the server already has", () => {
    expect(shouldRestoreStoredDraft({ storedDraft: draft, loadedContentText: draft.contentText })).toBe(false)
  })

  it("restores nothing when there is no stored draft", () => {
    expect(shouldRestoreStoredDraft({ storedDraft: null, loadedContentText: "Hide 3" })).toBe(false)
  })
})
