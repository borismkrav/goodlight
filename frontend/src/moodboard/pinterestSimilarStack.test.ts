import { describe, expect, it } from "vitest"
import { PINTEREST_QUERY_MAX_LENGTH, type PinterestPin } from "../api/pinterestTypes.ts"
import {
  buildSimilarSearchQuery,
  canOpenAnotherSimilarPanel,
  closeTopSimilarPanelOf,
  MAXIMUM_SIMILAR_PANEL_COUNT,
  openSimilarPanelOn,
} from "./pinterestSimilarStack.ts"

function buildPin(pinId: string, altText = ""): PinterestPin {
  return {
    pin_id: pinId,
    thumbnail_url: `https://i.pinimg.com/474x/${pinId}.jpg`,
    image_url: `https://i.pinimg.com/originals/${pinId}.jpg`,
    pin_url: `https://www.pinterest.com/pin/${pinId}/`,
    alt_text: altText,
    width_px: 100,
    height_px: 100,
  }
}

describe("pinterestSimilarStack", () => {
  it("puts a newly opened panel on top", () => {
    const stack = openSimilarPanelOn(openSimilarPanelOn([], buildPin("1")), buildPin("2"))

    expect(stack.map((pin) => pin.pin_id)).toEqual(["1", "2"])
  })

  it("going back removes only the top panel", () => {
    const stack = closeTopSimilarPanelOf([buildPin("1"), buildPin("2")])

    expect(stack.map((pin) => pin.pin_id)).toEqual(["1"])
  })

  it("going back from the first panel leaves the search", () => {
    expect(closeTopSimilarPanelOf([buildPin("1")])).toEqual([])
  })

  it("does not open an 11th panel", () => {
    let stack: readonly PinterestPin[] = []
    for (let panelNumber = 1; panelNumber <= MAXIMUM_SIMILAR_PANEL_COUNT; panelNumber += 1) {
      stack = openSimilarPanelOn(stack, buildPin(String(panelNumber)))
    }

    expect(canOpenAnotherSimilarPanel(stack)).toBe(false)
    expect(openSimilarPanelOn(stack, buildPin("extra"))).toHaveLength(MAXIMUM_SIMILAR_PANEL_COUNT)
  })

  it("allows the same pin on different levels", () => {
    const stack = openSimilarPanelOn(openSimilarPanelOn([], buildPin("1")), buildPin("1"))

    expect(stack).toHaveLength(2)
  })

  it("uses the pin's description as the search words", () => {
    expect(buildSimilarSearchQuery(buildPin("1", "  a woman \n in   a field "))).toBe("a woman in a field")
  })

  it("gives no words for a pin with no description", () => {
    expect(buildSimilarSearchQuery(buildPin("1", "   "))).toBe("")
  })

  it("cuts a long description at a word boundary within the server's limit", () => {
    const longDescription = "golden ".repeat(30).trim()

    const query = buildSimilarSearchQuery(buildPin("1", longDescription))

    expect(query.length).toBeLessThanOrEqual(PINTEREST_QUERY_MAX_LENGTH)
    expect(query.endsWith("golden")).toBe(true)
  })

  it("cuts a single very long word where the limit falls", () => {
    expect(buildSimilarSearchQuery(buildPin("1", "x".repeat(500)))).toHaveLength(PINTEREST_QUERY_MAX_LENGTH)
  })
})
