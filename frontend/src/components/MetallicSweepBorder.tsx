import { motion, useReducedMotion } from "motion/react"
import type { ValueAnimationTransition } from "motion/react"
import type { ReactNode } from "react"
import { useLoopingMotionValue } from "../hooks/useLoopingMotionValue.ts"

// How long one pass of the light across the button takes.
const SWEEP_SECONDS = 3

// How long the border rests, with no light moving, between two passes.
const PAUSE_BETWEEN_SWEEPS_SECONDS = 1.5

// One pass moves the light band from just off the left edge to just off the right.
const SWEEP_KEYFRAMES = ["-100%", "100%"]
const SWEEP_TRANSITION: ValueAnimationTransition<string> = {
  duration: SWEEP_SECONDS,
  ease: "easeInOut",
  repeat: Infinity,
  repeatDelay: PAUSE_BETWEEN_SWEEPS_SECONDS,
}

// Brushed-metal look for the resting border: light and dark bands with a warm
// yellow tint, like champagne gold. The bands are the `metallic` theme colors.
const METAL_GRADIENT =
  "linear-gradient(135deg, var(--color-metallic-mid) 0%, var(--color-metallic-light) 25%, var(--color-metallic-dark) 50%, var(--color-metallic-soft) 75%, var(--color-metallic-mid) 100%)"

// A narrow bright band, fading out on both sides, that travels over the border.
const LIGHT_BAND_GRADIENT =
  "linear-gradient(100deg, transparent 35%, color-mix(in srgb, var(--color-metallic-shine) 95%, transparent) 50%, transparent 65%)"

// The same band, much fainter, drawn over the button face so the sweep is
// visible on the button and not only on the thin border.
const BUTTON_SHEEN_GRADIENT =
  "linear-gradient(100deg, transparent 35%, color-mix(in srgb, var(--color-metallic-shine) 28%, transparent) 50%, transparent 65%)"

type MetallicSweepBorderProps = {
  // False holds the light still, for example while the wrapped button is
  // disabled. Users whose operating system asks for less motion get the still
  // metal border whatever this is.
  isSweeping: boolean
  // Tailwind class for the corner radius. It must match the wrapped element.
  radiusClassName?: string
  children: ReactNode
}

// Wraps one element, such as a button, in a thin metallic border. At an
// interval a band of light sweeps across the border from left to right.
//
// How it works: the wrapper paints the metal gradient and leaves a 2px gap
// around the child. A bright light band sits behind the child, so only the gap
// is lit there. A faint copy sits over the child, so the button shimmers too.
//
// Use it as `<MetallicSweepBorder isSweeping={!isBusy}><Button>Go</Button></MetallicSweepBorder>`.
export function MetallicSweepBorder({
  isSweeping,
  radiusClassName = "rounded-shape-sm",
  children,
}: MetallicSweepBorderProps) {
  const prefersReducedMotion = useReducedMotion()
  const shouldSweep = isSweeping && !prefersReducedMotion
  // Both bands share one position, so they always move together. The hook
  // starts the sweep itself, so a parent `AnimatePresence initial={false}`
  // (used by `FadeOut`) cannot stop it from starting.
  const bandX = useLoopingMotionValue({
    restingValue: "-100%",
    loopKeyframes: SWEEP_KEYFRAMES,
    loopTransition: SWEEP_TRANSITION,
    startDelaySeconds: 0,
    isLooping: shouldSweep,
  })

  return (
    <div
      // design-scale-ignore: the 2px padding is the visible thickness of the light sweep border
      className={`relative overflow-hidden p-[2px] ${radiusClassName}`}
      style={{ background: METAL_GRADIENT }}
    >
      <motion.span
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 w-full"
        style={{ background: LIGHT_BAND_GRADIENT, x: bandX }}
      />
      <div className="relative">{children}</div>
      <motion.span
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 layer-raised w-full"
        style={{ background: BUTTON_SHEEN_GRADIENT, x: bandX }}
      />
    </div>
  )
}
