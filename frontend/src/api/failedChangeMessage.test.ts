import { describe, expect, it } from "vitest"
import { ApiError, NO_CONNECTION_MESSAGE } from "./apiClient.ts"
import { failedChangeMessageOf } from "./failedChangeMessage.ts"

const fallbackMessage = "The shot's status could not be changed."

describe("failedChangeMessageOf", () => {
  it("names the lost change and the reason when the server never answered", () => {
    const error = new ApiError(null, NO_CONNECTION_MESSAGE)
    expect(failedChangeMessageOf({ error, fallbackMessage })).toBe(
      `The shot's status could not be changed. ${NO_CONNECTION_MESSAGE}`,
    )
  })

  it("does the same for a timeout", () => {
    const error = new ApiError(null, "The request timed out.")
    expect(failedChangeMessageOf({ error, fallbackMessage })).toBe(
      "The shot's status could not be changed. The request timed out.",
    )
  })

  it("shows the server's own words alone when the server answered", () => {
    const error = new ApiError(409, "That shot is scheduled.")
    expect(failedChangeMessageOf({ error, fallbackMessage })).toBe("That shot is scheduled.")
  })

  it("uses the fallback when the error is not an Error at all", () => {
    expect(failedChangeMessageOf({ error: "boom", fallbackMessage })).toBe(fallbackMessage)
  })
})
