import { createContext, useContext } from "react"

// "success" confirms a change was stored and hides itself after a few
// seconds; "error" says it was not, and stays until the person closes it or
// a newer notice replaces it, so a failure is never missed.
export type SnackbarTone = "success" | "error"

// The one button a snackbar may carry, such as Retry after a failed save.
export type SnackbarAction = {
  label: string
  onClick: () => void
}

export type SnackbarNotice = {
  tone: SnackbarTone
  message: string
  action?: SnackbarAction
}

// Shows a short notice in the bottom-right corner of every page.
// `SnackbarProvider` in `Snackbar.tsx` holds the one notice on screen and
// provides the function that replaces it, so any page or field can report
// that a change was saved without drawing its own banner.
export const SnackbarContext = createContext<((notice: SnackbarNotice) => void) | null>(null)

export function useShowSnackbar(): (notice: SnackbarNotice) => void {
  const showSnackbar = useContext(SnackbarContext)
  if (showSnackbar === null) {
    throw new Error("useShowSnackbar must be used inside SnackbarProvider.")
  }
  return showSnackbar
}
