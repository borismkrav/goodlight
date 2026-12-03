import { motion, useReducedMotion, useTransform } from "motion/react"
import type { MotionValue, ValueAnimationTransition } from "motion/react"
import { useLoopingMotionValue } from "../../../hooks/useLoopingMotionValue.ts"

// The drawing is 240 x 240 units, and `className` on the `svg` scales it.
// Everything below is placed in those units: the note is a 120 x 150 sheet with
// its top left corner at (60, 40).

// How long one pass of the writing lasts, from the first stroke to the fade.
const WRITING_CYCLE_SECONDS = 8

// The writing is one value that runs from 0 to 1 and starts over. Each line, the
// pencil, and the fade are all read from it at a point between 0 and 1, so the
// pencil is always exactly where the newest ink is.
const WRITING_PROGRESS_KEYFRAMES = [0, 1]
const WRITING_PROGRESS_TRANSITION: ValueAnimationTransition<number> = {
  duration: WRITING_CYCLE_SECONDS,
  ease: "linear",
  repeat: Infinity,
}

// What a person who prefers reduced motion sees: a finished note, with every
// line written and the pencil hidden.
const FINISHED_NOTE_PROGRESS = 0.8

// The ink fades out between these two points so the next pass starts on an empty
// note. At the end of the pass every line is 0 long and invisible, so the jump
// back to 0 cannot be seen.
const FADE_OUT_START_PROGRESS = 0.88
const FADE_OUT_END_PROGRESS = 0.97

// The note rises and falls, and leans a little to each side.
const FLOAT_HEIGHT_KEYFRAMES = [0, -8, 0]
const FLOAT_HEIGHT_TRANSITION: ValueAnimationTransition<number> = {
  duration: 4,
  ease: "easeInOut",
  repeat: Infinity,
}
const TILT_DEGREES_KEYFRAMES = [-2, 2, -2]
const TILT_TRANSITION: ValueAnimationTransition<number> = {
  duration: 6,
  ease: "easeInOut",
  repeat: Infinity,
}

// How the shadow under the note reacts: the higher the note, the smaller and
// lighter its shadow.
const FLOAT_HEIGHT_RANGE = [-8, 0]
const SHADOW_WIDTH_SCALE_RANGE = [0.8, 1]

// A sparkle grows from nothing to full size and shrinks back while it turns,
// then waits before it twinkles again.
const SPARKLE_PROGRESS_KEYFRAMES = [0, 1]
const SPARKLE_TRANSITION: ValueAnimationTransition<number> = {
  duration: 2.4,
  ease: "easeInOut",
  repeat: Infinity,
  repeatDelay: 1.6,
}
const SPARKLE_HALF_GROWN_PROGRESS = 0.5
const SPARKLE_TURN_DEGREES = 90

// A four-pointed star, 18 units wide, centered on (0, 0) so it grows and turns
// around its middle.
const SPARKLE_OUTLINE = "M0 -9 Q1.5 -1.5 9 0 Q1.5 1.5 0 9 Q-1.5 1.5 -9 0 Q-1.5 -1.5 0 -9 Z"

// The sheet with its folded bottom right corner, and the flap that folds over.
const NOTE_SHEET_OUTLINE = "M68 40 H172 A8 8 0 0 1 180 48 V160 L150 190 H68 A8 8 0 0 1 60 182 V48 A8 8 0 0 1 68 40 Z"
const NOTE_FOLDED_FLAP_OUTLINE = "M180 160 H158 A8 8 0 0 0 150 168 V190 Z"

// The strokes the pencil writes. `writeStartProgress` and `writeEndProgress`
// are the points of the writing cycle between which the stroke is drawn; they
// are in order, one after another, with a short gap while the pencil moves to
// the next stroke.
const NOTE_STROKES = [
  { name: "heading", outline: "M80 76 H140", writeStartProgress: 0.04, writeEndProgress: 0.18, strokeWidth: 5, className: "stroke-primary-container" },
  { name: "first text line", outline: "M80 100 H160", writeStartProgress: 0.2, writeEndProgress: 0.36, strokeWidth: 3, className: "stroke-on-surface-variant/60" },
  { name: "second text line", outline: "M80 116 H132", writeStartProgress: 0.37, writeEndProgress: 0.47, strokeWidth: 3, className: "stroke-on-surface-variant/60" },
  { name: "checkbox", outline: "M80 137 H94 V151 H80 Z", writeStartProgress: 0.48, writeEndProgress: 0.52, strokeWidth: 2, className: "stroke-tertiary" },
  { name: "checklist text line", outline: "M102 144 H158", writeStartProgress: 0.53, writeEndProgress: 0.62, strokeWidth: 3, className: "stroke-on-surface-variant/60" },
  { name: "checkmark", outline: "M83.5 144.5 L86.5 147.5 L91.5 140.5", writeStartProgress: 0.64, writeEndProgress: 0.72, strokeWidth: 2.5, className: "stroke-tertiary" },
] as const

