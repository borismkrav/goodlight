import { describe, expect, it } from "vitest"
import type { PlanListItem } from "./api/types.ts"
import { filterablePlanSteps } from "./components/plans/planStatusLabels.ts"
import { describeHiddenPlans, describeHiddenSearchMatches, summarizeHiddenPlans } from "./hiddenPlanSummary.ts"
import type { PlanListFilters } from "./planListFilters.ts"

// A plan with only the fields the filters read.
function plan(flags: { isPast?: boolean; isArchived?: boolean }): PlanListItem {
  return {
    plan_name: "Plan",
    plan_status: "approved",
    shoot_schedule_status: "confirmed",
    is_archived: flags.isArchived ?? false,
    is_past: flags.isPast ?? false,
    shoot_location: null,
    shoot_schedule: null,
  } as unknown as PlanListItem
}

const defaultFilters: PlanListFilters = {
  selectedPlanSteps: filterablePlanSteps,
  showArchivedPlans: false,
  showPastPlans: false,
  shootDateFrom: null,
  shootDateTo: null,
}

describe("summarizeHiddenPlans", () => {
  it("counts a person whose plans are all past as all hidden because they are past", () => {
    const plans = [plan({ isPast: true }), plan({ isPast: true }), plan({ isPast: true })]
    expect(summarizeHiddenPlans(plans, defaultFilters)).toEqual({
      hiddenPlanCount: 3,
      hiddenPastPlanCount: 3,
      hiddenArchivedPlanCount: 0,
      hiddenByOtherFiltersCount: 0,
    })
  })

  it("counts a past and archived plan once, as past", () => {
    const summary = summarizeHiddenPlans([plan({ isPast: true, isArchived: true }), plan({ isArchived: true })], defaultFilters)
    expect(summary.hiddenPastPlanCount).toBe(1)
    expect(summary.hiddenArchivedPlanCount).toBe(1)
    expect(summary.hiddenPlanCount).toBe(2)
  })

  it("does not count past plans once Show past is on", () => {
    const summary = summarizeHiddenPlans([plan({ isPast: true }), plan({ isArchived: true })], {
      ...defaultFilters,
      showPastPlans: true,
    })
    expect(summary.hiddenPastPlanCount).toBe(0)
    expect(summary.hiddenArchivedPlanCount).toBe(1)
  })

  it("counts plans hidden by the stage selection as other filters", () => {
    const summary = summarizeHiddenPlans([plan({})], { ...defaultFilters, selectedPlanSteps: [] })
    expect(summary.hiddenByOtherFiltersCount).toBe(1)
    expect(summary.hiddenPlanCount).toBe(1)
  })

  it("counts nothing when no plan is hidden", () => {
    expect(summarizeHiddenPlans([plan({})], defaultFilters).hiddenPlanCount).toBe(0)
  })
})

describe("describeHiddenPlans", () => {
  it("names each reason that hides at least one plan", () => {
    expect(
      describeHiddenPlans({
        hiddenPlanCount: 242,
        hiddenPastPlanCount: 242,
        hiddenArchivedPlanCount: 0,
        hiddenByOtherFiltersCount: 0,
      }),
    ).toBe("242 plans are hidden: 242 past.")
  })

  it("lists several reasons and uses the singular for one plan", () => {
    expect(
      describeHiddenPlans({
        hiddenPlanCount: 1,
        hiddenPastPlanCount: 0,
        hiddenArchivedPlanCount: 1,
        hiddenByOtherFiltersCount: 0,
      }),
    ).toBe("1 plan is hidden: 1 archived.")
    expect(
      describeHiddenPlans({
        hiddenPlanCount: 6,
        hiddenPastPlanCount: 3,
        hiddenArchivedPlanCount: 2,
        hiddenByOtherFiltersCount: 1,
      }),
    ).toBe("6 plans are hidden: 3 past, 2 archived, 1 by other filters.")
  })

  it("says nothing when no plan is hidden", () => {
    expect(
      describeHiddenPlans({
        hiddenPlanCount: 0,
        hiddenPastPlanCount: 0,
        hiddenArchivedPlanCount: 0,
        hiddenByOtherFiltersCount: 0,
      }),
    ).toBeNull()
  })
})

describe("describeHiddenSearchMatches", () => {
  it("names the search matches the Filters hide, so a client's past shoots are not silently missing", () => {
    const summary = summarizeHiddenPlans([plan({ isPast: true }), plan({ isPast: true }), plan({})], defaultFilters)
    expect(describeHiddenSearchMatches(summary)).toBe("2 more plans match your search but are hidden: 2 past.")
  })

  it("says nothing when every match is shown", () => {
    const summary = summarizeHiddenPlans([plan({})], defaultFilters)
    expect(describeHiddenSearchMatches(summary)).toBeNull()
  })
})
