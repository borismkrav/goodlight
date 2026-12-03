import { describe, expect, it } from "vitest"
import { masonryColumnCountFor } from "./moodboardLayout.ts"

describe("masonryColumnCountFor", () => {
  it("uses more columns as the board gets wider", () => {
    expect(masonryColumnCountFor(360)).toBe(3)
    expect(masonryColumnCountFor(600)).toBe(4)
    expect(masonryColumnCountFor(900)).toBe(5)
    expect(masonryColumnCountFor(1400)).toBe(6)
  })

  it("starts a new column count exactly at the limit", () => {
    expect(masonryColumnCountFor(519)).toBe(3)
    expect(masonryColumnCountFor(520)).toBe(4)
  })
})
