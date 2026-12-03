import { useEffect, useRef, useState } from "react"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import {
  announcementTextFor,
  isNewAssistantReply,
  type SessionAnnouncementSnapshot,
  type LastSessionTurn,
} from "./sessionReplyAnnouncement.ts"

type SessionReplyAnnouncerProps = {
  sessionKey: string | null
  lastTurn: LastSessionTurn | null
  isReplyAwaited: boolean
}

// A screen reader announces text that changes inside a "live region", and
// nothing else on a page. The session adds a reply to the list without moving
// focus, so without this element a screen reader user hears nothing when the
// agent answers. This one `role="status"` element stays on the page, empty,
// and gets a sentence each time a new assistant message arrives. It is hidden
// from the eye (`sr-only`) because the reply is already visible in the list,
// and it is polite, so the reader finishes the sentence it is on first.
// Failures need no help here: `ErrorMessage` is already `role="alert"`.
export function SessionReplyAnnouncer({ sessionKey, lastTurn, isReplyAwaited }: SessionReplyAnnouncerProps) {
  const agentName = useSelectedPerson().agent_name
  const [announcement, setAnnouncement] = useState("")
  const previousSnapshotRef = useRef<SessionAnnouncementSnapshot | null>(null)

  useEffect(() => {
    const previousSnapshot = previousSnapshotRef.current
    previousSnapshotRef.current = {
      sessionKey,
      lastMessageId: lastTurn === null ? null : lastTurn.messageId,
      isReplyAwaited,
    }
    if (lastTurn !== null && isNewAssistantReply({ previousSnapshot, sessionKey, lastTurn })) {
      setAnnouncement(announcementTextFor({ agentName, lastTurn }))
    }
  }, [agentName, sessionKey, isReplyAwaited, lastTurn])

  return (
    <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
      {announcement}
    </div>
  )
}
