import { motion } from "motion/react"
import { useId } from "react"
import { useLineDrawnOnAppear } from "../../../hooks/useLineDrawnOnAppear.ts"

// The drawing on a plan's empty People tab: a studio set that is lit and
// ready, with nobody on it. A roll of backdrop paper hangs from a crossbar
// between two stands and curves forward onto the floor. A softbox (a lamp
// inside a fabric box that makes its light soft) is switched on at the left,
// and its light falls on the middle of the paper. A reflector (a pale disc
// that sends light back onto the unlit side of a face) stands at the right.
// On the floor are three "marks": the T-shaped pieces of tape a crew sticks
// down to show each person where to stand. The middle mark is amber and has
// the dashed outline of a person above it, so the drawing says "nobody is on
// this shoot yet" and points at the first person to add.
//
// Every number below is a coordinate in the drawing's own 320 x 140 units,
// not a size on the page. The page size comes from the classes on the `<svg>`.

// The backdrop paper: it hangs straight down from the roll, then curves
// forward and widens as it runs along the floor toward the viewer.
const BACKDROP_PAPER_OUTLINE = "M92 15H228V80C228 96 240 110 256 126H64C80 110 92 96 92 80Z"
// The faint line where the hanging paper bends onto the floor.
const BACKDROP_BEND_OUTLINE = "M92 82C124 88 196 88 228 82"

// The two legs of a light stand, drawn around the point on the floor below
// its column. The softbox stand and the reflector stand each move it sideways.
const STAND_LEGS_OUTLINE = "M0 -12L-8 4M0 -12L8 4"

// One floor mark, drawn around its own middle: the bar of the T, then its
// stem pointing toward the viewer.
const FLOOR_MARK_OUTLINE = "M-8 0H8M0 0V7"
const SIDE_FLOOR_MARK_POSITIONS: readonly string[] = ["translate(122 108)", "translate(198 108)"]
const MIDDLE_FLOOR_MARK_POSITION = "translate(160 113)"

// The body of the person not added yet: round shoulders that narrow down to
// the feet, which end just above the middle mark.
const STANDING_BODY_OUTLINE = "M147 61C147 53 152 49 160 49C168 49 173 53 173 61L169.5 104A3 3 0 0 1 166.5 107H153.5A3 3 0 0 1 150.5 104Z"

/**
 * Draws the empty studio set for a plan's People tab and traces the middle mark.
 *
 * `useLineDrawnOnAppear` traces the amber floor mark once each time the
 * drawing appears, and shows it complete from the start when the operating
 * system asks for reduced motion. The drawing is decoration, so screen
 * readers skip it.
 *
 * The soft light is drawn with SVG gradients that fade from amber to nothing.
 * A gradient reads the amber from the theme token with `var()`, and is found
 * by an id that must be different from every other id on the page, so each id
 * starts with the value `useId` gives this copy of the drawing.
 */
