import { Collapsible } from "./Collapsible.tsx"
import { ErrorMessage } from "./ErrorMessage.tsx"

type AnimatedErrorMessageProps = {
  // The failure to show, or null when there is none. A message that arrives
  // grows open and one that is cleared collapses, so the content below it
  // slides instead of jumping.
  message: string | null
  onRetry?: () => void
  // Space above the message, such as `pt-6`. It is padding inside the animated
  // box, so it grows and shrinks with the message; a gap on the parent would
  // appear all at once.
  topSpacingClassName?: string
}

// `ErrorMessage` inside a `Collapsible`, for a page that raises and clears a
// failure while it is on screen, such as a refused save. The collapsing message
// keeps the text it had, so it does not go blank while it closes.
export function AnimatedErrorMessage({ message, onRetry, topSpacingClassName }: AnimatedErrorMessageProps) {
  return (
    <Collapsible isOpen={message !== null}>
      {message === null ? null : (
        <div className={topSpacingClassName}>
          <ErrorMessage message={message} onRetry={onRetry} />
        </div>
      )}
    </Collapsible>
  )
}
