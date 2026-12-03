import { describe, expect, it } from "vitest"
import { addressKeptWhenTypeChanges, contactChannelProfileUrlOf } from "./contactChannelOptions.ts"

describe("addressKeptWhenTypeChanges", () => {
  it("keeps a phone number when switching between phone types", () => {
    expect(
      addressKeptWhenTypeChanges({
        previousChannelType: "mobile",
        nextChannelType: "whatsapp",
        contactAddress: "+13055551234",
      }),
    ).toBe("+13055551234")
  })

  it("keeps a handle when switching between non-phone types", () => {
    expect(
      addressKeptWhenTypeChanges({
        previousChannelType: "instagram",
        nextChannelType: "threads",
        contactAddress: "maya.shoots",
      }),
    ).toBe("maya.shoots")
  })

  it("clears the address when switching from a non-phone type to a phone type", () => {
    expect(
      addressKeptWhenTypeChanges({
        previousChannelType: "email",
        nextChannelType: "mobile",
        contactAddress: "maya@example.com",
      }),
    ).toBe("")
  })

  it("clears the address when switching from a phone type to a non-phone type", () => {
    expect(
      addressKeptWhenTypeChanges({
        previousChannelType: "phone",
        nextChannelType: "email",
        contactAddress: "+13055551234",
      }),
    ).toBe("")
  })
})

describe("contactChannelProfileUrlOf", () => {
  it("builds the profile address of a social network from the handle", () => {
    expect(contactChannelProfileUrlOf("instagram", "maya.shoots")).toBe("https://www.instagram.com/maya.shoots")
    expect(contactChannelProfileUrlOf("tiktok", "maya.shoots")).toBe("https://www.tiktok.com/@maya.shoots")
  })

  it("keeps the slash of a stored LinkedIn path", () => {
    expect(contactChannelProfileUrlOf("linkedin", "in/r-whitfield")).toBe("https://www.linkedin.com/in/r-whitfield")
  })

  it("treats a LinkedIn name with no slash as a person's profile", () => {
    expect(contactChannelProfileUrlOf("linkedin", "r-whitfield")).toBe("https://www.linkedin.com/in/r-whitfield")
  })

  it("encodes characters that could change the address", () => {
    expect(contactChannelProfileUrlOf("instagram", "a?b#c")).toBe("https://www.instagram.com/a%3Fb%23c")
  })

  it("gives no link for a channel that is not social media", () => {
    expect(contactChannelProfileUrlOf("email", "maya@example.com")).toBeNull()
    expect(contactChannelProfileUrlOf("mobile", "+13055551234")).toBeNull()
    expect(contactChannelProfileUrlOf("website", "example.com")).toBeNull()
    expect(contactChannelProfileUrlOf("whatsapp", "+13055551234")).toBeNull()
  })
})
