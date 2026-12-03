import { updateSessionName } from "../api/sessionClient.ts"
import type { Session } from "../api/types.ts"
import { useInlineNameEditor } from "./useInlineNameEditor.ts"

type SessionNameEditorOptions = {
  sessions: Session[]
  onSessionRenamed: (renamedSession: Session) => void
}

// Renames a session in place with the same behavior as renaming a plan. It works
// the same for a session with or without a plan. Only `session_name` is sent, through
// the route that ends in `/name`.
export function useSessionNameEditor({ sessions, onSessionRenamed }: SessionNameEditorOptions) {
  return useInlineNameEditor<Session>({
    nameForId: (sessionId) =>
      sessions.find((session) => session.session_id === sessionId)
        ?.session_name ?? null,
    saveName: (sessionId, sessionName) => updateSessionName(sessionId, sessionName),
    onSaved: onSessionRenamed,
    saveFailureMessage: "The session name could not be saved.",
  })
}

export type SessionNameEditor = ReturnType<typeof useSessionNameEditor>
