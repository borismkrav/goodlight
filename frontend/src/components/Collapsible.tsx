import { AnimatePresence, motion, useMotionValue } from "motion/react"
import { useState, type ReactNode } from "react"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

type CollapsibleProps = {
  // True while the content is open. Turning it false collapses the content and
  // then removes it; turning it true grows the content open.
  isOpen: boolean
  children: ReactNode
}

const COLLAPSE_DURATION_SECONDS = MOTION_DURATION_MEDIUM_SECONDS

// Opens and closes its content by animating the height between 0 and the
// content's natural height, with a fade. React alone mounts or removes the
// content in one frame, which looks abrupt. `AnimatePresence` from `motion`
// keeps the content on screen until its exit animation ends. `initial={false}`
// means content that is already open when the page loads does not animate.
//
// `overflow: hidden` is set only while the height is animating, so menus that
// hang outside the content are not clipped once it is fully open. The
// `overflow` motion value below owns that: it turns hidden when an animation
// starts and visible when the opening animation completes. Content that is
// already open on the first render starts visible, because nothing animates.
// Setting it with `transitionEnd` did not work for content opened after the
// page loaded, so a list opened inside the content (the time picker's hour
// list) was cut off at the content's edge. With reduced motion asked for by the
// operating system, the content opens and closes at once.
//
// Use it like `<Collapsible isOpen={isExpanded}><PlanList /></Collapsible>`.
export function Collapsible({ isOpen, children }: CollapsibleProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(COLLAPSE_DURATION_SECONDS)
  const [wasOpenOnFirstRender] = useState(isOpen)
  const overflow = useMotionValue(wasOpenOnFirstRender ? "visible" : "hidden")
  return (
    <AnimatePresence initial={false}>
      {isOpen ? (
        <motion.div
          key="collapsible-content"
          style={{ overflow }}
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: durationSeconds, ease: MOTION_EASE_STANDARD }}
          onAnimationStart={() => overflow.set("hidden")}
          onAnimationComplete={(completedAnimation) => {
            // The opening animation ends at opacity 1 and the closing one at 0.
            const animationIsATarget = typeof completedAnimation === "object" && !Array.isArray(completedAnimation)
            const finishedOpening = animationIsATarget && completedAnimation.opacity === 1
            if (finishedOpening) {
              overflow.set("visible")
            }
          }}
        >
          {children}
        </motion.div>
      ) : null}
    </AnimatePresence>
  )
}
