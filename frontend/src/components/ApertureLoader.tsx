import { motion, useReducedMotion } from "motion/react"
import type { ValueAnimationTransition } from "motion/react"
import { useLoopingMotionValue } from "../hooks/useLoopingMotionValue.ts"

// The app icon is a camera aperture: an amber ring with six blade-shaped
// openings. These are the six openings as separate outlines, listed in
// clockwise order starting at the top right. They share the icon's
// 800 x 800 view box, so each one sits exactly on its opening in the ring.
const APERTURE_BLADE_OUTLINES: readonly string[] = [
  "M454-602h345q-28-74-89-130.5T571-810L454-602Z",
  "M744-264q34-42 55-99t21-117q0-22-2-44.5t-7-43.5H574l170 304Z",
  "M480-140q72 0 132.5-26T720-238L600-441 425-142q13 1 27.5 1.5t27.5.5Z",
  "M390-151l120-207H162q28 74 88.5 130.5T390-151Z",
  "M150-393h237L217-696q-38 45-57.5 100.5T140-480q0 21 2 44t8 43Z",
  "M361-519l174-299q-12-1-27-1.5t-28-.5q-72 0-132 26t-108 72l121 203Z",
]

const APERTURE_RING_OUTLINE =
  "M454-602h345q-28-74-89-130.5T571-810L454-602Zm-93 83 174-299q-12-1-27-1.5t-28-.5q-72 0-132 26t-108 72l121 203ZM150-393h237L217-696q-38 45-57.5 100.5T140-480q0 21 2 44t8 43Zm240 242 120-207H162q28 74 88.5 130.5T390-151Zm90 11q72 0 132.5-26T720-238L600-441 425-142q13 1 27.5 1.5t27.5.5Zm264-124q34-42 55-99t21-117q0-22-2-44.5t-7-43.5H574l170 304ZM480-480Zm0 400q-82 0-155-31.5t-127.5-86Q143-252 111.5-325T80-480q0-83 31.5-155.5t86-127Q252-817 325-848.5T480-880q83 0 155.5 31.5t127 86q54.5 54.5 86 127T880-480q0 82-31.5 155t-86 127.5q-54.5 54.5-127 86T480-80Z"

const BLADE_LIGHT_DELAY_SECONDS = 0.25
const BLADE_CYCLE_SECONDS = APERTURE_BLADE_OUTLINES.length * BLADE_LIGHT_DELAY_SECONDS

// The whole icon grows a little and shrinks back once per blade cycle.
const ICON_SCALE_KEYFRAMES = [1, 1.06, 1]
const ICON_SCALE_TRANSITION: ValueAnimationTransition<number> = {
  duration: BLADE_CYCLE_SECONDS,
  ease: "easeInOut",
  repeat: Infinity,
}

// Each blade lights up quickly, fades, and stays dark for the rest of the
// cycle while the other blades take their turn.
const BLADE_OPACITY_KEYFRAMES = [0, 0.85, 0, 0]
const BLADE_OPACITY_TRANSITION: ValueAnimationTransition<number> = {
  duration: BLADE_CYCLE_SECONDS,
  times: [0, 0.2, 0.5, 1],
  ease: "easeInOut",
  repeat: Infinity,
}

/**
 * Draws the app icon and lights its six blades one after another, clockwise.
 *
 * The icon stays recognisable while it moves, so the user can tell the agent
 * is still working while a reply takes time. When the operating system asks
 * for reduced motion, the blades stay unlit and nothing animates, because
 * a looping animation can be uncomfortable for some users. The loops run
 * through `useLoopingMotionValue`, so they still start when the loader sits
 * inside an `AnimatePresence initial={false}`, such as the session drawer.
 */
export function ApertureLoader({ sizePixels }: { sizePixels: number }) {
  const prefersReducedMotion = useReducedMotion()
  const isLooping = !prefersReducedMotion
  const iconScale = useLoopingMotionValue({
    restingValue: 1,
    loopKeyframes: ICON_SCALE_KEYFRAMES,
    loopTransition: ICON_SCALE_TRANSITION,
    startDelaySeconds: 0,
    isLooping,
  })

  return (
    <motion.svg
      viewBox="80 -880 800 800"
      width={sizePixels}
      height={sizePixels}
      aria-hidden="true"
      style={{ scale: iconScale }}
    >
      <path className="fill-primary-container" d={APERTURE_RING_OUTLINE} />
      {APERTURE_BLADE_OUTLINES.map((bladeOutline, bladeIndex) => (
        <ApertureBlade
          key={bladeOutline}
          bladeOutline={bladeOutline}
          startDelaySeconds={bladeIndex * BLADE_LIGHT_DELAY_SECONDS}
          isLooping={isLooping}
        />
      ))}
    </motion.svg>
  )
}

type ApertureBladeProps = {
  bladeOutline: string
  // Each blade starts a little after the one before it, which makes the light
  // travel around the ring.
  startDelaySeconds: number
  isLooping: boolean
}

/**
 * Draws one blade opening and fades it in and out on its own loop.
 *
 * Each blade is its own component because each needs its own looping opacity
 * value, and a React hook cannot be called inside the `map` in `ApertureLoader`.
 */
function ApertureBlade({ bladeOutline, startDelaySeconds, isLooping }: ApertureBladeProps) {
  const bladeOpacity = useLoopingMotionValue({
    restingValue: 0,
    loopKeyframes: BLADE_OPACITY_KEYFRAMES,
    loopTransition: BLADE_OPACITY_TRANSITION,
    startDelaySeconds,
    isLooping,
  })
  return <motion.path d={bladeOutline} className="fill-primary-container" style={{ opacity: bladeOpacity }} />
}
