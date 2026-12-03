import { describe, expect, it } from "vitest"
import { folderDragId, parseMoodboardDragId, referenceDragId } from "./moodboardDragIds.ts"

describe("moodboard drag ids", () => {
  it("reads back a picture id", () => {
    expect(parseMoodboardDragId(referenceDragId("abc"))).toEqual({ kind: "reference", planReferenceId: "abc" })
  })

  it("reads back a folder id and the unsorted pictures", () => {
    expect(parseMoodboardDragId(folderDragId("abc"))).toEqual({ kind: "folder", planReferenceFolderId: "abc" })
    expect(parseMoodboardDragId(folderDragId(null))).toEqual({ kind: "folder", planReferenceFolderId: null })
  })

  it("returns null for an id it did not make", () => {
    expect(parseMoodboardDragId("abc")).toBeNull()
    expect(parseMoodboardDragId("shot:abc")).toBeNull()
  })
})
