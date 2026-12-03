// Axios turns a JSON answer into an object. When the body is empty or is not
// valid JSON (a proxy's HTML error page, a cut-off answer), it quietly hands
// back the raw text instead, so a route function returns a string where its
// caller expects a plan or a chart. The caller then reads a field of that string
// while React is drawing, the error is thrown there, and the whole app goes
// blank. This decides, from the answer alone, whether that happened, so the API
// client can refuse such an answer as an error that every screen already knows
// how to show.
//
// A route that does not send JSON is not checked: a picture or the PDF asks for
// `blob` or `arraybuffer`, and a delete answers 204 with no body on purpose.
// No route of this API answers with a bare JSON string, so a string from a JSON
// route is always a body that could not be read.
export function isUnreadableJsonAnswer({
  statusCode,
  data,
  responseType,
}: {
  statusCode: number
  data: unknown
  responseType: string | undefined
}): boolean {
  const expectsJson = responseType === undefined || responseType === "json"
  const hasNoBodyOnPurpose = statusCode === 204 || statusCode === 205 || statusCode === 304
  if (!expectsJson || hasNoBodyOnPurpose) {
    return false
  }
  return typeof data === "string"
}
