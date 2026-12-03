import { describe, expect, it } from "vitest"
import { phoneCountryOfLanguage } from "./phoneCountryOfLanguage.ts"

describe("phoneCountryOfLanguage", () => {
  it("uses the region written in the language tag", () => {
    expect(phoneCountryOfLanguage("en-GB")).toBe("GB")
  })

  it("looks up the usual region when the tag has none", () => {
    expect(phoneCountryOfLanguage("fr")).toBe("FR")
  })

  it("gives undefined for a tag that cannot be read", () => {
    expect(phoneCountryOfLanguage("not a tag")).toBeUndefined()
  })
})
