import { describe, expect, it } from "vitest"
import type { PlanReference } from "../api/planReferenceTypes.ts"
import {
  addTypedTag,
  buildBulkTagChange,
  cleanTypedTag,
  commonTagsOf,
  countTagsOfReferences,
  filterReferencesByTags,
  filterTagSuggestions,
  keepSelectedTagsInUse,
  toggleSelectedTag,
} from "./moodboardTags.ts"

function buildReference(planReferenceId: string, tags: string[]): PlanReference {
  return {
    plan_reference_id: planReferenceId,
    plan_id: "plan-1",
    plan_reference_folder_id: null,
    caption: "",
    tags,
    original_file_name: "",
    source_url: "",
    image_width_px: 400,
    image_height_px: 300,
    sort_position: 1,
    image_stored_at: "2026-10-20T00:00:00Z",
    created_at: "2026-10-20T00:00:00Z",
    updated_at: "2026-10-20T00:00:00Z",
    image_url: "/image",
  }
}

describe("cleanTypedTag", () => {
  it("trims, lowercases, drops a leading hash, and collapses spaces", () => {
    expect(cleanTypedTag("  #Golden   Hour ")).toBe("golden hour")
  })

  it("returns an empty string when only a hash is typed", () => {
    expect(cleanTypedTag(" # ")).toBe("")
  })
})

describe("addTypedTag", () => {
  it("adds a cleaned tag at the end", () => {
    expect(addTypedTag(["pose"], "#Rim Light")).toEqual({ kind: "added", tags: ["pose", "rim light"] })
  })

  it("ignores empty text and a repeat", () => {
    expect(addTypedTag(["pose"], "  ")).toEqual({ kind: "ignored", tags: ["pose"] })
    expect(addTypedTag(["pose"], "POSE")).toEqual({ kind: "ignored", tags: ["pose"] })
  })

  it("refuses a tag that is too long", () => {
    const result = addTypedTag([], "x".repeat(25))
    expect(result.kind).toBe("refused")
  })

  it("refuses a ninth tag", () => {
    const eightTags = ["a", "b", "c", "d", "e", "f", "g", "h"]
    expect(addTypedTag(eightTags, "i").kind).toBe("refused")
  })
})

describe("filterTagSuggestions", () => {
  const boardTags = ["pose", "golden hour", "color", "gold leaf"]

  it("offers every board tag the picture does not carry when nothing is typed", () => {
    expect(filterTagSuggestions(boardTags, ["pose"], "")).toEqual(["golden hour", "color", "gold leaf"])
  })

  it("keeps the tags that contain the cleaned typed text, in board order", () => {
    expect(filterTagSuggestions(boardTags, [], " #GOLD ")).toEqual(["golden hour", "gold leaf"])
    expect(filterTagSuggestions(boardTags, [], "lor")).toEqual(["color"])
  })

  it("offers nothing when no board tag matches", () => {
    expect(filterTagSuggestions(boardTags, [], "zebra")).toEqual([])
  })
})

describe("commonTagsOf", () => {
  it("lists the tags every picture has, in the first picture's order", () => {
    const references = [buildReference("a", ["pose", "sunset", "color"]), buildReference("b", ["color", "pose"])]
    expect(commonTagsOf(references)).toEqual(["pose", "color"])
  })

  it("is empty for no pictures", () => {
    expect(commonTagsOf([])).toEqual([])
  })
})

describe("buildBulkTagChange", () => {
  const references = [buildReference("a", ["pose"]), buildReference("b", ["pose", "sunset"]), buildReference("c", ["pose"])]

  it("adds a new tag to the pictures that lack it and leaves the other tags", () => {
    const tagChange = buildBulkTagChange(references, ["pose"], ["pose", "sunset"])
    expect(tagChange.updates).toEqual([
      { planReferenceId: "a", tags: ["pose", "sunset"] },
      { planReferenceId: "c", tags: ["pose", "sunset"] },
    ])
    expect(tagChange.skippedCount).toBe(0)
  })

  it("removes a tag from every picture that has it", () => {
    const tagChange = buildBulkTagChange(references, ["pose"], [])
    expect(tagChange.updates).toEqual([
      { planReferenceId: "a", tags: [] },
      { planReferenceId: "b", tags: ["sunset"] },
      { planReferenceId: "c", tags: [] },
    ])
  })

  it("skips a picture that would get a ninth tag", () => {
    const fullReference = buildReference("full", ["a", "b", "c", "d", "e", "f", "g", "h"])
    const tagChange = buildBulkTagChange([fullReference, buildReference("room", [])], [], ["new"])
    expect(tagChange.updates).toEqual([{ planReferenceId: "room", tags: ["new"] }])
    expect(tagChange.skippedCount).toBe(1)
  })
})

describe("countTagsOfReferences", () => {
  it("lists the most used tag first and sorts equal counts alphabetically", () => {
    const tagCounts = countTagsOfReferences([
      buildReference("a", ["sunset", "pose"]),
      buildReference("b", ["pose", "color"]),
      buildReference("c", ["pose"]),
    ])
    expect(tagCounts).toEqual([
      { tag: "pose", pictureCount: 3 },
      { tag: "color", pictureCount: 1 },
      { tag: "sunset", pictureCount: 1 },
    ])
  })
})

describe("filterReferencesByTags", () => {
  const references = [
    buildReference("a", ["pose", "sunset"]),
    buildReference("b", ["pose"]),
    buildReference("c", []),
  ]

  it("keeps every picture when no tag is selected", () => {
    expect(filterReferencesByTags(references, [])).toBe(references)
  })

  it("keeps only the pictures that carry every selected tag", () => {
    const keptIds = filterReferencesByTags(references, ["pose", "sunset"]).map((r) => r.plan_reference_id)
    expect(keptIds).toEqual(["a"])
  })
})

describe("toggleSelectedTag and keepSelectedTagsInUse", () => {
  it("selects and then deselects a tag", () => {
    expect(toggleSelectedTag([], "pose")).toEqual(["pose"])
    expect(toggleSelectedTag(["pose"], "pose")).toEqual([])
  })

  it("drops a selected tag that no picture carries any more", () => {
    const references = [buildReference("a", ["pose"])]
    expect(keepSelectedTagsInUse(["pose", "sunset"], references)).toEqual(["pose"])
  })
})
