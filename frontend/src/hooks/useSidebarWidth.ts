import { useEffect, useState } from "react"

export const collapsedSidebarWidthPx = 64
const defaultSidebarWidthPx = 240
export const minimumSidebarWidthPx = 200
export const maximumSidebarWidthPx = 480
const sidebarWidthStorageKey = "sidebarWidthPx"
export const sidebarResizeStepPx = 16

function clampSidebarWidthPx(sidebarWidthPx: number): number {
  return Math.min(maximumSidebarWidthPx, Math.max(minimumSidebarWidthPx, sidebarWidthPx))
}

function readStoredSidebarWidthPx(): number {
  if (typeof window === "undefined") {
    return defaultSidebarWidthPx
  }
  try {
    const storedSidebarWidth = window.localStorage.getItem(sidebarWidthStorageKey)
    if (storedSidebarWidth === null) {
      return defaultSidebarWidthPx
    }
    const parsedSidebarWidthPx = Number(storedSidebarWidth)
    if (!Number.isFinite(parsedSidebarWidthPx)) {
      return defaultSidebarWidthPx
    }
    return clampSidebarWidthPx(parsedSidebarWidthPx)
  } catch {
    return defaultSidebarWidthPx
  }
}

function storeSidebarWidthPx(sidebarWidthPx: number): void {
  if (typeof window === "undefined") {
    return
  }
  try {
    window.localStorage.setItem(sidebarWidthStorageKey, String(sidebarWidthPx))
  } catch {
    // The dragged width still applies for this visit when storage is blocked.
  }
}

let cachedSidebarWidthPx = readStoredSidebarWidthPx()

// The sidebar width the person dragged to, remembered across page changes.
// `AppShell` is mounted again on each page, so the width is also kept in
// this module and in `localStorage`.
export function useSidebarWidth() {
  const [sidebarWidthPx, setSidebarWidthPx] = useState(cachedSidebarWidthPx)
  const [isResizingSidebar, setIsResizingSidebar] = useState(false)

  // While dragging, the whole page shows the resize cursor and does not
  // select text.
  useEffect(() => {
    if (!isResizingSidebar) {
      return
    }
    const previousCursor = document.body.style.cursor
    const previousUserSelect = document.body.style.userSelect
    document.body.style.cursor = "col-resize"
    document.body.style.userSelect = "none"
    return () => {
      document.body.style.cursor = previousCursor
      document.body.style.userSelect = previousUserSelect
    }
  }, [isResizingSidebar])

  function applySidebarWidth(nextSidebarWidthPx: number) {
    const clampedSidebarWidthPx = clampSidebarWidthPx(nextSidebarWidthPx)
    cachedSidebarWidthPx = clampedSidebarWidthPx
    setSidebarWidthPx(clampedSidebarWidthPx)
    storeSidebarWidthPx(clampedSidebarWidthPx)
  }

  return { sidebarWidthPx, applySidebarWidth, isResizingSidebar, setIsResizingSidebar }
}