// Where the pencil tip is at each point of the writing cycle. The two lists line
// up by position: the first x and y belong to the first progress value. Each
// stretch of ink above is followed exactly, and the short stretches between them
// are the pencil moving to the start of the next stroke.
const PENCIL_PROGRESS_STOPS = [0, 0.04, 0.18, 0.2, 0.36, 0.37, 0.47, 0.48, 0.49, 0.5, 0.51, 0.52, 0.53, 0.62, 0.64, 0.667, 0.72, 1]
const PENCIL_TIP_X_STOPS = [80, 80, 140, 80, 160, 80, 132, 80, 94, 94, 80, 80, 102, 158, 83.5, 86.5, 91.5, 91.5]
const PENCIL_TIP_Y_STOPS = [76, 76, 76, 100, 100, 116, 116, 137, 137, 151, 151, 137, 144, 144, 144.5, 147.5, 140.5, 140.5]

// The pencil shows while it writes and is hidden before the first stroke and
// after the last one.
const PENCIL_VISIBLE_PROGRESS_STOPS = [0.02, 0.04, 0.72, 0.74]
const PENCIL_VISIBLE_OPACITY_STOPS = [0, 1, 1, 0]

// The sparkles around the note. `sizeScale` is how large each one grows, and
// `startDelaySeconds` makes them twinkle one after another.
const NOTE_SPARKLES = [
  { name: "upper left", centerX: 38, centerY: 74, sizeScale: 1, startDelaySeconds: 0, className: "fill-primary-container" },
  { name: "upper right", centerX: 204, centerY: 56, sizeScale: 1.4, startDelaySeconds: 0.9, className: "fill-tertiary" },
  { name: "lower right", centerX: 200, centerY: 176, sizeScale: 0.8, startDelaySeconds: 1.7, className: "fill-primary-container" },
  { name: "lower left", centerX: 34, centerY: 156, sizeScale: 0.7, startDelaySeconds: 2.5, className: "fill-tertiary" },
] as const

type WrittenStrokeProps = {
  writingProgress: MotionValue<number>
  outline: string
  writeStartProgress: number
  writeEndProgress: number
  strokeWidth: number
  className: string
}

// One line of ink. It is drawn from its start to its end between its two points
// of the writing cycle, stays while the note holds still, and fades with the
// rest of the ink at the end. It is invisible until its own turn, because a
// zero length line with round ends would still show as a dot. Each line is its
// own component because each one needs its own transformed values, and a hook
// cannot be called inside the `map` that lists the strokes.
function WrittenStroke({
  writingProgress,
  outline,
  writeStartProgress,
  writeEndProgress,
  strokeWidth,
  className,
}: WrittenStrokeProps) {
  const drawnFraction = useTransform(writingProgress, [writeStartProgress, writeEndProgress], [0, 1])
  const inkOpacity = useTransform(
    writingProgress,
    [writeStartProgress, writeStartProgress + 0.005, FADE_OUT_START_PROGRESS, FADE_OUT_END_PROGRESS],
    [0, 1, 1, 0],
  )
  return (
    <motion.path
      d={outline}
      fill="none"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      style={{ pathLength: drawnFraction, opacity: inkOpacity }}
    />
  )
}

// The pencil that writes. Its tip sits on (0, 0) of its own group, so moving the
// group to a point puts the tip on that point; the pencil is then turned so it
// leans to the right like a hand writing.
function NotePencil({ writingProgress }: { writingProgress: MotionValue<number> }) {
  const pencilTipX = useTransform(writingProgress, PENCIL_PROGRESS_STOPS, PENCIL_TIP_X_STOPS)
  const pencilTipY = useTransform(writingProgress, PENCIL_PROGRESS_STOPS, PENCIL_TIP_Y_STOPS)
  const pencilOpacity = useTransform(writingProgress, PENCIL_VISIBLE_PROGRESS_STOPS, PENCIL_VISIBLE_OPACITY_STOPS)
  return (
    <motion.g style={{ x: pencilTipX, y: pencilTipY, opacity: pencilOpacity }}>
      <g transform="rotate(40)">
        <path className="fill-primary-fixed" d="M0 0 L-3 -8 H3 Z" />
        <path className="fill-on-surface" d="M0 0 L-1.1 -3 H1.1 Z" />
        <rect className="fill-primary-container" x="-3" y="-30" width="6" height="22" />
        <rect className="fill-outline" x="-3" y="-34" width="6" height="4" />
        <rect className="fill-error" x="-3" y="-38" width="6" height="4" rx="1.5" />
      </g>
    </motion.g>
  )
}

