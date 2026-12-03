import { describe, expect, it } from "vitest"
import { isPinterestTileSize, pinterestColumnCountFor } from "./pinterestLayout.ts"

describe("pinterestColumnCountFor", () => {
  it("adds columns as the panel gets wider", () => {
    expect(pinterestColumnCountFor(528, "small")).toBe(3)
    expect(pinterestColumnCountFor(800, "small")).toBe(5)
    expect(pinterestColumnCountFor(1168, "small")).toBe(7)
  })

  it("keeps a small tile between the target width and about half as wide again at every panel width", () => {
    for (let gridWidthPx = 440; gridWidthPx <= 1168; gridWidthPx += 8) {
      const columnCount = pinterestColumnCountFor(gridWidthPx, "small")
      const tileWidthPx = (gridWidthPx - (columnCount - 1) * 12) / columnCount
      expect(tileWidthPx).toBeGreaterThanOrEqual(150)
      expect(tileWidthPx).toBeLessThan(235)
    }
  })

  it("gives a bigger size fewer columns in the same panel", () => {
    expect(pinterestColumnCountFor(800, "medium")).toBe(3)
    expect(pinterestColumnCountFor(800, "large")).toBe(2)
    expect(pinterestColumnCountFor(1168, "medium")).toBe(4)
    expect(pinterestColumnCountFor(1168, "large")).toBe(3)
  })

  it("never shows fewer than two small or medium columns, and lets a large picture fill a narrow panel", () => {
    expect(pinterestColumnCountFor(120, "small")).toBe(2)
    expect(pinterestColumnCountFor(300, "medium")).toBe(2)
    expect(pinterestColumnCountFor(400, "large")).toBe(1)
  })
})

describe("isPinterestTileSize", () => {
  it("accepts the three sizes and nothing else", () => {
    expect(isPinterestTileSize("small")).toBe(true)
    expect(isPinterestTileSize("medium")).toBe(true)
    expect(isPinterestTileSize("large")).toBe(true)
    expect(isPinterestTileSize("huge")).toBe(false)
    expect(isPinterestTileSize(null)).toBe(false)
  })
})
