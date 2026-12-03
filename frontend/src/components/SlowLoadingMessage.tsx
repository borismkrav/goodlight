import { useSlowLoadingMessage } from "../hooks/useSlowLoadingMessage.ts"

type SlowLoadingMessageProps = {
  className?: string
}

// The line of text under a loading indicator that appears when the wait is
// long or the browser is offline. The `<p>` is in the page from the start and
// only its text changes, because a screen reader announces text added to a
// live region that already exists, and ignores a region added together with
// its text.
export function SlowLoadingMessage({ className = "" }: SlowLoadingMessageProps) {
  const message = useSlowLoadingMessage()
  return (
    <p aria-live="polite" className={`text-body-md text-on-surface-variant ${className}`}>
      {message}
    </p>
  )
}
