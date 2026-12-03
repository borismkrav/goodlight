// Explains an empty plan list. When the Filters hide every plan that was loaded,
// "No plans match the filters" alone would leave a person whose 242 plans are all
// in the past looking at "Plans 0" with no sign that the plans exist. This file
// counts the hidden plans by the reason that hides them, and writes the sentence
// that names those reasons.

import type { PlanListItem } from "./api/types.ts"
import { plansMatchingFilters, type PlanListFilters } from "./planListFilters.ts"

export type HiddenPlanSummary = {
  hiddenPlanCount: number
  // Hidden because they are past and "Show past" is off, whether or not they are
  // also archived.
  hiddenPastPlanCount: number
  // Hidden because they are archived and "Show archived" is off. A plan that is
  // also past is counted as past only, so the counts never add up to more than
  // `hiddenPlanCount`.
  hiddenArchivedPlanCount: number
  // Hidden by the stage selection or the shoot date range.
  hiddenByOtherFiltersCount: number
}

// Counts the loaded plans that the filters hide, and gives each hidden plan one
// reason, checked in this order: past, archived, then the stage and date filters.
// One reason per plan keeps the counts in the sentence adding up to the total.
export function summarizeHiddenPlans(plans: PlanListItem[], planListFilters: PlanListFilters): HiddenPlanSummary {
  const shownPlans = new Set(plansMatchingFilters(plans, planListFilters))
  const hiddenPlans = plans.filter((plan) => !shownPlans.has(plan))
  const hiddenPastPlans = hiddenPlans.filter((plan) => plan.is_past && !planListFilters.showPastPlans)
  const hiddenArchivedPlans = hiddenPlans.filter(
    (plan) => !hiddenPastPlans.includes(plan) && plan.is_archived && !planListFilters.showArchivedPlans,
  )
  return {
    hiddenPlanCount: hiddenPlans.length,
    hiddenPastPlanCount: hiddenPastPlans.length,
    hiddenArchivedPlanCount: hiddenArchivedPlans.length,
    hiddenByOtherFiltersCount: hiddenPlans.length - hiddenPastPlans.length - hiddenArchivedPlans.length,
  }
}

function plansWord(planCount: number): string {
  return planCount === 1 ? "plan is" : "plans are"
}

// Lists the reasons that hide at least one plan, such as "242 past" or "3 past,
// 1 archived", and says "other filters" for the stage and date filters.
function hiddenReasonsTextOf(hiddenPlanSummary: HiddenPlanSummary): string {
  const reasons: string[] = []
  if (hiddenPlanSummary.hiddenPastPlanCount > 0) {
    reasons.push(`${hiddenPlanSummary.hiddenPastPlanCount} past`)
  }
  if (hiddenPlanSummary.hiddenArchivedPlanCount > 0) {
    reasons.push(`${hiddenPlanSummary.hiddenArchivedPlanCount} archived`)
  }
  if (hiddenPlanSummary.hiddenByOtherFiltersCount > 0) {
    reasons.push(`${hiddenPlanSummary.hiddenByOtherFiltersCount} by other filters`)
  }
  return reasons.join(", ")
}

// Writes "242 plans are hidden: 242 past." Returns null when no plan is hidden.
export function describeHiddenPlans(hiddenPlanSummary: HiddenPlanSummary): string | null {
  const hiddenCount = hiddenPlanSummary.hiddenPlanCount
  if (hiddenCount === 0) {
    return null
  }
  return `${hiddenCount} ${plansWord(hiddenCount)} hidden: ${hiddenReasonsTextOf(hiddenPlanSummary)}.`
}

// Writes "2 more plans match your search but are hidden: 2 past." for the plans
// that contain the search text and that the Filters hide. Without it a search
// for a client showed 2 of their 4 shoots and said nothing about the 2 past
// ones. Returns null when no matching plan is hidden.
export function describeHiddenSearchMatches(hiddenSearchMatchSummary: HiddenPlanSummary): string | null {
  const hiddenCount = hiddenSearchMatchSummary.hiddenPlanCount
  if (hiddenCount === 0) {
    return null
  }
  const matchWords = hiddenCount === 1 ? "plan matches your search but is" : "plans match your search but are"
  return `${hiddenCount} more ${matchWords} hidden: ${hiddenReasonsTextOf(hiddenSearchMatchSummary)}.`
}
