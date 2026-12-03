import { useState } from "react"

// 560px leaves a 1440px window about 600px for the page beside the drawer, enough
// for the plan's tab bar to show most of its tabs. A person who dragged the drawer
// to another width keeps that width.
export const DEFAULT_DRAWER_WIDTH_PIXELS = 560
export const MIN_DRAWER_WIDTH_PIXELS = 480
export const MAX_DRAWER_WIDTH_PIXELS = 1200
const STORAGE_KEY = "session-drawer-width"

export function clampDrawerWidth(widthPixels: number): number {
  return Math.min(MAX_DRAWER_WIDTH_PIXELS, Math.max(MIN_DRAWER_WIDTH_PIXELS, Math.round(widthPixels)))
}

function readStoredDrawerWidth(): number {
  try {
    const storedWidth = Number(window.localStorage.getItem(STORAGE_KEY))
    return storedWidth > 0 ? clampDrawerWidth(storedWidth) : DEFAULT_DRAWER_WIDTH_PIXELS
  } catch {
    return DEFAULT_DRAWER_WIDTH_PIXELS
  }
}

// The width of the open sessions drawer. The user drags the drawer's left
// edge to change it, and the choice is remembered in this browser for every
// plan, because it is a layout preference and not a fact about one plan.
export function usePersistedDrawerWidth() {
  const [drawerWidthPixels, setDrawerWidthState] = useState(readStoredDrawerWidth)

  function setDrawerWidth(widthPixels: number) {
    setDrawerWidthState(clampDrawerWidth(widthPixels))
  }

  // Called when a drag ends, so storage is written once and not on every pixel.
  function saveDrawerWidth(widthPixels: number) {
    const clampedWidthPixels = clampDrawerWidth(widthPixels)
    setDrawerWidthState(clampedWidthPixels)
    try {
      window.localStorage.setItem(STORAGE_KEY, String(clampedWidthPixels))
    } catch {
      // Storage is unavailable, so the width only lasts until the page reloads.
    }
  }

  return { drawerWidthPixels, setDrawerWidth, saveDrawerWidth }
}
