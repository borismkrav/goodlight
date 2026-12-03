import { AnimatePresence, motion } from "motion/react"
import type { ReactNode } from "react"
import { MOTION_DURATION_LONG_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

type FadeOutProps = {
  // True while the content is on screen. When it turns false the content fades
  // out and is then removed.
  isVisible: boolean
  fadeOutSeconds: number
  children: ReactNode
}

// Fades any content out when `isVisible` turns false, instead of removing it at
// once. React alone removes an element the moment it stops being rendered, so
// no exit animation can play. `AnimatePresence` from `motion` holds the old
// element on screen until its exit animation ends. The height shrinks to 0 while
// the content fades, so whatever is below slides up and does not jump.
//
// Wrap anything: `<FadeOut isVisible={show} fadeOutSeconds={0.8}><Banner /></FadeOut>`.
// The content shown during the fade is what was rendered last while visible.
// With reduced motion asked for by the operating system, the content
// disappears at once.
export function FadeOut({ isVisible, fadeOutSeconds, children }: FadeOutProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(fadeOutSeconds)
  return (
    <AnimatePresence initial={false}>
      {isVisible ? (
        <motion.div
          key="fade-out-content"
          exit={{ opacity: 0, height: 0 }}
          transition={{ duration: durationSeconds, ease: MOTION_EASE_STANDARD }}
        >
          {children}
        </motion.div>
      ) : null}
    </AnimatePresence>
  )
}

type FadeListProps = {
  children: ReactNode
}

// Wrap a list of `FadeListItem`s in this. An item that is no longer rendered
// stays on screen until its fade ends. An item added later fades in.
// `initial={false}` keeps the items already there when the list first shows
// from fading in, so opening the page does not fade the whole list.
export function FadeList({ children }: FadeListProps) {
  return <AnimatePresence initial={false}>{children}</AnimatePresence>
}

type FadeListItemProps = {
  fadeSeconds: number
  // `li` for a row inside a `ul`; `div` everywhere else.
  element: "div" | "li"
  className?: string
  children: ReactNode
}

// One row or card of a `FadeList`. It needs its own `key`. Like `FadeOut`, it
// fades and grows or shrinks its height as it arrives or leaves, so the rows
// below slide instead of jumping. `overflow: hidden` is set only while it
// animates, so menus that hang outside the item are not clipped the rest of
// the time.
export function FadeListItem({ fadeSeconds, element, className, children }: FadeListItemProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(fadeSeconds)
  const MotionElement = element === "li" ? motion.li : motion.div
  return (
    <MotionElement
      className={className}
      initial={{ opacity: 0, height: 0, overflow: "hidden" }}
      animate={{ opacity: 1, height: "auto", transitionEnd: { overflow: "visible" } }}
      exit={{ opacity: 0, height: 0, overflow: "hidden" }}
      transition={{ duration: durationSeconds, ease: MOTION_EASE_STANDARD }}
    >
      {children}
    </MotionElement>
  )
}

// Plan rows, plan cards, and sidebar plans fade for this long when they leave
// the list (archived or deleted) and when they join it (shown again).
export const PLAN_FADE_DURATION_SECONDS = MOTION_DURATION_LONG_SECONDS
