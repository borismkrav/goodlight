import { useEffect, useRef } from "react"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

type ErrorMessageProps = {
  message: string
  onRetry?: () => void
}

// Every screen shows a failure through this callout. A page that can repeat
// the failed action passes `onRetry`. A failure with no repeatable action
// leaves the button off, so the control is never a no-op.
//
// When the browser reports that the connection is back (its `online` event,
// which only fires after it was offline), a callout with `onRetry` presses it
// once by itself. A screen that failed while offline then recovers without a
// click or a reload, on every screen at once, because they all show their
// failure here.
export function ErrorMessage({ message, onRetry }: ErrorMessageProps) {
  const onRetryRef = useRef(onRetry)
  useEffect(() => {
    onRetryRef.current = onRetry
  })
  useEffect(() => {
    function retryWhenBackOnline() {
      onRetryRef.current?.()
    }
    window.addEventListener("online", retryWhenBackOnline)
    return () => {
      window.removeEventListener("online", retryWhenBackOnline)
    }
  }, [])

  return (
    <div
      role="alert"
      className="flex items-center justify-between gap-3 rounded-shape-sm border border-error/20 bg-error-container/20 px-4 py-3 shadow-raised backdrop-blur-sm"
    >
      <div className="flex min-w-0 items-center gap-3">
        <MaterialIcon size="md" name="error" className="shrink-0 text-error" />
        <span className="text-body-md font-medium text-error">{message}</span>
      </div>
      {onRetry ? (
        <HoverTooltip label="Try this action again">
          <Button
            type="button"
            onClick={onRetry}
            className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-shape-sm border border-error/30 bg-transparent px-3 py-1 text-label-md text-error transition-colors hover:border-error/50 hover:bg-error/10 hover:text-on-error-container"
          >
            <MaterialIcon size="xs" name="refresh" />
            <span>Retry</span>
          </Button>
        </HoverTooltip>
      ) : null}
    </div>
  )
}
