import { animate, motion, useMotionValue, useReducedMotion } from "motion/react"
import { useEffect } from "react"
import { MOTION_DURATION_SHORT_SECONDS, MOTION_EASE_STANDARD } from "../../motionTokens.ts"

// The drawing on the empty Plans page: the view through a camera's viewfinder
// before a picture is taken. It shows two lines of hills, the grid lines a
// viewfinder draws to help place the subject, and the focus marks in the
// middle. The picture has no subject, so the drawing says "nothing is planned
// yet". The focus marks move the way a camera's do while it focuses:
// they start wide, close in, and turn amber once they have settled.
//
// Every number below is a coordinate in the drawing's own 320 x 140 units,
// not a size on the page. The page size comes from the classes on the `<svg>`.

// The four L-shaped marks just outside the corners of the picture area.
const FRAME_CORNER_MARK_OUTLINES: readonly string[] = [
  "M79 26V14H91",
  "M229 14H241V26",
  "M241 114V126H229",
  "M91 126H79V114",
]

// The four small corners of the focus square in the middle of the picture.
const FOCUS_MARK_OUTLINES: readonly string[] = [
  "M151 66V61H156",
  "M164 61H169V66",
  "M169 74V79H164",
  "M156 79H151V74",
]

// The far and the near line of hills. Each one is closed along the bottom
// edge of the picture area so it can be filled.
const FAR_HILLS_OUTLINE = "M85 96C108 82 126 88 146 94C168 80 200 76 235 92V120H85Z"
const NEAR_HILLS_OUTLINE = "M85 108C115 98 150 101 178 106C202 110 220 103 235 101V120H85Z"

// The sizes the focus square moves through, as a multiple of its final size:
// it starts wide, closes in past the final size, opens a little, and settles.
// `FOCUS_SEARCH_KEYFRAME_TIMES` says how far through the search each size is
// reached. The search is slower than the page's other motion, because the eye
// has to see each of the three moves.
const FOCUS_SEARCH_SCALE_KEYFRAMES = [1.8, 0.85, 1.1, 1]
const FOCUS_SEARCH_KEYFRAME_TIMES = [0, 0.5, 0.8, 1]
const FOCUS_SEARCH_SECONDS = 0.9
// The search starts a moment after the drawing appears, so its first move is
// not missed while the page settles.
const FOCUS_SEARCH_START_DELAY_SECONDS = 0.35

/**
 * Draws the empty viewfinder for the Plans page and animates its focus marks.
 *
 * Each time the drawing appears, the focus square in the middle closes in on
 * its final size and then turns amber, which is how a camera shows that it
 * has focused. The amber marks are a second copy drawn over the grey ones,
 * and only their opacity changes, because a class color cannot be animated.
 * Both values are animated from an effect, not from an `animate` prop,
 * because an ancestor `<AnimatePresence initial={false}>` makes a motion
 * element skip its first `animate`. When the operating system asks for
 * reduced motion, the square is shown settled and amber from the start. The
 * drawing is decoration, so screen readers skip it.
 */
export function BlankFrameIllustration() {
  const prefersReducedMotion = useReducedMotion()
  const focusSquareScale = useMotionValue(prefersReducedMotion ? 1 : FOCUS_SEARCH_SCALE_KEYFRAMES[0])
  const focusLockedOpacity = useMotionValue(prefersReducedMotion ? 1 : 0)

  useEffect(() => {
    if (prefersReducedMotion) {
      focusSquareScale.set(1)
      focusLockedOpacity.set(1)
      return
    }
    focusSquareScale.set(FOCUS_SEARCH_SCALE_KEYFRAMES[0])
    focusLockedOpacity.set(0)
    const searchAnimation = animate(focusSquareScale, FOCUS_SEARCH_SCALE_KEYFRAMES, {
      duration: FOCUS_SEARCH_SECONDS,
      times: FOCUS_SEARCH_KEYFRAME_TIMES,
      delay: FOCUS_SEARCH_START_DELAY_SECONDS,
      ease: MOTION_EASE_STANDARD,
    })
    const lockAnimation = animate(focusLockedOpacity, 1, {
      duration: MOTION_DURATION_SHORT_SECONDS,
      delay: FOCUS_SEARCH_START_DELAY_SECONDS + FOCUS_SEARCH_SECONDS,
      ease: MOTION_EASE_STANDARD,
    })
    return () => {
      searchAnimation.stop()
      lockAnimation.stop()
    }
  }, [focusSquareScale, focusLockedOpacity, prefersReducedMotion])

  return (
    <svg viewBox="0 0 320 140" aria-hidden="true" className="h-36 w-80 max-w-full">
      <g transform="rotate(4 160 70)">
        <g className="stroke-outline" fill="none" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
          {FRAME_CORNER_MARK_OUTLINES.map((cornerMarkOutline) => (
            <path key={cornerMarkOutline} d={cornerMarkOutline} />
          ))}
        </g>

        {/* The picture area, and the grid that splits it into thirds. */}
        <rect className="fill-surface-container-lowest stroke-outline-variant" x="85" y="20" width="150" height="100" strokeWidth="1" />
        <g className="stroke-outline-variant/60" strokeWidth="1">
          <line x1="135" x2="135" y1="20" y2="120" />
          <line x1="185" x2="185" y1="20" y2="120" />
          <line x1="85" x2="235" y1="53.5" y2="53.5" />
          <line x1="85" x2="235" y1="86.5" y2="86.5" />
        </g>

        <path className="fill-outline/30" d={FAR_HILLS_OUTLINE} />
        <path className="fill-outline/50" d={NEAR_HILLS_OUTLINE} />

        {/* The focus square scales around its own middle. The amber copy of
            its marks fades in over the grey ones once the square has settled. */}
        <motion.g fill="none" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ scale: focusSquareScale }}>
          <g className="stroke-outline">
            {FOCUS_MARK_OUTLINES.map((focusMarkOutline) => (
              <path key={focusMarkOutline} d={focusMarkOutline} />
            ))}
          </g>
          <motion.g className="stroke-primary-container" style={{ opacity: focusLockedOpacity }}>
            {FOCUS_MARK_OUTLINES.map((focusMarkOutline) => (
              <path key={focusMarkOutline} d={focusMarkOutline} />
            ))}
          </motion.g>
        </motion.g>
      </g>
    </svg>
  )
}
