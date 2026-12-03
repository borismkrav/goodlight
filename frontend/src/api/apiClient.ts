import axios, { AxiosError, type AxiosInstance, type AxiosResponse } from "axios"
import { browserLocale } from "../dateFormat.ts"
import { readSelectedPersonId } from "../selectedPerson.ts"
import { isUnreadableJsonAnswer } from "./unreadableAnswer.ts"

// One error type for every API call. Pages check `statusCode` instead of
// reading an Axios error object. `responseBody` is the parsed error body, for
// the few routes that send more than `detail` (the weather chart's
// `available_on`), and is null when there was no response.
export class ApiError extends Error {
  readonly statusCode: number | null
  readonly responseBody: unknown

  constructor(statusCode: number | null, message: string, responseBody: unknown = null) {
    super(message)
    this.name = "ApiError"
    this.statusCode = statusCode
    this.responseBody = responseBody
  }
}

// FastAPI returns `{"detail": "..."}` for an `HTTPException` and
// `{"detail": [...]}` for a validation error, with one entry per refused
// field. Each entry's `msg` is a sentence, such as the API's "Enter the phone
// number with its country code, ...".
type FastApiErrorBody = {
  detail?: string | unknown[]
}

// The `msg` of one validation error entry, or null when the entry has none.
function messageOfValidationError(validationError: unknown): string | null {
  if (typeof validationError !== "object" || validationError === null) {
    return null
  }
  const { msg } = validationError as { msg?: unknown }
  return typeof msg === "string" && msg.length > 0 ? msg : null
}

// A validation error shows the sentences of its entries, so a form can put
// the API's reason in front of the person instead of raw JSON.
function messageFromErrorBody(responseBody: unknown, fallback: string): string {
  if (typeof responseBody !== "object" || responseBody === null) {
    return fallback
  }
  const { detail } = responseBody as FastApiErrorBody
  if (typeof detail === "string" && detail.length > 0) {
    return detail
  }
  if (Array.isArray(detail)) {
    const validationMessages = detail
      .map(messageOfValidationError)
      .filter((validationMessage) => validationMessage !== null)
    return validationMessages.length > 0 ? validationMessages.join(" ") : fallback
  }
  return fallback
}

// The sentence for a request that got no answer at all. It names the app and
// what the person can check, because "API" is a word many people do not know.
export const NO_CONNECTION_MESSAGE = "Can't reach GoodLight. Check your connection and try again."

function apiErrorFromAxiosError(error: AxiosError): ApiError {
  if (error.response) {
    const fallback = error.response.statusText || `Request failed with status ${error.response.status}`
    return new ApiError(error.response.status, messageFromErrorBody(error.response.data, fallback), error.response.data)
  }
  if (error.code === AxiosError.ECONNABORTED || error.code === AxiosError.ETIMEDOUT) {
    return new ApiError(null, "The request timed out.")
  }
  return new ApiError(null, NO_CONNECTION_MESSAGE)
}

// True when a save was refused because another tab or window saved the same
// note or description after this screen loaded it. Those routes answer 409 for
// no other reason, so the screen can offer "load the newer version" or "keep
// mine" instead of a plain error.
export function isChangedElsewhereError(error: unknown): boolean {
  return error instanceof ApiError && error.statusCode === 409
}

const REQUEST_TIMEOUT_MS = 30_000

// Every route module calls this instance. `baseURL` is `/api` so a page
// path such as `/plans` and the matching API path `/api/plans` stay
// different URLs. Vite proxies only `/api`, and a refresh of a page is a
// normal document request. The request interceptor below adds the chosen
// person's id, so no route function passes it.
export const apiClient: AxiosInstance = axios.create({
  baseURL: "/api",
  timeout: REQUEST_TIMEOUT_MS,
  headers: { "Content-Type": "application/json" },
})

// Sends the profile the visitor picked in the `X-Person-Id` header. The API
// reads it to know whose plans and gear a request touches. Before a profile
// is picked there is no header, and the people routes do not need one.
apiClient.interceptors.request.use((requestConfig) => {
  const selectedPersonId = readSelectedPersonId()
  if (selectedPersonId !== null) {
    requestConfig.headers.set("X-Person-Id", selectedPersonId)
  }
  return requestConfig
})

// Sends the browser's current time (ISO, with its UTC offset), IANA timezone
// and language. The API gives the time and timezone to the model so "Saturday" or
// "Christmas" becomes a calendar date in the visitor's own day, and the PDF
// export opens its browser with the timezone and language so the dates in the
// file match the ones on screen.
apiClient.interceptors.request.use((requestConfig) => {
  const now = new Date()
  const offsetMinutes = -now.getTimezoneOffset()
  const offsetSign = offsetMinutes >= 0 ? "+" : "-"
  const offsetHours = String(Math.floor(Math.abs(offsetMinutes) / 60)).padStart(2, "0")
  const offsetRemainderMinutes = String(Math.abs(offsetMinutes) % 60).padStart(2, "0")
  const localWallClock = new Date(now.getTime() + offsetMinutes * 60_000)
    .toISOString()
    .slice(0, 19)
  requestConfig.headers.set(
    "X-Client-Time",
    `${localWallClock}${offsetSign}${offsetHours}:${offsetRemainderMinutes}`,
  )
  requestConfig.headers.set("X-Client-Timezone", Intl.DateTimeFormat().resolvedOptions().timeZone)
  requestConfig.headers.set("X-Client-Locale", browserLocale())
  return requestConfig
})

const UNREADABLE_ANSWER_MESSAGE = "The server sent an answer the app could not read. Try again."

// A 2xx answer whose body is empty or is not JSON (a proxy's error page sent
// with status 200, a cut-off answer) is refused as an `ApiError`. Axios would
// otherwise pass the raw text on as if it were the plan or the chart, and the
// screen that reads it would throw while drawing and blank the whole app. As an
// `ApiError` it reaches the same error line with a Retry button as any other
// failed call (`isUnreadableJsonAnswer` says which answers count).
apiClient.interceptors.response.use(
  (response: AxiosResponse) => {
    const isUnreadable = isUnreadableJsonAnswer({
      statusCode: response.status,
      data: response.data,
      responseType: response.config.responseType,
    })
    if (isUnreadable) {
      return Promise.reject(new ApiError(response.status, UNREADABLE_ANSWER_MESSAGE))
    }
    return response
  },
  (error: unknown) => {
    if (axios.isCancel(error)) {
      return Promise.reject(error)
    }
    if (error instanceof AxiosError) {
      return Promise.reject(apiErrorFromAxiosError(error))
    }
    return Promise.reject(error)
  },
)

export function isRequestCancelled(error: unknown): boolean {
  return axios.isCancel(error)
}

// The message to show for a failed call: the API's own text when there is
// one, otherwise `fallback`.
export function errorText(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}
