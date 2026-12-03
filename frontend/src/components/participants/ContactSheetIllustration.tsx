import { motion } from "motion/react"
import { useLineDrawnOnAppear } from "../../hooks/useLineDrawnOnAppear.ts"

// The drawing on the empty Contacts page: a strip of 35mm film with portraits
// in its frames, one frame still empty, and an amber pencil loop around the
// empty frame. A photographer prints a strip like this as a "contact sheet"
// and circles the frame to keep, so the drawing says "contacts" and points at
// the place the first contact will go.
//
// Every number below is a coordinate in the drawing's own 320 x 140 units,
// not a size on the page. The page size comes from the classes on the `<svg>`.

// The strip is drawn wider than the drawing on both sides, so its two ends
// are cut off and fade out instead of showing where the film stops.
const FILM_STRIP_LEFT = -40
const FILM_STRIP_WIDTH = 400
const FILM_STRIP_TOP = 30
const FILM_STRIP_HEIGHT = 80

// A 35mm frame is 3 wide to 2 high and has 8 sprocket holes along each edge.
const FRAME_WIDTH = 72
const FRAME_HEIGHT = 48
const FRAME_TOP = 46
const FRAME_PITCH = 82
const SPROCKET_HOLES_PER_FRAME = 8
const SPROCKET_HOLE_PITCH = FRAME_PITCH / SPROCKET_HOLES_PER_FRAME
const SPROCKET_HOLE_WIDTH = 5.5
const SPROCKET_HOLE_HEIGHT = 6
const SPROCKET_HOLE_ROW_TOPS: readonly number[] = [35, 99]

// The left edge of each of the five frames. The third one is the empty frame
// in the middle of the drawing; the first and last are cut off by the edges.
const EMPTY_FRAME_LEFT = 124
const FRAME_LEFTS: readonly number[] = [-2, -1, 0, 1, 2].map(
  (framesFromMiddle) => EMPTY_FRAME_LEFT + framesFromMiddle * FRAME_PITCH,
)

const SPROCKET_HOLE_COUNT = Math.ceil(FILM_STRIP_WIDTH / SPROCKET_HOLE_PITCH)
const SPROCKET_HOLE_LEFTS: readonly number[] = Array.from(
  { length: SPROCKET_HOLE_COUNT },
  (_, holeIndex) => FILM_STRIP_LEFT + 2 + holeIndex * SPROCKET_HOLE_PITCH,
)

// The shoulders of a person, as a rounded hill that ends on the bottom edge
// of a frame. It is drawn around x = 0, and each portrait moves it sideways.
const SHOULDERS_OUTLINE = "M-20 94C-20 80-11 75 0 75C11 75 20 80 20 94Z"
const SHOULDERS_OPEN_OUTLINE = "M-20 94C-20 80-11 75 0 75C11 75 20 80 20 94"

// The pencil loop around the empty frame. It goes around once and then
// continues over its own start, the way a loop drawn by hand overlaps.
const PENCIL_LOOP_OUTLINE =
  "M118 50C128 30 188 26 204 48C218 68 206 100 166 105C128 109 104 92 110 66C114 48 136 36 162 35C178 34.5 192 39 200 46"

/**
 * Draws the film strip for the empty Contacts page and traces the pencil loop.
 *
 * `useLineDrawnOnAppear` traces the loop once each time the drawing appears,
 * and shows it complete from the start when the operating system asks for
 * reduced motion. The drawing is decoration, so screen readers skip it.
 */
export function ContactSheetIllustration() {
  const pencilLoopDrawnFraction = useLineDrawnOnAppear()

  return (
    <svg viewBox="0 0 320 140" aria-hidden="true" className="h-36 w-80 max-w-full mask-x-from-70%">
      <g transform="rotate(-4 160 70)">
        <rect
          className="fill-surface-container-highest stroke-outline-variant"
          x={FILM_STRIP_LEFT}
          y={FILM_STRIP_TOP}
          width={FILM_STRIP_WIDTH}
          height={FILM_STRIP_HEIGHT}
          strokeWidth="1"
        />
        {SPROCKET_HOLE_ROW_TOPS.map((rowTop) =>
          SPROCKET_HOLE_LEFTS.map((holeLeft) => (
            <rect
              key={`${rowTop}-${holeLeft}`}
              className="fill-surface"
              x={holeLeft}
              y={rowTop}
              width={SPROCKET_HOLE_WIDTH}
              height={SPROCKET_HOLE_HEIGHT}
              rx="1.5"
            />
          )),
        )}
        {FRAME_LEFTS.map((frameLeft) => (
          <rect
            key={frameLeft}
            className={
              frameLeft === EMPTY_FRAME_LEFT
                ? "fill-surface-container-lowest stroke-primary-container/50"
                : "fill-surface-container-lowest"
            }
            x={frameLeft}
            y={FRAME_TOP}
            width={FRAME_WIDTH}
            height={FRAME_HEIGHT}
            rx="2"
            strokeWidth="1"
          />
        ))}

        {/* One person in the frame to the left of the empty one. */}
        <g className="fill-outline/50">
          <circle cx="78" cy="64" r="8" />
          <path d={SHOULDERS_OUTLINE} transform="translate(78 0)" />
        </g>

        {/* Two people in the frame to the right: one in front, one behind. */}
        <g className="fill-outline/30">
          <circle cx="254" cy="61" r="7" />
          <path d={SHOULDERS_OUTLINE} transform="translate(254 -3)" />
        </g>
        <g className="fill-outline/60">
          <circle cx="232" cy="66" r="7.5" />
          <path d={SHOULDERS_OUTLINE} transform="translate(232 2)" />
        </g>

        {/* The empty frame: only the dashed outline of a person not added yet. */}
        <g className="fill-primary-container/10 stroke-primary" strokeWidth="1.5" strokeDasharray="3 3" strokeLinecap="round">
          <circle cx="160" cy="64" r="8" />
          <path d={SHOULDERS_OPEN_OUTLINE} transform="translate(160 0)" />
        </g>

        <motion.path
          className="stroke-primary-container"
          d={PENCIL_LOOP_OUTLINE}
          fill="none"
          strokeWidth="2.5"
          strokeLinecap="round"
          style={{ pathLength: pencilLoopDrawnFraction }}
        />
      </g>
    </svg>
  )
}
