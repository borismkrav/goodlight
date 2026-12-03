import { describe, expect, it } from "vitest"
import { menuFocusTargetIndex, tabWrapTargetIndex } from "./focusScopeRules.ts"

describe("tabWrapTargetIndex", () => {
  it("wraps from the last control to the first on Tab", () => {
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: 2, isShiftPressed: false })).toBe(0)
  })

  it("wraps from the first control to the last on Shift+Tab", () => {
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: 0, isShiftPressed: true })).toBe(2)
  })

  it("lets the browser move focus when it stays inside the dialog", () => {
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: 1, isShiftPressed: false })).toBeNull()
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: 1, isShiftPressed: true })).toBeNull()
  })

  it("sends focus into the dialog when it is on the dialog itself or outside", () => {
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: -1, isShiftPressed: false })).toBe(0)
    expect(tabWrapTargetIndex({ focusableCount: 3, activeIndex: -1, isShiftPressed: true })).toBe(2)
  })

  it("keeps a dialog with one control on that control", () => {
    expect(tabWrapTargetIndex({ focusableCount: 1, activeIndex: 0, isShiftPressed: false })).toBe(0)
    expect(tabWrapTargetIndex({ focusableCount: 1, activeIndex: 0, isShiftPressed: true })).toBe(0)
  })

  it("does nothing for a dialog with no focusable control", () => {
    expect(tabWrapTargetIndex({ focusableCount: 0, activeIndex: -1, isShiftPressed: false })).toBeNull()
  })
})

describe("menuFocusTargetIndex", () => {
  it("moves down and up one item", () => {
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 1, key: "ArrowDown" })).toBe(2)
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 2, key: "ArrowUp" })).toBe(1)
  })

  it("wraps at both ends", () => {
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 3, key: "ArrowDown" })).toBe(0)
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 0, key: "ArrowUp" })).toBe(3)
  })

  it("jumps to the first and last item with Home and End", () => {
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 2, key: "Home" })).toBe(0)
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 1, key: "End" })).toBe(3)
  })

  it("starts at the first or last item when focus is on the menu itself", () => {
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: -1, key: "ArrowDown" })).toBe(0)
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: -1, key: "ArrowUp" })).toBe(3)
  })

  it("leaves every other key alone", () => {
    expect(menuFocusTargetIndex({ focusableCount: 4, activeIndex: 1, key: "a" })).toBeNull()
    expect(menuFocusTargetIndex({ focusableCount: 0, activeIndex: -1, key: "ArrowDown" })).toBeNull()
  })
})
