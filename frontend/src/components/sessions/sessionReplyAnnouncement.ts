// Decides when a screen reader should be told about a new assistant message, and
// what to say. The session shows each reply as a finished message after the server
// stores it, so there is no text arriving word by word: one announcement per
// finished reply is enough, and the reply that was already on screen when a session
// opened is never read out again.

// What the announcer remembers from the render before, to see what changed.
export type SessionAnnouncementSnapshot = {
  // "draft" for the New Plan draft, otherwise the session's id. Null when no session is open.
  sessionKey: string | null
  lastMessageId: number | null
  // True while the person's reply was sent and the answer had not arrived yet.
  isReplyAwaited: boolean
}

export type LastSessionTurn = {
  messageId: number
  messageRole: "user" | "assistant"
  text: string
}

// True when the newest turn is an assistant message that arrived since the
// render before. In the same session that means the newest message id changed. In a
// different session it counts only when a reply was awaited, which is what happens
// when the first message of the New Plan draft creates the plan: the draft is
// replaced by the new session, and its first reply is already stored. Opening or
// switching to another session, with no reply awaited, is not an arrival.
export function isNewAssistantReply({
  previousSnapshot,
  sessionKey,
  lastTurn,
}: {
  previousSnapshot: SessionAnnouncementSnapshot | null
  sessionKey: string | null
  lastTurn: LastSessionTurn | null
}): boolean {
  if (previousSnapshot === null || lastTurn === null || lastTurn.messageRole !== "assistant") {
    return false
  }
  if (previousSnapshot.sessionKey === sessionKey) {
    return previousSnapshot.lastMessageId !== lastTurn.messageId
  }
  return previousSnapshot.isReplyAwaited
}

// The sentence put in the live region: the agent's name and the reply's words,
// or just that a message arrived when the turn is a card with no text of its own.
export function announcementTextFor({ agentName, lastTurn }: { agentName: string; lastTurn: LastSessionTurn }): string {
  if (lastTurn.text === "") {
    return `${agentName} sent a new message.`
  }
  return `${agentName} replied: ${lastTurn.text}`
}
