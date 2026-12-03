import { describe, expect, it } from "vitest"
import { initialsOf } from "./profileLabels.ts"

describe("initialsOf", () => {
  it("uses the first letter of the first and last name in capitals", () => {
    expect(initialsOf({ first_name: "maya", last_name: "lin" })).toBe("ML")
  })

  it("uses the first two letters when there is no last name", () => {
    expect(initialsOf({ first_name: "Maya", last_name: "" })).toBe("MA")
  })

  it("keeps a whole emoji when the first name starts with one", () => {
    expect(initialsOf({ first_name: "🎉Party", last_name: "Crew" })).toBe("🎉C")
    expect(initialsOf({ first_name: "🎉🎈", last_name: "" })).toBe("🎉🎈")
  })

  it("takes Arabic and Japanese letters whole", () => {
    expect(initialsOf({ first_name: "لا", last_name: "نور" })).toBe("لن")
    expect(initialsOf({ first_name: "田中", last_name: "" })).toBe("田中")
  })
})
