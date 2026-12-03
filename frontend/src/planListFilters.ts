// The filters for the plan list: which stages to show, and whether archived and
// past plans are shown. The plans page and the left nav each render the plan
// list, and they share these filters, so a change in the plans page's Filters
// menu changes both lists. Every stage starts selected, and archived and past
// plans start hidden. The plans page's search box is separate: its text belongs
// to that page alone, and `plansMatchingSearchText` is the rule it applies.

import { useEffect, useState } from "react"
import { planStepOf } from "./api/planStep.ts"
import type { PlanListItem, PlanStep } from "./api/types.ts"
import { filterablePlanSteps } from "./components/plans/planStatusLabels.ts"
import { shootDateSearchWords } from "./api/shootScheduleLabel.ts"
import { namePartsMatchSearchText } from "./searchText.ts"

export type PlanListFilters = {
  selectedPlanSteps: PlanStep[]
  showArchivedPlans: boolean
  showPastPlans: boolean
  // The first and last shoot day to list, as `YYYY-MM-DD`, or null for no limit
  // on that side. With either one set, a plan with no shoot date is not listed.
  shootDateFrom: string | null
  shootDateTo: string | null
}

type PlanListFiltersListener = (planListFilters: PlanListFilters) => void

const defaultPlanListFilters: PlanListFilters = {
  selectedPlanSteps: filterablePlanSteps,
  showArchivedPlans: false,
  showPastPlans: false,
  shootDateFrom: null,
  shootDateTo: null,
}

let storedPlanListFilters = defaultPlanListFilters
const planListFiltersListeners = new Set<PlanListFiltersListener>()

function writePlanListFilters(nextPlanListFilters: PlanListFilters): void {
  storedPlanListFilters = nextPlanListFilters
  for (const listener of planListFiltersListeners) {
    listener(storedPlanListFilters)
  }
}

// True when the filters differ from the starting ones, so the Filters button can
// show that some plans are hidden or shown on purpose.
export function planListFiltersAreChanged(planListFilters: PlanListFilters): boolean {
  const everyStepIsSelected = planListFilters.selectedPlanSteps.length === filterablePlanSteps.length
  const hasShootDateRange = planListFilters.shootDateFrom !== null || planListFilters.shootDateTo !== null
  return !everyStepIsSelected || planListFilters.showArchivedPlans || planListFilters.showPastPlans || hasShootDateRange
}

// True when the plan's shoot day is inside the filters' range, both ends included.
// ISO dates sort as text, so comparing the strings compares the days. With no
// range set every plan passes. With one set, a plan that has no shoot date yet
// does not, because it cannot be said to fall inside the range.
function planIsInShootDateRange(plan: PlanListItem, planListFilters: PlanListFilters): boolean {
  const { shootDateFrom, shootDateTo } = planListFilters
  if (shootDateFrom === null && shootDateTo === null) {
    return true
  }
  const shootDate = plan.shoot_schedule?.shoot_date ?? null
  if (shootDate === null) {
    return false
  }
  const isOnOrAfterFirstDay = shootDateFrom === null || shootDate >= shootDateFrom
  const isOnOrBeforeLastDay = shootDateTo === null || shootDate <= shootDateTo
  return isOnOrAfterFirstDay && isOnOrBeforeLastDay
}

// Keeps the plans the filters allow. An archived plan needs "Show archived" and a
// past plan needs "Show past"; a plan that is both needs both. The stage
// selection applies only to plans that show their stage. Archived and past plans
// show "Archived" or "Past" instead, so their toggles alone decide whether they
// are listed.
export function plansMatchingFilters(plans: PlanListItem[], planListFilters: PlanListFilters): PlanListItem[] {
  return plans.filter((plan) => {
    if (!planIsInShootDateRange(plan, planListFilters)) {
      return false
    }
    if (plan.is_archived && !planListFilters.showArchivedPlans) {
      return false
    }
    if (plan.is_past && !planListFilters.showPastPlans) {
      return false
    }
    const planShowsItsStage = !plan.is_archived && !plan.is_past
    if (planShowsItsStage) {
      return planListFilters.selectedPlanSteps.includes(planStepOf(plan))
    }
    return true
  })
}