export function EmptySetIllustration() {
  const floorMarkDrawnFraction = useLineDrawnOnAppear()
  const gradientIdPrefix = useId()
  const fadingLightGradientId = `${gradientIdPrefix}-fading-light`
  const floorLineGradientId = `${gradientIdPrefix}-floor-line`

  return (
    <svg viewBox="0 0 320 140" aria-hidden="true" className="h-36 w-80 max-w-full">
      <defs>
        {/* Amber in the middle of a shape, fading to nothing at its edge. */}
        <radialGradient id={fadingLightGradientId}>
          <stop offset="0" stopColor="var(--color-primary-container)" stopOpacity="0.32" />
          <stop offset="1" stopColor="var(--color-primary-container)" stopOpacity="0" />
        </radialGradient>
        {/* The floor line: visible under the set, fading out toward both ends. */}
        <linearGradient id={floorLineGradientId} gradientUnits="userSpaceOnUse" x1="0" x2="320" y1="0" y2="0">
          <stop offset="0" stopColor="var(--color-outline-variant)" stopOpacity="0" />
          <stop offset="0.5" stopColor="var(--color-outline-variant)" stopOpacity="1" />
          <stop offset="1" stopColor="var(--color-outline-variant)" stopOpacity="0" />
        </linearGradient>
      </defs>

      <path d="M0 126H320" stroke={`url(#${floorLineGradientId})`} strokeWidth="1" />

      {/* The two backdrop stands. The paper on the floor hides their feet. */}
      <g className="stroke-outline-variant" fill="none" strokeWidth="1.25" strokeLinecap="round">
        <path d="M86 9V120" />
        <path d="M234 9V120" />
      </g>

      {/* The backdrop paper, the softbox's light on it, and the bend in it. */}
      <path className="fill-surface-container-highest stroke-outline-variant" d={BACKDROP_PAPER_OUTLINE} strokeWidth="1" strokeLinejoin="round" />
      <ellipse cx="160" cy="66" rx="66" ry="60" fill={`url(#${fadingLightGradientId})`} />
      <path className="stroke-outline/25" d={BACKDROP_BEND_OUTLINE} fill="none" strokeWidth="1" />
      {/* The pool of light on the floor, where the first person will stand. */}
      <ellipse cx="160" cy="112" rx="46" ry="9" fill={`url(#${fadingLightGradientId})`} />

      {/* The crossbar with the paper roll on it, and the clamp at each end. */}
      <rect className="fill-surface-container-lowest stroke-outline-variant" x="89" y="9.5" width="142" height="6" rx="3" strokeWidth="1" />
      <g className="fill-outline-variant">
        <rect x="83.5" y="10" width="5" height="5" rx="1.5" />
        <rect x="231.5" y="10" width="5" height="5" rx="1.5" />
      </g>

      <SoftboxOnStand glowFill={`url(#${fadingLightGradientId})`} />
      <ReflectorOnStand />

      {/* The two side marks, with nobody standing on them. */}
      {SIDE_FLOOR_MARK_POSITIONS.map((markPosition) => (
        <path
          key={markPosition}
          className="stroke-outline/40"
          d={FLOOR_MARK_OUTLINE}
          transform={markPosition}
          fill="none"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      ))}

      {/* Above the middle mark: the dashed outline of a person not added yet. */}
      <g className="fill-primary-container/10 stroke-primary" strokeWidth="1.25" strokeDasharray="2.5 3" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="160" cy="38" r="7" />
        <path d={STANDING_BODY_OUTLINE} />
      </g>

      <motion.path
        className="stroke-primary-container"
        d={FLOOR_MARK_OUTLINE}
        transform={MIDDLE_FLOOR_MARK_POSITION}
        fill="none"
        strokeWidth="2"
        strokeLinecap="round"
        style={{ pathLength: floorMarkDrawnFraction }}
      />
    </svg>
  )
}

/**
 * Draws the softbox at the left of the set, switched on, on its stand.
 *
 * The parts are drawn from back to front: the stand, the glow in front of the
 * softbox, the mount at its back, its fabric body, and its lit amber face.
 * The softbox is turned 10 degrees so that it points down at the set.
 *
 * Args:
 *   glowFill: The fill of the glow, which is the reference to the gradient
 *     that fades from amber to nothing, defined in `EmptySetIllustration`.
 */
function SoftboxOnStand({ glowFill }: { glowFill: string }) {
  return (
    <>
      <g className="stroke-outline-variant" fill="none" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round">
        <path d="M32 52V114" />
        <path d={STAND_LEGS_OUTLINE} transform="translate(32 122)" />
      </g>
      <g transform="rotate(10 34 46)">
        <ellipse cx="50" cy="46" rx="16" ry="26" fill={glowFill} />
        <rect className="fill-outline-variant" x="19.5" y="42" width="4.5" height="8" rx="1.5" />
        <path className="fill-surface-container-highest stroke-outline-variant" d="M24 42L42 30V62L24 50Z" strokeWidth="1" strokeLinejoin="round" />
        <path className="stroke-outline/25" d="M24 46H42" fill="none" strokeWidth="1" />
        <rect className="fill-primary-container" x="42" y="28.5" width="3.5" height="35" rx="1.75" />
      </g>
      <circle className="fill-outline-variant" cx="32" cy="52" r="2.25" />
    </>
  )
}

/**
 * Draws the reflector disc at the right of the set, on its stand.
 *
 * The disc is seen almost from its edge, so it is a narrow ellipse, and it is
 * turned 8 degrees so that it faces the place where the person will stand.
 */
function ReflectorOnStand() {
  return (
    <>
      <g className="stroke-outline-variant" fill="none" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round">
        <path d="M288 70V114" />
        <path d={STAND_LEGS_OUTLINE} transform="translate(288 122)" />
      </g>
      <g transform="rotate(-8 286 50)">
        <ellipse className="fill-surface-container-lowest stroke-outline-variant" cx="286" cy="50" rx="8" ry="21" strokeWidth="1" />
        <ellipse className="stroke-outline/25" cx="286" cy="50" rx="4.5" ry="16" fill="none" strokeWidth="1" />
      </g>
      <circle className="fill-outline-variant" cx="288" cy="70" r="2.25" />
    </>
  )
}
