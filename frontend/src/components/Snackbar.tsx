import { AnimatePresence, motion } from "motion/react"
import { useCallback, useEffect, useState, type ReactNode } from "react"
import { Button } from "./Button.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { SnackbarContext, type SnackbarNotice } from "../contexts/snackbarContext.ts"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_EMPHASIZED } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

// How long a success notice stays before it slides away. Long enough to read
// "Changes saved" after looking down from the control that was clicked.
const SUCCESS_SNACKBAR_DURATION_MS = 4000
// How long a success notice with an action, such as Undo, stays. A person who
// reads the screen through a magnifier needs time to find the notice, read it,
// and reach the button; four seconds was gone before they could.
const SUCCESS_SNACKBAR_WITH_ACTION_DURATION_MS = 10000

// How long a success notice stays before it slides away.
function successSnackbarDurationMs(notice: SnackbarNotice): number {
  return notice.action === undefined ? SUCCESS_SNACKBAR_DURATION_MS : SUCCESS_SNACKBAR_WITH_ACTION_DURATION_MS
}

const SNACKBAR_SLIDE_SECONDS = MOTION_DURATION_MEDIUM_SECONDS

// A cubic-bezier curve that starts fast and settles gently, so the notice
// arrives quickly without stopping abruptly.
const SNACKBAR_EASE = MOTION_EASE_EMPHASIZED

// The notice on screen, numbered so a second "Changes saved" right after the
// first counts as a new notice: it slides in again and restarts its timer.
type ShownSnackbarNotice = {
  noticeNumber: number
  notice: SnackbarNotice
}

type SnackbarProviderProps = {
  children: ReactNode
}

// Holds the one snackbar notice the app shows and draws it in the
// bottom-right corner. It wraps the router in `App.tsx`, above every page, so
// a notice raised just before the person leaves a page, such as a settings
// save sent on the way out, is still shown on the next page. A new notice
// replaces the one on screen instead of stacking, because only the latest
// outcome matters to the person. Pages call `useShowSnackbar` to raise one.
// While the pointer is over a success notice or the keyboard focus is in it,
// the notice is held and does not leave; when it is let go, its time starts
// again, so nobody loses a notice while reading it or reaching for Undo.
export function SnackbarProvider({ children }: SnackbarProviderProps) {
  const [shownNotice, setShownNotice] = useState<ShownSnackbarNotice | null>(null)
  const [isHeld, setIsHeld] = useState(false)

  const showSnackbar = useCallback((notice: SnackbarNotice) => {
    setShownNotice((previousNotice) => ({
      noticeNumber: (previousNotice?.noticeNumber ?? 0) + 1,
      notice,
    }))
    // A new notice starts unheld, even when it replaced one the pointer was over:
    // its card is new, and it would otherwise never leave.
    setIsHeld(false)
  }, [])

  const dismissSnackbar = useCallback(() => {
    setShownNotice(null)
    setIsHeld(false)
  }, [])

  useEffect(() => {
    if (shownNotice === null || shownNotice.notice.tone !== "success" || isHeld) {
      return
    }
    const dismissTimeoutId = window.setTimeout(dismissSnackbar, successSnackbarDurationMs(shownNotice.notice))
    return () => {
      window.clearTimeout(dismissTimeoutId)
    }
  }, [shownNotice, isHeld, dismissSnackbar])

  return (
    <SnackbarContext.Provider value={showSnackbar}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed right-6 bottom-6 layer-snackbar flex flex-col items-end"
      >
        <AnimatePresence>
          {shownNotice === null ? null : (
            <SnackbarCard
              key={shownNotice.noticeNumber}
              notice={shownNotice.notice}
              isHeld={isHeld}
              onHoldChange={setIsHeld}
              onDismiss={dismissSnackbar}
            />
          )}
        </AnimatePresence>
      </div>
    </SnackbarContext.Provider>
  )
}

type SnackbarCardProps = {
  notice: SnackbarNotice
  // True while the pointer is over the card or the focus is in it.
  isHeld: boolean
  onHoldChange: (isHeld: boolean) => void
  onDismiss: () => void
}

// One notice: a tone icon, the message, the optional action, and a close
// button. A success notice draws a thin line along its bottom edge that
// shrinks over its duration (`successSnackbarDurationMs`), so the person can
// see how long it will stay. While the card is held the line stays full. An error has no line because it stays until closed. With
// reduced motion asked for by the operating system, the card appears and
// leaves without sliding.
function SnackbarCard({ notice, isHeld, onHoldChange, onDismiss }: SnackbarCardProps) {
  const slideSeconds = useDurationSecondsUnlessReducedMotion(SNACKBAR_SLIDE_SECONDS)
  const isSuccess = notice.tone === "success"

  return (
    <motion.div
      initial={{ opacity: 0, y: 16, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: 8, scale: 0.98 }}
      transition={{ duration: slideSeconds, ease: SNACKBAR_EASE }}
      className="pointer-events-auto relative flex max-w-md min-w-72 items-center gap-3 overflow-hidden rounded-shape-md bg-surface-container-highest py-3 pr-2 pl-3 text-on-surface shadow-floating ring-1 ring-outline-variant/40"
      onMouseEnter={() => onHoldChange(true)}
      onMouseLeave={() => onHoldChange(false)}
      onFocus={() => onHoldChange(true)}
      onBlur={() => onHoldChange(false)}
    >
      <MaterialIcon
        size="md"
        name={isSuccess ? "check_circle" : "error"}
        className={`shrink-0 ${isSuccess ? "text-tertiary" : "text-error"}`}
      />
      <span role={isSuccess ? undefined : "alert"} className="min-w-0 flex-1 text-body-md font-medium">
        {notice.message}
      </span>
      {notice.action === undefined ? null : (
        <Button
          type="button"
          onClick={() => {
            notice.action?.onClick()
            onDismiss()
          }}
          className="shrink-0 cursor-pointer rounded-shape-sm px-3 h-control-md text-label-lg font-semibold text-primary transition-colors hover:bg-surface-container-high"
        >
          {notice.action.label}
        </Button>
      )}
      <Button
        type="button"
        aria-label="Dismiss"
        onClick={onDismiss}
        className="flex size-control-sm shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface"
      >
        <MaterialIcon size="sm" name="close" />
      </Button>
      {isSuccess ? (
        <motion.span
          key={isHeld ? "held" : "running"}
          aria-hidden="true"
          initial={{ scaleX: 1 }}
          animate={{ scaleX: isHeld ? 1 : 0 }}
          transition={{ duration: successSnackbarDurationMs(notice) / 1000, ease: "linear" }}
          className="absolute bottom-0 left-0 h-0.5 w-full origin-left bg-tertiary/60"
        />
      ) : null}
    </motion.div>
  )
}
