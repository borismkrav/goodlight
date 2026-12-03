import { useState } from "react"

// One storage key per place that lists plans by year. The plans page's list and
// cards share one, so a year collapsed in the list is also collapsed in the cards.
// The left nav has its own, because the narrow nav often needs fewer years open
// than the page.
export const PLANS_PAGE_COLLAPSED_YEARS_STORAGE_KEY = "collapsedPlanYears.plansPage"
export const SIDEBAR_COLLAPSED_YEARS_STORAGE_KEY = "collapsedPlanYears.sidebar"

function readStoredCollapsedYearKeys(storageKey: string): string[] {
  if (typeof window === "undefined") {
    return []
  }
  try {
    const storedText = window.localStorage.getItem(storageKey)
    if (storedText === null) {
      return []
    }
    const storedValue: unknown = JSON.parse(storedText)
    if (!Array.isArray(storedValue)) {
      return []
    }
    return storedValue.filter((yearKey): yearKey is string => typeof yearKey === "string")
  } catch {
    return []
  }
}

function storeCollapsedYearKeys(storageKey: string, collapsedYearKeys: string[]): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(storageKey, JSON.stringify(collapsedYearKeys))
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

// Remembers which year sections of a plan list are collapsed, across reloads.
// Every year starts open. The left nav's plan list is mounted again each time
// the sidebar opens or closes, so component state alone would forget the
// choice; `localStorage` keeps it.
export function useCollapsedPlanYears(storageKey: string) {
  const [collapsedYearKeys, setCollapsedYearKeys] = useState(() => readStoredCollapsedYearKeys(storageKey))

  function isYearCollapsed(yearKey: string): boolean {
    return collapsedYearKeys.includes(yearKey)
  }

  function toggleYearCollapsed(yearKey: string): void {
    const nextCollapsedYearKeys = isYearCollapsed(yearKey)
      ? collapsedYearKeys.filter((collapsedYearKey) => collapsedYearKey !== yearKey)
      : [...collapsedYearKeys, yearKey]
    setCollapsedYearKeys(nextCollapsedYearKeys)
    storeCollapsedYearKeys(storageKey, nextCollapsedYearKeys)
  }

  return { isYearCollapsed, toggleYearCollapsed }
}
