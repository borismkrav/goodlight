import { describe, expect, it } from "vitest"
import { foldTextForComparison, namePartsMatchSearchText } from "./searchText.ts"

describe("namePartsMatchSearchText", () => {
  it("matches everything when the search box is empty or only spaces", () => {
    expect(namePartsMatchSearchText("", ["Zoë"])).toBe(true)
    expect(namePartsMatchSearchText("   ", ["Zoë"])).toBe(true)
  })

  it("ignores case and outer spaces", () => {
    expect(namePartsMatchSearchText("  MARIA ", ["Maria", "Garcia"])).toBe(true)
  })

  it("finds an accented name from the plain spelling", () => {
    expect(namePartsMatchSearchText("Zoe", ["Zoë", "Smith"])).toBe(true)
  })

  it("finds a plain name from the accented spelling", () => {
    expect(namePartsMatchSearchText("José", ["Jose", "Alvarez"])).toBe(true)
  })

  it("finds a name typed with a combining accent against a precomposed one", () => {
    expect(namePartsMatchSearchText("Zoë", ["Zoë"])).toBe(true)
  })

  it("matches text across the joined name parts", () => {
    expect(namePartsMatchSearchText("maria garcia", ["Maria", "Garcia"])).toBe(true)
  })

  it("skips a null part and returns false when nothing contains the text", () => {
    expect(namePartsMatchSearchText("zed", [null, "Zoë"])).toBe(false)
  })

  it("finds letters that have no accent to remove from their plain spelling", () => {
    expect(namePartsMatchSearchText("lukasz", ["Łukasz"])).toBe(true)
    expect(namePartsMatchSearchText("soren", ["Søren"])).toBe(true)
    expect(namePartsMatchSearchText("strasse", ["Straße"])).toBe(true)
  })

  it("ignores apostrophes and hyphens in a name", () => {
    expect(namePartsMatchSearchText("anne marie", ["Anne-Marie"])).toBe(true)
    expect(namePartsMatchSearchText("obrien", ["O'Brien"])).toBe(true)
  })

  it("keeps Japanese voicing marks, so か does not match が", () => {
    expect(namePartsMatchSearchText("か", ["がく"])).toBe(false)
    expect(namePartsMatchSearchText("田中", ["田中", "愛子"])).toBe(true)
  })
})

describe("foldTextForComparison", () => {
  it("lowercases, removes Latin accents, spells Ł as l, and turns a hyphen into a space", () => {
    expect(foldTextForComparison("ZOË Müller-Łukasiewicz")).toBe("zoe muller lukasiewicz")
  })
})
