import { animate, useMotionValue, useReducedMotion } from "motion/react"
import type { MotionValue } from "motion/react"
import { useEffect } from "react"
import { MOTION_EASE_EMPHASIZED } from "../motionTokens.ts"

// The line is drawn slower than the page's other motion, because the eye has
// to follow it from its start to its end. It starts a moment after the drawing
// appears, so the start of the line is not missed while the page settles.
const LINE_DRAW_SECONDS = 0.9
const LINE_DRAW_START_DELAY_SECONDS = 0.35

// Returns how much of a line is drawn, as a motion value that goes from 0
// (nothing) to 1 (the whole line) once, each time the component appears. Put
// it on an SVG path with `<motion.path style={{ pathLength: drawnFraction }} />`.
// The empty state drawings use it to trace their one amber line.
//
// The value is animated from an effect, not from the path's `animate` prop,
// because an ancestor `<AnimatePresence initial={false}>` (used by
// `Collapsible`, which wraps the empty Contacts page) makes a motion element
// skip its first `animate`, and the line would never be drawn. When the
// operating system asks for reduced motion, the value is 1 from the start, so
// the line is shown complete and nothing moves.
export function useLineDrawnOnAppear(): MotionValue<number> {
  const prefersReducedMotion = useReducedMotion()
  const drawnFraction = useMotionValue(prefersReducedMotion ? 1 : 0)

  useEffect(() => {
    if (prefersReducedMotion) {
      drawnFraction.set(1)
      return
    }
    drawnFraction.set(0)
    const drawAnimation = animate(drawnFraction, 1, {
      duration: LINE_DRAW_SECONDS,
      delay: LINE_DRAW_START_DELAY_SECONDS,
      ease: MOTION_EASE_EMPHASIZED,
    })
    return () => drawAnimation.stop()
  }, [drawnFraction, prefersReducedMotion])

  return drawnFraction
}
