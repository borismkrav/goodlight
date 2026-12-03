import { useState } from "react"

// The key and its "open"/"closed" values say "open", not "expanded", so a
// choice already saved in the user's browser still applies.
const STORAGE_KEY = "session-drawer-open"

// Reads what the user last chose for the session panel. It starts expanded when
// the user has not chosen yet or the browser has no storage.
function readStoredDrawerExpanded(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) !== "closed"
  } catch {
    return true
  }
}

// Whether the user chose to keep the session panel expanded beside the page. A
// collapsed panel can still open for a while as an overlay over the page;
// that is not saved here, because it is not a layout choice. There is one
// panel for the whole app, so the choice is one layout preference remembered
// in this browser, the same way the panel's width is.
export function usePersistedDrawerExpanded() {
  const [isDrawerExpanded, setIsDrawerExpanded] = useState(readStoredDrawerExpanded)

  function setDrawerExpanded(isExpanded: boolean) {
    setIsDrawerExpanded(isExpanded)
    try {
      window.localStorage.setItem(STORAGE_KEY, isExpanded ? "open" : "closed")
    } catch {
      // Storage is unavailable, so the choice only lasts until the page reloads.
    }
  }

  return { isDrawerExpanded, setDrawerExpanded }
}
