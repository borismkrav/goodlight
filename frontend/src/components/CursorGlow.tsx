import {
  motion,
  useMotionTemplate,
  useMotionValue,
  useReducedMotion,
  useSpring,
} from "motion/react"
import { useEffect } from "react"

// How far the soft light reaches around the pointer.
const GLOW_RADIUS_PX = 150
// The `primary-container` theme color, mixed with transparent. The percentage
// is the strength of the light at its center. Keep it low so the effect stays
// subtle.
const GLOW_COLOR = "color-mix(in srgb, var(--color-primary-container) 1%, transparent)"
// The dotted grid is always there but fully hidden. A mask shows it only inside
// the circle around the pointer, so the dots light up where the pointer is.
const DOT_COLOR = "color-mix(in srgb, var(--color-primary-container) 10%, transparent)"
const DOT_SIZE_PX = 1.3
const DOT_SPACING_PX = 16
const DOT_REVEAL_RADIUS_PX = 110
const FADE_SECONDS = 0.4

// A faint pool of light that follows the pointer, like the Google Stitch
// background. It is two fixed layers that never receive clicks. They sit
// behind the page content, so text and images are never covered; they show only
// through the page background. `useMotionValue` holds the pointer position and
// the light follows it with no delay. Only the fade in and out uses a spring. Motion
// writes the new gradient straight to the element, so moving the mouse does not
// re-render React.
// It does nothing when the operating system asks for reduced motion, and a
// finger on a touch screen does not move it.
export function CursorGlow() {
  const prefersReducedMotion = useReducedMotion()
  const pointerX = useMotionValue(-GLOW_RADIUS_PX)
  const pointerY = useMotionValue(-GLOW_RADIUS_PX)
  const glowOpacity = useSpring(0, { duration: FADE_SECONDS * 1000, bounce: 0 })
  const glowBackground = useMotionTemplate`radial-gradient(${GLOW_RADIUS_PX}px circle at ${pointerX}px ${pointerY}px, ${GLOW_COLOR}, transparent 70%)`
  // Black in a mask means "show" and transparent means "hide".
  const dotRevealMask = useMotionTemplate`radial-gradient(${DOT_REVEAL_RADIUS_PX}px circle at ${pointerX}px ${pointerY}px, black, transparent 100%)`

  useEffect(() => {
    if (prefersReducedMotion) {
      return
    }

    function followPointer(event: PointerEvent) {
      if (event.pointerType === "touch") {
        return
      }
      pointerX.set(event.clientX)
      pointerY.set(event.clientY)
      glowOpacity.set(1)
    }

    function hideGlow() {
      glowOpacity.set(0)
    }

    window.addEventListener("pointermove", followPointer)
    document.documentElement.addEventListener("pointerleave", hideGlow)
    return () => {
      window.removeEventListener("pointermove", followPointer)
      document.documentElement.removeEventListener("pointerleave", hideGlow)
    }
  }, [prefersReducedMotion, pointerX, pointerY, glowOpacity])

  if (prefersReducedMotion) {
    return null
  }

  return (
    <>
      <motion.div
        aria-hidden
        className="pointer-events-none fixed inset-0 layer-base"
        style={{ background: glowBackground, opacity: glowOpacity }}
      />
      <motion.div
        aria-hidden
        className="pointer-events-none fixed inset-0 layer-base"
        style={{
          backgroundImage: `radial-gradient(circle, ${DOT_COLOR} ${DOT_SIZE_PX}px, transparent ${DOT_SIZE_PX}px)`,
          backgroundSize: `${DOT_SPACING_PX}px ${DOT_SPACING_PX}px`,
          maskImage: dotRevealMask,
          WebkitMaskImage: dotRevealMask,
          opacity: glowOpacity,
        }}
      />
    </>
  )
}
