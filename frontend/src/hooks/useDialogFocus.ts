import { useIsPresent } from "motion/react"
import type { RefObject } from "react"
import { useFocusScope } from "./useFocusScope.ts"

// Focus handling for a dialog that sits inside an `AnimatePresence`: focus moves
// in when it opens, Tab stays inside while it is open, and focus goes back to
// the control that opened it as soon as it starts to close, not after the fade
// ends, so Escape never leaves focus nowhere for a quarter of a second.
export function useDialogFocus(containerRef: RefObject<HTMLElement | null>): void {
  const isPresent = useIsPresent()
  useFocusScope({ containerRef, isActive: isPresent, shouldTrapTab: true })
}
