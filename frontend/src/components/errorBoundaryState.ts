// What an error boundary remembers: whether a screen below it failed to draw,
// and which screen it was.
export type ErrorBoundaryState = {
  hasFailed: boolean
  // The `resetKey` of the screen that failed, or null for a failure React has
  // just reported that no screen has been named for yet. React reports an error
  // before the boundary can look at its props, so the first pass through
  // `stateForResetKey` names the screen.
  failedResetKey: string | null
}

export const noFailureState: ErrorBoundaryState = { hasFailed: false, failedResetKey: null }

// What React reports the moment a screen below the boundary throws.
export const newFailureState: ErrorBoundaryState = { hasFailed: true, failedResetKey: null }

// Works out the state for the screen `resetKey` names.
// - No failure stays no failure.
// - A new failure with no screen named belongs to the screen on display now.
// - A failure of another screen is cleared, because the person has moved on. The
//   boundary stays mounted while the visitor goes from route to route, so
//   without this a page that failed once would show its error message on every
//   page after it, until the app was reloaded.
// - A failure of this same screen stays, so a screen that fails again right after
//   "Try again" shows its message and not an endless loop of redraws.
export function stateForResetKey({
  state,
  resetKey,
}: {
  state: ErrorBoundaryState
  resetKey: string
}): ErrorBoundaryState {
  if (!state.hasFailed) {
    return state
  }
  if (state.failedResetKey === null) {
    return { hasFailed: true, failedResetKey: resetKey }
  }
  if (state.failedResetKey !== resetKey) {
    return noFailureState
  }
  return state
}
