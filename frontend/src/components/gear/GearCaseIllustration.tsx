import { motion } from "motion/react"
import { useLineDrawnOnAppear } from "../../hooks/useLineDrawnOnAppear.ts"

// The drawing on the empty Gear page: an open equipment case seen from above.
// Its foam lining has one cut-out for each piece of gear (a camera, a lens
// standing on its end, a long lens lying down, a battery), and every cut-out
// is empty. The camera's cut-out is outlined in amber, so the drawing says
// "nothing is packed yet" and points at the first thing to add.
//
// Every number below is a coordinate in the drawing's own 320 x 140 units,
// not a size on the page. The page size comes from the classes on the `<svg>`.

// The cut-out shaped like a camera seen from the front: a rounded body with
// the raised viewfinder housing in the middle of its top edge.
const CAMERA_CUT_OUT_OUTLINE =
  "M81 46H96L100 38H116L120 46H135A5 5 0 0 1 140 51V87A5 5 0 0 1 135 92H81A5 5 0 0 1 76 87V51A5 5 0 0 1 81 46Z"

/**
 * Draws the empty equipment case for the Gear page and traces the camera slot.
 *
 * `useLineDrawnOnAppear` traces the amber outline of the camera's cut-out once
 * each time the drawing appears, and shows it complete from the start when
 * the operating system asks for reduced motion. The drawing is decoration, so
 * screen readers skip it.
 */
export function GearCaseIllustration() {
  const cameraOutlineDrawnFraction = useLineDrawnOnAppear()

  return (
    <svg viewBox="0 0 320 140" aria-hidden="true" className="h-36 w-80 max-w-full">
      <g transform="rotate(-4 160 70)">
        {/* The carrying handle and the two latches on the case's front edge. */}
        <path className="stroke-outline-variant" d="M138 124V130A4 4 0 0 0 142 134H178A4 4 0 0 0 182 130V124" fill="none" strokeWidth="3" />
        <rect className="fill-outline-variant" x="84" y="119" width="18" height="10" rx="2" />
        <rect className="fill-outline-variant" x="218" y="119" width="18" height="10" rx="2" />

        {/* The case shell, and the foam lining inside it. */}
        <rect className="fill-surface-container-highest stroke-outline-variant" x="50" y="12" width="220" height="112" rx="12" strokeWidth="1" />
        <rect className="fill-surface-container stroke-outline-variant/60" x="60" y="22" width="200" height="92" rx="6" strokeWidth="1" />

        {/* The empty cut-outs for a standing lens, a battery and a long lens. */}
        <g className="fill-surface-container-lowest stroke-outline-variant" strokeWidth="1">
          <circle cx="176" cy="52" r="20" />
          <rect x="156" y="82" width="40" height="20" rx="4" />
          <rect x="212" y="32" width="34" height="70" rx="8" />
        </g>
        {/* Faint rings where the glass of each lens would sit. */}
        <g className="stroke-outline/40" fill="none" strokeWidth="1">
          <circle cx="176" cy="52" r="12" />
          <circle cx="229" cy="49" r="10" />
        </g>

        {/* The camera's cut-out: a dashed lens marks the camera not added yet. */}
        <path className="fill-surface-container-lowest" d={CAMERA_CUT_OUT_OUTLINE} />
        <g className="fill-primary-container/10 stroke-primary" strokeWidth="1.5" strokeDasharray="3 3" strokeLinecap="round">
          <circle cx="108" cy="70" r="14" />
        </g>
        <circle className="fill-primary/60" cx="130" cy="54" r="2" />

        <motion.path
          className="stroke-primary-container"
          d={CAMERA_CUT_OUT_OUTLINE}
          fill="none"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          style={{ pathLength: cameraOutlineDrawnFraction }}
        />
      </g>
    </svg>
  )
}
