import { AnimatePresence, motion } from "motion/react"
import { MOTION_DURATION_SHORT_SECONDS, MOTION_EASE_STANDARD } from "../../motionTokens.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { useDurationSecondsUnlessReducedMotion } from "../../hooks/useDurationSecondsUnlessReducedMotion.ts"

type ArchivedChipProps = {
  // True while the contact is archived. The chip pops in when it turns true and
  // out when it turns false, so archiving a contact from its menu is visible
  // where the contact is drawn.
  isArchived: boolean
}

// The "Archived" label on a contact's card, row, or details dialog. It has the
// same look as the Archived badge on a gear card, so the two pages mark archived
// things alike. It draws nothing while `isArchived` is false, so a caller does
// not need its own condition. A contact that is already archived when the page
// loads shows the chip at once, because `initial={false}` skips the entrance
// for what is there on the first render.
export function ArchivedChip({ isArchived }: ArchivedChipProps) {
  const durationSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_SHORT_SECONDS)
  return (
    <AnimatePresence initial={false}>
      {isArchived ? (
        <motion.span
          key="archived-chip"
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.8 }}
          transition={{ duration: durationSeconds, ease: MOTION_EASE_STANDARD }}
          className="inline-flex shrink-0 items-center gap-1 rounded-shape-xs bg-surface-variant/70 px-2 py-1 text-label-md text-outline"
        >
          <MaterialIcon size="xs" name="inventory_2" />
          Archived
        </motion.span>
      ) : null}
    </AnimatePresence>
  )
}
