import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { listSessions } from "../api/sessionClient.ts"
import type { Session, SessionListFilter } from "../api/types.ts"

const SEARCH_DEBOUNCE_MS = 300

type SessionListOptions = {
  sessionListFilter: SessionListFilter
  // The plan on screen. The `this_plan` filter lists its sessions.
  routePlanId: string | null
  // Changes whenever a session was created, answered, renamed by Claude, or moved
  // to a plan, so the list is read again.
  refreshKey: number
}

// The sessions the rail shows, newest first. The server applies the filter and the
// search box, so a session whose turns are not loaded can still match the search.
// A search waits until the user stops typing. A changed filter or a refresh
// reads the list at once. While a new list loads, the last one stays on screen.
export function useSessionList({ sessionListFilter, routePlanId, refreshKey }: SessionListOptions) {
  const [searchText, setSearchText] = useState("")
  // Null until the first list arrives.
  const [sessions, setSessions] = useState<Session[] | null>(null)
  const [listErrorMessage, setListErrorMessage] = useState<string | null>(null)
  const trimmedSearchText = searchText.trim()

  useEffect(() => {
    const abortController = new AbortController()
    const delayMs = trimmedSearchText.length > 0 ? SEARCH_DEBOUNCE_MS : 0
    const listTimer = window.setTimeout(() => {
      listSessions(sessionListFilter, routePlanId, trimmedSearchText, abortController.signal)
        .then((listedSessions) => {
          setSessions(listedSessions)
          setListErrorMessage(null)
        })
        .catch((error: unknown) => {
          if (!isRequestCancelled(error)) {
            setListErrorMessage(errorText(error, "The sessions could not be loaded."))
          }
        })
    }, delayMs)
    return () => {
      abortController.abort()
      window.clearTimeout(listTimer)
    }
  }, [sessionListFilter, routePlanId, trimmedSearchText, refreshKey])

  // Puts a changed session row (a new title or archive flag) into the list at once,
  // so the rail does not wait for the next read.
  function showUpdatedSession(updatedSession: Session) {
    setSessions((currentSessions) =>
      currentSessions === null
        ? currentSessions
        : currentSessions.map((listedSession) =>
            listedSession.session_id === updatedSession.session_id
              ? updatedSession
              : listedSession,
          ),
    )
  }

  return {
    sessions,
    listErrorMessage,
    searchText,
    setSearchText,
    showUpdatedSession,
  }
}

export type SessionList = ReturnType<typeof useSessionList>
