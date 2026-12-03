import {
  MOTION_DURATION_MEDIUM_SECONDS,
  MOTION_DURATION_SHORT_SECONDS,
  MOTION_EASE_EMPHASIZED,
  MOTION_EASE_STANDARD,
} from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "./useDurationSecondsUnlessReducedMotion.ts"

// The `motion` props of the two kinds of overlay the app draws over a page, so
// every dialog and every menu appears and leaves the same way. Spread the result
// onto a `motion.div`, and render the overlay inside an `AnimatePresence`, which
// is what keeps it on screen long enough for `exit` to play. With reduced motion
// asked for by the operating system, the overlay appears and leaves at once.

// A dialog's panel rises a little while it fades in, and sinks a little less
// while it fades out, so it feels like it settles into place and leaves quickly.
export function useDialogPanelMotionProps() {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  return {
    initial: { opacity: 0, y: 16, scale: 0.97 },
    animate: { opacity: 1, y: 0, scale: 1 },
    exit: { opacity: 0, y: 8, scale: 0.98 },
    transition: { duration: durationSeconds, ease: MOTION_EASE_EMPHASIZED },
  }
}

// A menu or a suggestion list grows from the control that opened it: it fades
// in while moving down a little and growing to full size. It is quicker than a
// dialog, because the person is waiting for the choices. The caller sets
// `transform-origin` (the corner nearest the control) with its own class.
export function usePopoverMotionProps() {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_SHORT_SECONDS)
  return {
    initial: { opacity: 0, y: -4, scale: 0.97 },
    animate: { opacity: 1, y: 0, scale: 1 },
    exit: { opacity: 0, scale: 0.97 },
    transition: { duration: durationSeconds, ease: MOTION_EASE_STANDARD },
  }
}
