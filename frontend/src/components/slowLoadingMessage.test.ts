import { describe, expect, it } from "vitest"
import { slowLoadingMessageFor } from "./slowLoadingMessage.ts"

describe("slowLoadingMessageFor", () => {
  it("says nothing during an ordinary wait", () => {
    expect(slowLoadingMessageFor({ hasWaitedLong: false, isOnline: true })).toBeNull()
  })

  it("says the wait is longer than usual once it has lasted long enough", () => {
    expect(slowLoadingMessageFor({ hasWaitedLong: true, isOnline: true })).toBe(
      "This is taking longer than usual…",
    )
  })

  it("says the browser is offline at once, without waiting", () => {
    expect(slowLoadingMessageFor({ hasWaitedLong: false, isOnline: false })).toContain("offline")
  })

  it("names the offline cause rather than the slow wait when both apply", () => {
    expect(slowLoadingMessageFor({ hasWaitedLong: true, isOnline: false })).toContain("offline")
  })
})
