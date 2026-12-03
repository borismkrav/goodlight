import { useReducedMotion } from "motion/react"

// The length of an animation, or 0 when the operating system asks for reduced
// motion. A duration of 0 makes the change happen at once, so every animation
// that passes its length through here follows that setting without checking it
// again.
export function useDurationSecondsUnlessReducedMotion(durationSeconds: number): number {
  const prefersReducedMotion = useReducedMotion()
  return prefersReducedMotion ? 0 : durationSeconds
}
