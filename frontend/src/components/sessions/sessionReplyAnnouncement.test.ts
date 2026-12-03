import { describe, expect, it } from "vitest"
import { announcementTextFor, isNewAssistantReply, type LastSessionTurn } from "./sessionReplyAnnouncement.ts"

const assistantTurn: LastSessionTurn = { messageId: 12, messageRole: "assistant", text: "Golden hour is at 19:01." }
const userTurn: LastSessionTurn = { messageId: 11, messageRole: "user", text: "When is golden hour?" }

describe("isNewAssistantReply", () => {
  it("does not announce the reply that was already there when the session first drew", () => {
    expect(isNewAssistantReply({ previousSnapshot: null, sessionKey: "session-1", lastTurn: assistantTurn })).toBe(false)
  })

  it("announces an assistant message with a new id in the same session", () => {
    const previousSnapshot = { sessionKey: "session-1", lastMessageId: 11, isReplyAwaited: true }
    expect(isNewAssistantReply({ previousSnapshot, sessionKey: "session-1", lastTurn: assistantTurn })).toBe(true)
  })

  it("does not announce again when nothing new arrived", () => {
    const previousSnapshot = { sessionKey: "session-1", lastMessageId: 12, isReplyAwaited: false }
    expect(isNewAssistantReply({ previousSnapshot, sessionKey: "session-1", lastTurn: assistantTurn })).toBe(false)
  })

  it("does not announce the person's own message", () => {
    const previousSnapshot = { sessionKey: "session-1", lastMessageId: 10, isReplyAwaited: false }
    expect(isNewAssistantReply({ previousSnapshot, sessionKey: "session-1", lastTurn: userTurn })).toBe(false)
  })

  it("does not announce the last message of a session the person just switched to", () => {
    const previousSnapshot = { sessionKey: "session-1", lastMessageId: 3, isReplyAwaited: false }
    expect(isNewAssistantReply({ previousSnapshot, sessionKey: "session-2", lastTurn: assistantTurn })).toBe(false)
  })

  it("announces the first reply when the New Plan draft becomes a real session", () => {
    const previousSnapshot = { sessionKey: "draft", lastMessageId: null, isReplyAwaited: true }
    expect(isNewAssistantReply({ previousSnapshot, sessionKey: "session-9", lastTurn: assistantTurn })).toBe(true)
  })
})

describe("announcementTextFor", () => {
  it("says who replied and what they said", () => {
    expect(announcementTextFor({ agentName: "Scout", lastTurn: assistantTurn })).toBe(
      "Scout replied: Golden hour is at 19:01.",
    )
  })

  it("says only that a message arrived for a card with no text", () => {
    expect(announcementTextFor({ agentName: "Scout", lastTurn: { ...assistantTurn, text: "" } })).toBe(
      "Scout sent a new message.",
    )
  })
})
