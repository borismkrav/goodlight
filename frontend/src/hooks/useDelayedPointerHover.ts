import { useEffect, useRef, useState } from "react"
import { PANEL_HOVER_OPEN_DELAY_MS } from "../panelMotion.ts"

/**
 * Tracks whether the pointer has stayed over an element for the panel hover delay.
 *
 * The session drawer and the navigation sidebar both open as an overlay when the
 * pointer rests on them while collapsed. Keeping the timer in this one hook
 * makes the two panels wait the same time, and a change to the delay in
 * `panelMotion.ts` reaches both.
 *
 * `isPointerOver` turns true only after the pointer has been over the element
 * for `PANEL_HOVER_OPEN_DELAY_MS`. Leaving earlier cancels the wait, and
 * leaving later turns it false at once.
 */
export function useDelayedPointerHover() {
  const [isPointerOver, setIsPointerOver] = useState(false)
  const pendingTimeoutRef = useRef<number | null>(null)

  function cancelPendingHover() {
    if (pendingTimeoutRef.current !== null) {
      window.clearTimeout(pendingTimeoutRef.current)
      pendingTimeoutRef.current = null
    }
  }

  function handlePointerEnter() {
    cancelPendingHover()
    pendingTimeoutRef.current = window.setTimeout(() => {
      pendingTimeoutRef.current = null
      setIsPointerOver(true)
    }, PANEL_HOVER_OPEN_DELAY_MS)
  }

  function handlePointerLeave() {
    cancelPendingHover()
    setIsPointerOver(false)
  }

  // A timer left running after unmount would set state on a gone component.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => cancelPendingHover, [])

  return { isPointerOver, handlePointerEnter, handlePointerLeave }
}
