import { motion, useIsPresent } from "motion/react"
import { useRef, type PointerEventHandler, type ReactNode } from "react"
import { createPortal } from "react-dom"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"
import { useFocusScope } from "../hooks/useFocusScope.ts"

type DialogBackdropProps = {
  // Called when a press starts on the dimmed area. A dialog uses it to close
  // itself when the press began on the backdrop and not on its own panel.
  onPointerDown?: PointerEventHandler<HTMLDivElement>
  // The dialog panel, which centers itself in the backdrop.
  children: ReactNode
}

// The dimmed, blurred area behind a dialog, drawn on `document.body` so no
// parent clips it. It fades in and out. A dialog that renders this must itself
// be rendered inside an `AnimatePresence`: `AnimatePresence` keeps the dialog
// mounted until the fade-out ends, and a dialog rendered without it simply
// fades in and then disappears at once when closed. While it fades out it
// ignores the pointer, so a press on the dialog that is leaving cannot trigger
// anything. The panel inside animates itself with `useDialogPanelMotionProps`.
//
// It also looks after keyboard focus for every dialog that uses it
// (`useFocusScope`): focus moves into the dialog when it opens, Tab and Shift+Tab
// stay inside it, and focus goes back to the control that opened it as soon as
// the dialog starts to close. A dialog that focuses its own first field keeps
// that choice. An element marked `data-autofocus` is the one to focus first.
export function DialogBackdrop({ onPointerDown, children }: DialogBackdropProps) {
  const isPresent = useIsPresent()
  const backdropRef = useRef<HTMLDivElement>(null)
  useFocusScope({ containerRef: backdropRef, isActive: isPresent, shouldTrapTab: true })
  const fadeSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  return createPortal(
    <motion.div
      ref={backdropRef}
      className="fixed inset-0 layer-dialog flex items-center justify-center bg-scrim/45 p-4 backdrop-blur-sm"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: fadeSeconds, ease: MOTION_EASE_STANDARD }}
      style={{ pointerEvents: isPresent ? undefined : "none" }}
      onPointerDown={onPointerDown}
    >
      {children}
    </motion.div>,
    document.body,
  )
}
