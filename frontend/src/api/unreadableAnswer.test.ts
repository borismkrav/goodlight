import { describe, expect, it } from "vitest"
import { isUnreadableJsonAnswer } from "./unreadableAnswer.ts"

describe("isUnreadableJsonAnswer", () => {
  it("refuses an empty body from a JSON route", () => {
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: "", responseType: undefined })).toBe(true)
  })

  it("refuses an HTML error page sent with status 200", () => {
    const answer = "<html><body>502 Bad Gateway</body></html>"
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: answer, responseType: "json" })).toBe(true)
  })

  it("accepts a parsed object, a list, and a JSON null", () => {
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: { points: [] }, responseType: undefined })).toBe(false)
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: [], responseType: undefined })).toBe(false)
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: null, responseType: undefined })).toBe(false)
  })

  it("accepts the empty body of a 204 answer, such as a delete", () => {
    expect(isUnreadableJsonAnswer({ statusCode: 204, data: "", responseType: undefined })).toBe(false)
  })

  it("does not check routes that send a file", () => {
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: "%PDF-1.7", responseType: "blob" })).toBe(false)
    expect(isUnreadableJsonAnswer({ statusCode: 200, data: "bytes", responseType: "arraybuffer" })).toBe(false)
  })
})
