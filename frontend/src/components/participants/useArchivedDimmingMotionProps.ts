import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../../hooks/useDurationSecondsUnlessReducedMotion.ts"

// How faint an archived contact is drawn, so it reads as set aside but stays
// legible.
const ARCHIVED_OPACITY = 0.7

// The `motion` props that dim a contact's card or row when the contact is
// archived and bring it back when it is unarchived, so the change is seen as it
// happens instead of as a jump. Spread the result onto a `motion.div`. `initial`
// is false, so a contact that is already archived when the page loads is drawn
// dim at once. With reduced motion asked for by the operating system, the
// opacity changes at once.
export function useArchivedDimmingMotionProps(isArchived: boolean) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  return {
    initial: false as const,
    animate: { opacity: isArchived ? ARCHIVED_OPACITY : 1 },
    transition: { duration: durationSeconds, ease: MOTION_EASE_STANDARD },
  }
}
