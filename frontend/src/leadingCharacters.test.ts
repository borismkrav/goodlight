import { describe, expect, it } from "vitest"
import { leadingCharactersOf } from "./leadingCharacters.ts"

describe("leadingCharactersOf", () => {
  it("takes the first letters of a plain name", () => {
    expect(leadingCharactersOf("Maya", 1)).toBe("M")
    expect(leadingCharactersOf("Maya", 2)).toBe("Ma")
  })

  it("never cuts an emoji in half", () => {
    expect(leadingCharactersOf("🎉Party Crew", 1)).toBe("🎉")
  })

  it("keeps an emoji with its skin-tone mark together", () => {
    expect(leadingCharactersOf("👩🏽‍🎤 Ana", 1)).toBe("👩🏽‍🎤")
  })

  it("keeps a letter and its separate accent mark together", () => {
    expect(leadingCharactersOf("Zoë Ng", 3)).toBe("Zoë")
  })

  it("takes Arabic and Japanese letters whole", () => {
    expect(leadingCharactersOf("لا", 1)).toBe("ل")
    expect(leadingCharactersOf("田中", 1)).toBe("田")
  })

  it("returns a short or empty text as it is", () => {
    expect(leadingCharactersOf("A", 2)).toBe("A")
    expect(leadingCharactersOf("", 1)).toBe("")
  })
})