type NoteSparkleProps = {
  centerX: number
  centerY: number
  sizeScale: number
  startDelaySeconds: number
  className: string
  isLooping: boolean
}

// One sparkle that twinkles on its own schedule: it grows from nothing, turns a
// quarter turn, and shrinks away. A person who prefers reduced motion sees it
// half grown and still. It is its own component because each sparkle needs its
// own looping value.
function NoteSparkle({ centerX, centerY, sizeScale, startDelaySeconds, className, isLooping }: NoteSparkleProps) {
  const sparkleProgress = useLoopingMotionValue({
    restingValue: SPARKLE_HALF_GROWN_PROGRESS,
    loopKeyframes: SPARKLE_PROGRESS_KEYFRAMES,
    loopTransition: SPARKLE_TRANSITION,
    startDelaySeconds,
    isLooping,
  })
  const sparkleScale = useTransform(sparkleProgress, [0, SPARKLE_HALF_GROWN_PROGRESS, 1], [0, sizeScale, 0])
  const sparkleTurnDegrees = useTransform(sparkleProgress, [0, 1], [0, SPARKLE_TURN_DEGREES])
  return (
    <g transform={`translate(${centerX} ${centerY})`}>
      <motion.path className={className} d={SPARKLE_OUTLINE} style={{ scale: sparkleScale, rotate: sparkleTurnDegrees }} />
    </g>
  )
}

// A playful picture for the Notes tab while the plan has no notes: a taped,
// dog-eared note floats and leans, and a pencil writes a heading, some text and
// a ticked checklist item on it, then the ink fades and the pencil starts over.
// It replaces text and a button because the note rail beside it already has the
// New note button, so the picture only has to make the empty space feel alive.
// It is decoration, so it is hidden from screen readers; the rail says "No
// notes yet." When the operating system asks for reduced motion, nothing moves
// and the note is shown finished, because a looping animation can be
// uncomfortable for some people.
export function AnimatedNoteIllustration({ className }: { className: string }) {
  const prefersReducedMotion = useReducedMotion()
  const isLooping = !prefersReducedMotion
  const writingProgress = useLoopingMotionValue({
    restingValue: FINISHED_NOTE_PROGRESS,
    loopKeyframes: WRITING_PROGRESS_KEYFRAMES,
    loopTransition: WRITING_PROGRESS_TRANSITION,
    startDelaySeconds: 0,
    isLooping,
  })
  const floatHeight = useLoopingMotionValue({
    restingValue: 0,
    loopKeyframes: FLOAT_HEIGHT_KEYFRAMES,
    loopTransition: FLOAT_HEIGHT_TRANSITION,
    startDelaySeconds: 0,
    isLooping,
  })
  const tiltDegrees = useLoopingMotionValue({
    restingValue: 0,
    loopKeyframes: TILT_DEGREES_KEYFRAMES,
    loopTransition: TILT_TRANSITION,
    startDelaySeconds: 0,
    isLooping,
  })
  const shadowWidthScale = useTransform(floatHeight, FLOAT_HEIGHT_RANGE, SHADOW_WIDTH_SCALE_RANGE)

  return (
    <svg viewBox="0 0 240 240" aria-hidden="true" className={className}>
      <motion.ellipse
        className="fill-on-surface"
        cx="120"
        cy="214"
        rx="56"
        ry="7"
        fillOpacity="0.14"
        style={{ scaleX: shadowWidthScale }}
      />
      {NOTE_SPARKLES.map((sparkle) => (
        <NoteSparkle
          key={sparkle.name}
          centerX={sparkle.centerX}
          centerY={sparkle.centerY}
          sizeScale={sparkle.sizeScale}
          startDelaySeconds={sparkle.startDelaySeconds}
          className={sparkle.className}
          isLooping={isLooping}
        />
      ))}
      <motion.g style={{ y: floatHeight, rotate: tiltDegrees }}>
        <path className="fill-surface-container-high stroke-primary-container" strokeWidth="2" strokeLinejoin="round" d={NOTE_SHEET_OUTLINE} />
        <path className="fill-primary-container/30 stroke-primary-container" strokeWidth="2" strokeLinejoin="round" d={NOTE_FOLDED_FLAP_OUTLINE} />
        <rect className="fill-primary-container/60" x="96" y="32" width="48" height="16" rx="2" transform="rotate(-4 120 40)" />
        {NOTE_STROKES.map((stroke) => (
          <WrittenStroke
            key={stroke.name}
            writingProgress={writingProgress}
            outline={stroke.outline}
            writeStartProgress={stroke.writeStartProgress}
            writeEndProgress={stroke.writeEndProgress}
            strokeWidth={stroke.strokeWidth}
            className={stroke.className}
          />
        ))}
        <NotePencil writingProgress={writingProgress} />
      </motion.g>
    </svg>
  )
}
