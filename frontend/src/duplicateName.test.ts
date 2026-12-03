import { describe, expect, it } from "vitest"
import { buildNameTakenMessage, isNameTaken } from "./duplicateName.ts"

describe("isNameTaken", () => {
  it("ignores letter case, outer spaces and accent encoding", () => {
    expect(isNameTaken(["Poses"], "  poses ")).toBe(true)
    expect(isNameTaken(["Café"], "Café")).toBe(true)
  })

  it("is false for a different name or a blank one", () => {
    expect(isNameTaken(["Poses"], "Props")).toBe(false)
    expect(isNameTaken(["", "Poses"], "   ")).toBe(false)
  })
})

describe("buildNameTakenMessage", () => {
  it("names the kind of item and the trimmed name", () => {
    expect(buildNameTakenMessage("folder", " Poses ")).toBe('A folder with the name "Poses" already exists.')
  })
})
