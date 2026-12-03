import { describe, expect, it } from "vitest"
import { newFailureState, noFailureState, stateForResetKey } from "./errorBoundaryState.ts"

describe("stateForResetKey", () => {
  it("names a new failure after the screen on display, so it is not cleared at once", () => {
    const named = stateForResetKey({ state: newFailureState, resetKey: "/plans/1/day" })
    expect(named).toEqual({ hasFailed: true, failedResetKey: "/plans/1/day" })
  })

  it("keeps the failure while the person is still on the screen that failed", () => {
    const failedState = { hasFailed: true, failedResetKey: "/plans/1/day" }
    expect(stateForResetKey({ state: failedState, resetKey: "/plans/1/day" })).toBe(failedState)
  })

  it("clears the failure when the person moves to another screen", () => {
    const failedState = { hasFailed: true, failedResetKey: "/plans/1/day" }
    expect(stateForResetKey({ state: failedState, resetKey: "/plans/1/shots" })).toEqual(noFailureState)
  })

  it("leaves a boundary that has not failed alone", () => {
    expect(stateForResetKey({ state: noFailureState, resetKey: "/plans" })).toBe(noFailureState)
  })
})
