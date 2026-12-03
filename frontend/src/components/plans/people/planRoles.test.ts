import { describe, expect, it } from "vitest"
import { MAX_PLAN_ROLE_LENGTH } from "../../../api/participantTypes.ts"
import { commonPlanRoles, isPlanRoleComplete, suggestedPlanRolesFor, trimmedPlanRoleOf } from "./planRoles.ts"

describe("trimmedPlanRoleOf", () => {
  it("removes the spaces around a role", () => {
    expect(trimmedPlanRoleOf("  Stylist / HMUA ")).toBe("Stylist / HMUA")
  })

  it("cuts a role that is longer than the API accepts", () => {
    expect(trimmedPlanRoleOf("x".repeat(MAX_PLAN_ROLE_LENGTH + 20))).toHaveLength(MAX_PLAN_ROLE_LENGTH)
  })
})

describe("isPlanRoleComplete", () => {
  it("refuses an empty role and a role of spaces", () => {
    expect(isPlanRoleComplete("")).toBe(false)
    expect(isPlanRoleComplete("   ")).toBe(false)
  })

  it("accepts a role the list does not know", () => {
    expect(isPlanRoleComplete("Drone pilot")).toBe(true)
  })
})

describe("suggestedPlanRolesFor", () => {
  it("lists every common role for empty text", () => {
    expect(suggestedPlanRolesFor("")).toEqual(commonPlanRoles)
  })

  it("matches anywhere in the role, ignoring case", () => {
    expect(suggestedPlanRolesFor("styl")).toEqual(["Hair stylist", "Wardrobe stylist", "Prop stylist"])
  })

  it("leaves out the role that is already typed in full", () => {
    expect(suggestedPlanRolesFor("model")).toEqual([])
  })

  it("lists nothing for a role the list does not know", () => {
    expect(suggestedPlanRolesFor("Drone pilot")).toEqual([])
  })
})
