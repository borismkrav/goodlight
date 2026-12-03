import { useState } from "react"

const sidebarCollapsedStorageKey = "isSidebarCollapsed"

function readStoredIsSidebarCollapsed(): boolean {
  if (typeof window === "undefined") {
    return false
  }
  try {
    return window.localStorage.getItem(sidebarCollapsedStorageKey) === "true"
  } catch {
    return false
  }
}

function storeIsSidebarCollapsed(isSidebarCollapsed: boolean): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(sidebarCollapsedStorageKey, String(isSidebarCollapsed))
  } catch {
    // The choice still applies for this visit when storage is blocked.
  }
}

/**
 * Remembers whether the sidebar is collapsed, across reloads.
 *
 * `AppShell` stays mounted while the user moves between pages, so component
 * state keeps the choice during a visit, and `localStorage` keeps it for the
 * next one.
 *
 * `holdCollapsedUntilPointerLeaves` keeps the hover overlay closed after the
 * collapse click or after picking a link, until the pointer leaves the sidebar.
 */
export function useSidebarCollapsed() {
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(readStoredIsSidebarCollapsed)
  const [holdCollapsedUntilPointerLeaves, setHoldCollapsedUntilPointerLeaves] = useState(false)

  function applyIsSidebarCollapsed(nextIsSidebarCollapsed: boolean) {
    setIsSidebarCollapsed(nextIsSidebarCollapsed)
    storeIsSidebarCollapsed(nextIsSidebarCollapsed)
  }

  function releaseCollapsedHold() {
    setHoldCollapsedUntilPointerLeaves(false)
  }

  return {
    isSidebarCollapsed,
    applyIsSidebarCollapsed,
    holdCollapsedUntilPointerLeaves,
    setHoldCollapsedUntilPointerLeaves,
    releaseCollapsedHold,
  }
}
