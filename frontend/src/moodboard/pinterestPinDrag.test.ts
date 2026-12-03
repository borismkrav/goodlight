import { describe, expect, it } from "vitest"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import { PINTEREST_PIN_DRAG_TYPE, isPinDrag, readDroppedPin } from "./pinterestPinDrag.ts"

const pin: PinterestPin = {
  pin_id: "1",
  thumbnail_url: "https://i.pinimg.com/474x/a.jpg",
  image_url: "https://i.pinimg.com/originals/a.jpg",
  pin_url: "https://www.pinterest.com/pin/1/",
  alt_text: "a woman in a field",
  width_px: 471,
  height_px: 836,
}

describe("isPinDrag", () => {
  it("is true only when the drag carries the pin type", () => {
    expect(isPinDrag({ types: ["text/plain", PINTEREST_PIN_DRAG_TYPE] })).toBe(true)
    expect(isPinDrag({ types: ["Files"] })).toBe(false)
  })
})

describe("readDroppedPin", () => {
  it("reads back the pin that was dragged", () => {
    const dataTransfer = { getData: () => JSON.stringify(pin) }

    expect(readDroppedPin(dataTransfer)).toEqual(pin)
  })

  it("returns null for a drop with no pin, broken text, or the wrong shape", () => {
    expect(readDroppedPin({ getData: () => "" })).toBeNull()
    expect(readDroppedPin({ getData: () => "{not json" })).toBeNull()
    expect(readDroppedPin({ getData: () => JSON.stringify({ pin_id: 1 }) })).toBeNull()
  })
})
