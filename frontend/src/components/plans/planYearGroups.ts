import type { PlanListItem } from "../../api/types.ts"
import type { PlanSort } from "./planSorting.ts"

// The plans page's list and cards, and the left nav, split plans into one
// section per shoot year so a whole year can be collapsed. A plan's year is the
// year of its ISO shoot date, the same date the "Date" column and the
// calendar use. A plan with no ISO date yet (still asking for a day, or only
// "next Friday") has no year, so it goes in a "No date" section at the end.

export type PlanYearOrder = "asc" | "desc"

// One year section. `yearKey` stays the same across renders, so it is the React
// key and the value remembered when the user collapses the section.
export type PlanYearGroup = {
  yearKey: string
  yearLabel: string
  plans: PlanListItem[]
}

const NO_DATE_YEAR_KEY = "no-date"
const NO_DATE_YEAR_LABEL = "No date"

// "2026-12-24" becomes "2026". Null when the plan has no ISO shoot date.
function shootYearOf(plan: PlanListItem): string | null {
  const shootDate = plan.shoot_schedule?.shoot_date ?? null
  if (shootDate === null || shootDate.length < 4) {
    return null
  }
  return shootDate.slice(0, 4)
}

// Splits plans into year sections. Plans keep their order inside a section, so
// a column sort still applies within each year. The "No date" section is always
// last, because undated plans also sort last in every column.
export function groupPlansByShootYear(plans: PlanListItem[], yearOrder: PlanYearOrder): PlanYearGroup[] {
  const plansByShootYear = new Map<string, PlanListItem[]>()
  const undatedPlans: PlanListItem[] = []
  for (const plan of plans) {
    const shootYear = shootYearOf(plan)
    if (shootYear === null) {
      undatedPlans.push(plan)
      continue
    }
    const plansOfYear = plansByShootYear.get(shootYear) ?? []
    plansOfYear.push(plan)
    plansByShootYear.set(shootYear, plansOfYear)
  }

  const shootYears = [...plansByShootYear.keys()].sort()
  if (yearOrder === "desc") {
    shootYears.reverse()
  }
  const planYearGroups: PlanYearGroup[] = shootYears.map((shootYear) => ({
    yearKey: shootYear,
    yearLabel: shootYear,
    plans: plansByShootYear.get(shootYear) ?? [],
  }))
  if (undatedPlans.length > 0) {
    planYearGroups.push({ yearKey: NO_DATE_YEAR_KEY, yearLabel: NO_DATE_YEAR_LABEL, plans: undatedPlans })
  }
  return planYearGroups
}

// Years run newest first only while the list is sorted by production date
// descending, so the year headers follow the rows under them. Every other sort
// keeps the oldest year first, which is also the order the server lists plans in.
export function planYearOrderFor(planSort: PlanSort | null): PlanYearOrder {
  const isSortedNewestShootDateFirst =
    planSort !== null && planSort.sortKey === "shootDate" && planSort.direction === "desc"
  return isSortedNewestShootDateFirst ? "desc" : "asc"
}
