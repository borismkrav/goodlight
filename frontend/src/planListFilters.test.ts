import { describe, expect, it } from "vitest"
import type { PlanListItem } from "./api/types.ts"
import { filterablePlanSteps } from "./components/plans/planStatusLabels.ts"
import { plansMatchingFilters, plansMatchingSearchText, type PlanListFilters } from "./planListFilters.ts"

// A plan with only the fields these rules read. The rest are left out on purpose,
// so a rule that starts reading another field fails here and gets a test.
function planOnDay(planName: string, shootDate: string | null): PlanListItem {
  return {
    plan_name: planName,
    plan_status: "approved",
    shoot_schedule_status: "confirmed",
    is_archived: false,
    is_past: false,
    shoot_location: null,
    shoot_schedule: shootDate === null ? null : { shoot_date: shootDate },
  } as unknown as PlanListItem
}

const everyPlanFilters: PlanListFilters = {
  selectedPlanSteps: filterablePlanSteps,
  showArchivedPlans: false,
  showPastPlans: false,
  shootDateFrom: null,
  shootDateTo: null,
}

const marchPlan = planOnDay("Rooftops", "2027-03-12")
const aprilPlan = planOnDay("Harbor", "2027-04-02")
const undatedPlan = planOnDay("Someday", null)

describe("plansMatchingSearchText", () => {
  it("finds a plan by the month name of its shoot day", () => {
    expect(plansMatchingSearchText([marchPlan, aprilPlan], "March")).toEqual([marchPlan])
  })

  it("finds a plan by the short month and the year together", () => {
    expect(plansMatchingSearchText([marchPlan, aprilPlan], "Mar 2027")).toEqual([marchPlan])
  })

  it("finds a plan by the year alone", () => {
    expect(plansMatchingSearchText([marchPlan, aprilPlan, undatedPlan], "2027")).toEqual([marchPlan, aprilPlan])
  })

  it("still finds a plan by its name", () => {
    expect(plansMatchingSearchText([marchPlan, aprilPlan], "harbor")).toEqual([aprilPlan])
  })
})

describe("plansMatchingFilters with a shoot date range", () => {
  it("keeps the plans from the first day on, and the first day itself", () => {
    const filters = { ...everyPlanFilters, shootDateFrom: "2027-03-12" }
    expect(plansMatchingFilters([marchPlan, aprilPlan], filters)).toEqual([marchPlan, aprilPlan])
    expect(plansMatchingFilters([marchPlan, aprilPlan], { ...filters, shootDateFrom: "2027-03-13" })).toEqual([
      aprilPlan,
    ])
  })

  it("keeps the plans up to the last day, and the last day itself", () => {
    const filters = { ...everyPlanFilters, shootDateTo: "2027-03-12" }
    expect(plansMatchingFilters([marchPlan, aprilPlan], filters)).toEqual([marchPlan])
  })

  it("leaves out a plan with no shoot date once a limit is set", () => {
    const filters = { ...everyPlanFilters, shootDateFrom: "2027-01-01" }
    expect(plansMatchingFilters([marchPlan, undatedPlan], filters)).toEqual([marchPlan])
  })

  it("lists plans with no date when no limit is set", () => {
    expect(plansMatchingFilters([marchPlan, undatedPlan], everyPlanFilters)).toEqual([marchPlan, undatedPlan])
  })
})
