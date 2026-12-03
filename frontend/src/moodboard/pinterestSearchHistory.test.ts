import { describe, expect, it } from "vitest"
import {
  filterHistoryByTypedWords,
  MAXIMUM_SEARCH_HISTORY_COUNT,
  recordSearchInHistory,
  removeSearchFromHistory,
} from "./pinterestSearchHistory.ts"

describe("pinterestSearchHistory", () => {
  it("puts the newest search first", () => {
    expect(recordSearchInHistory(["golden hour"], "studio portrait")).toEqual(["studio portrait", "golden hour"])
  })

  it("moves a repeated search to the top and keeps the spelling just typed", () => {
    expect(recordSearchInHistory(["golden hour", "Sunset", "beach"], "sunset")).toEqual([
      "sunset",
      "golden hour",
      "beach",
    ])
  })

  it("trims the words and ignores empty ones", () => {
    expect(recordSearchInHistory(["beach"], "  fog  ")).toEqual(["fog", "beach"])
    expect(recordSearchInHistory(["beach"], "   ")).toEqual(["beach"])
  })

  it("keeps only the newest twenty searches", () => {
    let history: readonly string[] = []
    for (let searchNumber = 1; searchNumber <= MAXIMUM_SEARCH_HISTORY_COUNT + 5; searchNumber += 1) {
      history = recordSearchInHistory(history, `search ${searchNumber}`)
    }
    expect(history).toHaveLength(MAXIMUM_SEARCH_HISTORY_COUNT)
    expect(history[0]).toBe(`search ${MAXIMUM_SEARCH_HISTORY_COUNT + 5}`)
    expect(history).not.toContain("search 1")
  })

  it("removes an entry regardless of capital letters", () => {
    expect(removeSearchFromHistory(["Sunset", "beach"], "sunset")).toEqual(["beach"])
  })

  it("lists every entry when nothing is typed and the matching ones otherwise", () => {
    const history = ["Golden hour", "studio portrait", "hour glass"]
    expect(filterHistoryByTypedWords(history, "  ")).toEqual(history)
    expect(filterHistoryByTypedWords(history, "HOUR")).toEqual(["Golden hour", "hour glass"])
  })
})
