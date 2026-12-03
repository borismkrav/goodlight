import { animate, motion, useMotionValue } from "motion/react"
import { useEffect, useRef, type ReactNode } from "react"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

type AnimatedHeightProps = {
  children: ReactNode
}

// Makes a box grow and shrink smoothly when its content changes height, such as
// a row that shows more text once it is pressed, or a card whose role editor
// replaces the role chip. React alone changes the content in one frame, so the
// box, and everything below it, would jump. `Collapsible` is for content that is
// shown or hidden as a whole; this is for content that stays but changes size.
//
// A `ResizeObserver` watches the inner box. Each time its natural height
// changes, the outer box eases from its current height to the new one. The
// first measurement sets the height at once, so nothing animates on the first
// render. If the content changes again while the box is still easing, the next
// easing starts from where the box is, so there is no jump.
//
// `overflow: hidden` is set only while the height is animating, so a tooltip
// or a focus ring that hangs outside the box is not clipped the rest of the
// time. With reduced motion asked for by the operating system, the height
// changes at once.
export function AnimatedHeight({ children }: AnimatedHeightProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  const contentRef = useRef<HTMLDivElement>(null)
  const heightPixels = useMotionValue<number | "auto">("auto")
  const overflow = useMotionValue("visible")

  useEffect(() => {
    const content = contentRef.current
    if (content === null) {
      return
    }
    let isFirstMeasurement = true
    const resizeObserver = new ResizeObserver(() => {
      const contentHeightPixels = content.offsetHeight
      if (isFirstMeasurement) {
        isFirstMeasurement = false
        heightPixels.set(contentHeightPixels)
        return
      }
      overflow.set("hidden")
      animate(heightPixels, contentHeightPixels, {
        duration: durationSeconds,
        ease: MOTION_EASE_STANDARD,
        onComplete: () => overflow.set("visible"),
      })
    })
    resizeObserver.observe(content)
    return () => {
      resizeObserver.disconnect()
    }
  }, [heightPixels, overflow, durationSeconds])

  return (
    <motion.div style={{ height: heightPixels, overflow }}>
      <div ref={contentRef}>{children}</div>
    </motion.div>
  )
}
