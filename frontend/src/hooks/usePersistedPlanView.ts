import { useState } from "react"
import type { PlanView } from "../components/plans/planListParts.tsx"

const PLAN_VIEW_STORAGE_KEY = "planView"
const DEFAULT_PLAN_VIEW: PlanView = "list"

function readStoredPlanView(): PlanView {
  if (typeof window === "undefined") {
    return DEFAULT_PLAN_VIEW
  }
  try {
    const storedText = window.localStorage.getItem(PLAN_VIEW_STORAGE_KEY)
    return storedText === "list" || storedText === "cards" || storedText === "calendar"
      ? storedText
      : DEFAULT_PLAN_VIEW
  } catch {
    return DEFAULT_PLAN_VIEW
  }
}

function storePlanView(planView: PlanView): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(PLAN_VIEW_STORAGE_KEY, planView)
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers whether the Plans page shows its plans as a list, as cards, or as
// a calendar, across reloads. It is a preference of the person, so
// `localStorage` keeps it: the page is mounted again every time the person
// comes back to it, and component state alone would forget the choice. A stored
// value that is none of "list", "cards", or "calendar" falls back to the list.
export function usePersistedPlanView() {
  const [planView, setPlanView] = useState<PlanView>(readStoredPlanView)

  function changePlanView(nextPlanView: PlanView): void {
    setPlanView(nextPlanView)
    storePlanView(nextPlanView)
  }

  return { planView, changePlanView }
}
