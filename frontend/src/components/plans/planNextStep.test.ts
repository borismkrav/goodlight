import { describe, expect, it } from "vitest"
import type { Plan } from "../../api/types.ts"
import { planNextStepOf } from "./planNextStep.ts"

// A plan with only the fields `planNextStepOf` reads.
function plan(fields: Partial<Plan>): Plan {
  return {
    plan_status: "approved",
    shoot_schedule_status: "confirmed",
    location_search_in_progress: false,
    is_archived: false,
    is_past: false,
    failure_reason: null,
    follow_up_question: null,
    ...fields,
  } as unknown as Plan
}

describe("planNextStepOf", () => {
  it("offers a failed plan a new plan from its request, with the stored reason", () => {
    const nextStep = planNextStepOf(plan({ plan_status: "failed", failure_reason: "The location search could not finish." }))
    expect(nextStep).toEqual({
      tone: "stopped",
      sentence: "The location search could not finish.",
      action: "start_plan_from_request",
    })
  })

  it("quotes the assistant's question while it waits for an answer", () => {
    const nextStep = planNextStepOf(
      plan({ plan_status: "shoot_schedule", shoot_schedule_status: "gathering_schedule", follow_up_question: "Morning or evening?" }),
    )
    expect(nextStep?.action).toBe("open_session")
    expect(nextStep?.sentence).toContain("“Morning or evening?”")
  })

  it("tells a plan with no location how to pick one and what that unlocks", () => {
    const nextStep = planNextStepOf(plan({ plan_status: "location_scouting" }))
    expect(nextStep?.sentence).toContain("Set location")
    expect(nextStep?.sentence).toContain("Light & Weather")
    expect(nextStep?.action).toBeNull()
  })

  it("asks the person to confirm a collected schedule in the session", () => {
    const nextStep = planNextStepOf(plan({ plan_status: "shoot_schedule", shoot_schedule_status: "schedule_collected" }))
    expect(nextStep?.action).toBe("open_session")
    expect(nextStep?.sentence).toContain("confirm")
  })

  it("says nothing for an approved plan, or for a failed plan that is past", () => {
    expect(planNextStepOf(plan({}))).toBeNull()
    expect(planNextStepOf(plan({ plan_status: "failed", is_past: true }))).toBeNull()
  })
})
