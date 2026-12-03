import { animate, useMotionValue } from "motion/react"
import type { MotionValue, ValueAnimationTransition } from "motion/react"
import { useEffect } from "react"

type UseLoopingMotionValueOptions<Value extends number | string> = {
  // The value shown while the loop is not running.
  restingValue: Value
  // The values one pass of the loop moves through. Pass a module-level
  // constant: a new array on every render restarts the loop on every render.
  loopKeyframes: Value[]
  // Duration, easing, and repeat settings of the loop. Also a module-level
  // constant, for the same reason.
  loopTransition: ValueAnimationTransition<Value>
  // How long to wait before the first pass, so several values can start one
  // after another.
  startDelaySeconds: number
  // False stops the loop and puts the value back to `restingValue`.
  isLooping: boolean
}

// Returns a motion value that loops through `loopKeyframes` while `isLooping`
// is true. Put it on an element with `style`, for example
// `<motion.span style={{ x: bandX }} />`.
//
// The loop is started from an effect, not from a motion element's `animate`
// prop, because an ancestor `<AnimatePresence initial={false}>` (used by
// `FadeOut`, `Collapsible`, and `SessionDrawer`) makes every motion element
// mounted inside it skip its first `animate`. A looping `animate` never changes
// after that, so it would stay still for good: the session's `ApertureLoader`
// froze this way inside the session drawer.
export function useLoopingMotionValue<Value extends number | string>({
  restingValue,
  loopKeyframes,
  loopTransition,
  startDelaySeconds,
  isLooping,
}: UseLoopingMotionValueOptions<Value>): MotionValue<Value> {
  const loopingValue = useMotionValue(restingValue)

  useEffect(() => {
    loopingValue.set(restingValue)
    if (!isLooping) {
      return
    }
    const loopAnimation = animate(loopingValue, loopKeyframes, {
      ...loopTransition,
      delay: startDelaySeconds,
    })
    return () => loopAnimation.stop()
  }, [loopingValue, restingValue, loopKeyframes, loopTransition, startDelaySeconds, isLooping])

  return loopingValue
}
