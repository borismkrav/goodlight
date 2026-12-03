import { motion } from "motion/react"
import type { ReactNode, Ref } from "react"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

type SlidingListItemProps = {
  // `AnimatePresence mode="popLayout"` measures the item through this ref, so it
  // has to reach the DOM element.
  ref?: Ref<HTMLDivElement>
  // The layout classes of the grid cell or row, such as `flex` for a grid cell
  // whose card must fill the cell.
  className?: string
  children: ReactNode
}

// One card or row of a list that changes while it is on screen: a search, a
// filter, a new sort order, an add, a delete, or a switch between cards and
// rows. The item fades and scales in when it joins the list and out when it
// leaves. `layout="position"` makes every item that stays slide to its new
// place, instead of jumping, when the others come and go or the order changes.
// Only the position is animated, never the size, so the text inside the item is
// not stretched on the way.
//
// Render the items inside `<AnimatePresence mode="popLayout" initial={false}>`
// with a stable `key` per item, and give the list's container `position:
// relative`. `popLayout` takes a leaving item out of the flow at once, so the
// others slide into its place while it fades. With reduced motion asked for by
// the operating system, items appear, leave, and move at once.
export function SlidingListItem({ ref, className, children }: SlidingListItemProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  return (
    <motion.div
      ref={ref}
      layout="position"
      className={className}
      initial={{ opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.96 }}
      transition={{ duration: durationSeconds, ease: MOTION_EASE_STANDARD }}
    >
      {children}
    </motion.div>
  )
}
