import { describe, expect, it } from "vitest"
import { isSubmitShortcut } from "./useSubmitFormOnCommandEnter.ts"

const COMMAND_ENTER = {
  key: "Enter",
  metaKey: true,
  ctrlKey: false,
  shiftKey: false,
  altKey: false,
  repeat: false,
  isComposing: false,
}

describe("isSubmitShortcut", () => {
  it("accepts Command+Enter", () => {
    expect(isSubmitShortcut(COMMAND_ENTER)).toBe(true)
  })

  it("accepts Ctrl+Enter", () => {
    expect(isSubmitShortcut({ ...COMMAND_ENTER, metaKey: false, ctrlKey: true })).toBe(true)
  })

  it("rejects a plain Enter, which must keep adding a new line", () => {
    expect(isSubmitShortcut({ ...COMMAND_ENTER, metaKey: false })).toBe(false)
  })

  it("rejects other keys with Command held", () => {
    expect(isSubmitShortcut({ ...COMMAND_ENTER, key: "s" })).toBe(false)
  })

  it("rejects Command+Shift+Enter and Command+Alt+Enter", () => {
    expect(isSubmitShortcut({ ...COMMAND_ENTER, shiftKey: true })).toBe(false)
    expect(isSubmitShortcut({ ...COMMAND_ENTER, altKey: true })).toBe(false)
  })

  it("rejects a held-down key and an Enter that confirms input-method text", () => {
    expect(isSubmitShortcut({ ...COMMAND_ENTER, repeat: true })).toBe(false)
    expect(isSubmitShortcut({ ...COMMAND_ENTER, isComposing: true })).toBe(false)
  })
})
