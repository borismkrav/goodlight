import { ApiError, errorText } from "./apiClient.ts"

// The sentence to show when a change to a plan did not go through.
// When the server answered, its own words say why, so they are shown alone.
// When it did not answer at all (the connection dropped, or the request timed
// out) the text is only `NO_CONNECTION_MESSAGE`, which does not say what was
// lost. Then the sentence names the change first: "The shot's status could not
// be changed. Can't reach GoodLight. Check your connection and try again."
export function failedChangeMessageOf({ error, fallbackMessage }: { error: unknown; fallbackMessage: string }): string {
  const isNoAnswer = error instanceof ApiError && error.statusCode === null
  if (isNoAnswer) {
    return `${fallbackMessage} ${error.message}`
  }
  return errorText(error, fallbackMessage)
}