// Keeps the plans whose title, subject, place, neighborhood, borough, city, chosen location, or shoot
// day contains the search text. These are the words a plan row and a plan card
// show, so a plan matches when the user can see the text they typed on it. The
// day counts as its date and its month and year (`shootDateSearchWords`), so
// "March" or "Mar 2027" finds the shoots of that month.
export function plansMatchingSearchText(plans: PlanListItem[], searchText: string): PlanListItem[] {
  return plans.filter((plan) =>
    namePartsMatchSearchText(searchText, [
      plan.plan_name,
      plan.shoot_schedule?.subject ?? null,
      plan.shoot_schedule?.place_name ?? null,
      plan.shoot_schedule?.neighborhood ?? null,
      plan.shoot_schedule?.sublocality ?? null,
      plan.shoot_schedule?.locality ?? null,
      plan.shoot_location?.location_name ?? null,
      ...shootDateSearchWordsOf(plan),
    ]),
  )
}

function shootDateSearchWordsOf(plan: PlanListItem): string[] {
  const shootDate = plan.shoot_schedule?.shoot_date ?? null
  return shootDate === null ? [] : shootDateSearchWords(shootDate)
}

// How many plans that show their stage are at each stage. Archived and past
// plans are left out because the stage selection does not decide whether they
// are listed.
export function countPlansByStep(plans: PlanListItem[]): Record<PlanStep, number> {
  const planCountByStep = Object.fromEntries(
    filterablePlanSteps.map((planStep) => [planStep, 0]),
  ) as Record<PlanStep, number>
  const plansShowingTheirStage = plans.filter((plan) => !plan.is_archived && !plan.is_past)
  for (const plan of plansShowingTheirStage) {
    planCountByStep[planStepOf(plan)] += 1
  }
  return planCountByStep
}

export function usePlanListFilters(): {
  planListFilters: PlanListFilters
  setSelectedPlanSteps: (selectedPlanSteps: PlanStep[]) => void
  setShowArchivedPlans: (showArchivedPlans: boolean) => void
  setShowPastPlans: (showPastPlans: boolean) => void
  setShootDateRange: (shootDateFrom: string | null, shootDateTo: string | null) => void
} {
  const [planListFilters, setLocalPlanListFilters] = useState(storedPlanListFilters)

  useEffect(() => {
    planListFiltersListeners.add(setLocalPlanListFilters)
    return () => {
      planListFiltersListeners.delete(setLocalPlanListFilters)
    }
  }, [])

  // Keeps the stages in the order of `filterablePlanSteps`, whatever order they
  // were clicked in, so the selection compares and reads the same every time.
  function setSelectedPlanSteps(selectedPlanSteps: PlanStep[]): void {
    const orderedPlanSteps = filterablePlanSteps.filter((planStep) => selectedPlanSteps.includes(planStep))
    writePlanListFilters({ ...storedPlanListFilters, selectedPlanSteps: orderedPlanSteps })
  }

  function setShowArchivedPlans(showArchivedPlans: boolean): void {
    writePlanListFilters({ ...storedPlanListFilters, showArchivedPlans })
  }

  function setShowPastPlans(showPastPlans: boolean): void {
    writePlanListFilters({ ...storedPlanListFilters, showPastPlans })
  }

  function setShootDateRange(shootDateFrom: string | null, shootDateTo: string | null): void {
    writePlanListFilters({ ...storedPlanListFilters, shootDateFrom, shootDateTo })
  }

  return {
    planListFilters,
    setSelectedPlanSteps,
    setShowArchivedPlans,
    setShowPastPlans,
    setShootDateRange,
  }
}
