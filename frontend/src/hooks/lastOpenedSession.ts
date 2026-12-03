// What this browser remembers about which session was open, so a reload or a
// return visit opens the same session. Two things are kept:
// - the session open in the panel, on any screen, so a reload shows it again;
// - for each plan, the session last open while that plan was on screen, so opening
//   the plan again brings back the session the user was in there.
// Every read returns null when nothing is stored or the browser has no storage.

const OPEN_SESSION_STORAGE_KEY = "open-session"

export type RememberedSession = {
  sessionId: string
  // The plan the session belongs to, or null for a session with no plan. When set,
  // the session is also remembered as that plan's last opened session. It is not
  // stored with the open session, because nothing reads it back from there.
  planId: string | null
}

function storageKeyForPlan(planId: string): string {
  return `plan-last-session:${planId}`
}

export function readLastOpenedSessionId(planId: string): string | null {
  try {
    return window.localStorage.getItem(storageKeyForPlan(planId))
  } catch {
    return null
  }
}

// The id of the session open in the panel before the reload. Only the id is read,
// because every session is read from the same route whether or not it has a plan.
export function readOpenSessionId(): string | null {
  try {
    const storedValue = window.localStorage.getItem(OPEN_SESSION_STORAGE_KEY)
    if (storedValue === null) {
      return null
    }
    const parsedValue: unknown = JSON.parse(storedValue)
    if (typeof parsedValue !== "object" || parsedValue === null) {
      return null
    }
    const { sessionId } = parsedValue as Record<string, unknown>
    return typeof sessionId === "string" ? sessionId : null
  } catch {
    return null
  }
}

// Remembers the session as the one open in the panel and, when it belongs to a
// plan, as that plan's last opened session.
export function rememberOpenSession(rememberedSession: RememberedSession): void {
  try {
    window.localStorage.setItem(OPEN_SESSION_STORAGE_KEY, JSON.stringify({ sessionId: rememberedSession.sessionId }))
    if (rememberedSession.planId !== null) {
      window.localStorage.setItem(
        storageKeyForPlan(rememberedSession.planId),
        rememberedSession.sessionId,
      )
    }
  } catch {
    // Storage is unavailable, so the choice only lasts until the page reloads.
  }
}
