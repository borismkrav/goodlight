import { useEffect } from "react"

type UseCloseOnEscapeOptions = {
  // False while Escape must do nothing, such as a menu that is shut or a
  // dialog that is saving and must not close yet.
  isActive?: boolean
  onClose: () => void
}

// Calls `onClose` when Escape is pressed anywhere on the page, while `isActive`
// is true. An event that another handler already dealt with is skipped: a
// dropdown inside a dialog uses Escape to close its own list and marks the event
// as handled, so the dialog stays open then and closes on the next Escape.
export function useCloseOnEscape({ isActive = true, onClose }: UseCloseOnEscapeOptions): void {
  useEffect(() => {
    if (!isActive) {
      return
    }
    function closeOnEscape(keyEvent: KeyboardEvent) {
      if (keyEvent.key === "Escape" && !keyEvent.defaultPrevented) {
        onClose()
      }
    }
    document.addEventListener("keydown", closeOnEscape)
    return () => {
      document.removeEventListener("keydown", closeOnEscape)
    }
  }, [isActive, onClose])
}
