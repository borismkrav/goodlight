import { ApiError } from "./apiClient.ts"

// A failed request for a file (the plan's PDF, a Pinterest picture) answers with a
// JSON `{"detail": "..."}` like any route, but a request that asks for a file
// receives that body as a `Blob`, so the shared error mapping in `apiClient.ts`
// cannot read the sentence. This reads it, so the screen can say "Chromium is not
// installed ..." instead of a status code. An error with no readable sentence is
// returned as it is.
export async function apiErrorWithReadableDetail(error: unknown): Promise<unknown> {
  if (!(error instanceof ApiError) || !(error.responseBody instanceof Blob)) {
    return error
  }
  try {
    const errorBody = JSON.parse(await error.responseBody.text()) as { detail?: unknown }
    if (typeof errorBody.detail === "string" && errorBody.detail.length > 0) {
      return new ApiError(error.statusCode, errorBody.detail, errorBody)
    }
  } catch {
    // The body was not JSON, so the status text the error already has is kept.
  }
  return error
}
