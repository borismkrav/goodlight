import { useState } from "react"
import { errorText } from "../api/apiClient.ts"
import { setSessionArchived } from "../api/sessionClient.ts"
import type { Session } from "../api/types.ts"

type SessionArchiverOptions = {
  onSessionArchived: (archivedSession: Session) => void
}

// Archives a session, or restores an archived one, from the session rail. It works
// the same for a session with or without a plan. One request runs at a time. The
// new flag is shown only after the server stores it, so the list never shows a
// state the server does not have.
export function useSessionArchiver({ onSessionArchived }: SessionArchiverOptions) {
  const [archivingSessionId, setArchivingSessionId] = useState<string | null>(null)
  const [archiveErrorMessage, setArchiveErrorMessage] = useState<string | null>(null)

  async function toggleArchived(session: Session) {
    if (archivingSessionId !== null) {
      return
    }
    setArchivingSessionId(session.session_id)
    setArchiveErrorMessage(null)
    try {
      const updatedSession = await setSessionArchived(session.session_id, !session.is_archived)
      onSessionArchived(updatedSession)
    } catch (error: unknown) {
      setArchiveErrorMessage(errorText(error, "The session could not be archived."))
    } finally {
      setArchivingSessionId(null)
    }
  }

  return { archivingSessionId, archiveErrorMessage, toggleArchived }
}

export type SessionArchiver = ReturnType<typeof useSessionArchiver>
