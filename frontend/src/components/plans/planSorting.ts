import type { PlanListItem } from "../../api/types.ts"

export type PlanSortKey = "subject" | "shootDate"
export type SortDirection = "asc" | "desc"
export type PlanSort = { sortKey: PlanSortKey; direction: SortDirection }

// The text a column sorts by. Null means the plan has no value there, so it sorts last.
// A shoot date is the ISO date (`2026-12-24`), which sorts correctly as plain text.
// A plan whose day is only a phrase such as "tomorrow" has no ISO date, so it has no value.
function sortText(plan: PlanListItem, sortKey: PlanSortKey): string | null {
  const shootSchedule = plan.shoot_schedule
  const text = sortKey === "subject" ? shootSchedule?.subject : shootSchedule?.shoot_date
  return text === undefined || text === null || text.length === 0 ? null : text
}

// Returns a sorted copy. Plans with no value for the column always come last, in
// both directions, because an empty value has no place in the order.
export function sortedPlans(plans: PlanListItem[], planSort: PlanSort | null): PlanListItem[] {
  if (planSort === null) {
    return plans
  }
  const { sortKey, direction } = planSort
  const directionFactor = direction === "asc" ? 1 : -1
  return [...plans].sort((firstPlan, secondPlan) => {
    const firstText = sortText(firstPlan, sortKey)
    const secondText = sortText(secondPlan, sortKey)
    if (firstText === null || secondText === null) {
      if (firstText === secondText) {
        return 0
      }
      return firstText === null ? 1 : -1
    }
    return directionFactor * firstText.localeCompare(secondText, undefined, { sensitivity: "base" })
  })
}

// First click on a column sorts ascending; clicking the active column flips the direction.
export function nextPlanSort(currentSort: PlanSort | null, clickedKey: PlanSortKey): PlanSort {
  if (currentSort !== null && currentSort.sortKey === clickedKey) {
    return { sortKey: clickedKey, direction: currentSort.direction === "asc" ? "desc" : "asc" }
  }
  return { sortKey: clickedKey, direction: "asc" }
}
