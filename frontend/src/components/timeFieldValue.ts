// The rules of `TimeField`, kept apart from the component so they are plain
// functions. A time is stored as a 24-hour "HH:MM" text, the form
// `<input type="time">` and the server use. The person sees it as two segments
// on the same 24-hour clock: an hour from 00 to 23 and a minute. These functions
// turn one form into the other and decide which typed texts a segment accepts.

// What the two boxes of a `TimeField` show. A box is "" while it is empty,
// which is how a half-filled time is kept until the person fills the rest.
export type TimeSegments = {
  hourText: string
  minuteText: string
}

export const EMPTY_TIME_SEGMENTS: TimeSegments = { hourText: "", minuteText: "" }

export const HOUR_OPTIONS = Array.from({ length: 24 }, (_, hour) => String(hour).padStart(2, "0"))

const LAST_HOUR_OF_DAY = 23
const LAST_MINUTE_OF_HOUR = 59

function padTwoDigits(wholeNumber: number): string {
  return String(wholeNumber).padStart(2, "0")
}

// The minutes the list offers, such as "00", "05", ... "55" for a step of 5. The
// person can still type any minute from 0 to 59.
export function minuteOptionsFor(minuteStep: number): string[] {
  const minuteOptions: string[] = []
  for (let minute = 0; minute <= LAST_MINUTE_OF_HOUR; minute += minuteStep) {
    minuteOptions.push(padTwoDigits(minute))
  }
  return minuteOptions
}

// The two boxes for a "HH:MM" or "HH:MM:SS" time, or empty boxes for "" or for
// text that is not a time.
export function segmentsOfTimeValue(timeValue: string): TimeSegments {
  const timeMatch = /^(\d{2}):(\d{2})/.exec(timeValue)
  if (timeMatch === null) {
    return EMPTY_TIME_SEGMENTS
  }
  const hour = Number(timeMatch[1])
  const minute = Number(timeMatch[2])
  if (hour > LAST_HOUR_OF_DAY || minute > LAST_MINUTE_OF_HOUR) {
    return EMPTY_TIME_SEGMENTS
  }
  return { hourText: padTwoDigits(hour), minuteText: padTwoDigits(minute) }
}

// The "HH:MM" time the two boxes make, or "" while either box is empty.
export function timeValueOfSegments(timeSegments: TimeSegments): string {
  const { hourText, minuteText } = timeSegments
  if (hourText === "" || minuteText === "") {
    return ""
  }
  return `${hourText}:${minuteText}`
}

// The boxes after the person typed or picked an hour, or null when the text is
// not an hour from 0 to 23. The hour is shown with two digits, so "7" becomes
// "07". Empty text clears the box.
export function applyHourText(timeSegments: TimeSegments, typedText: string): TimeSegments | null {
  const trimmedText = typedText.trim()
  if (trimmedText === "") {
    return { ...timeSegments, hourText: "" }
  }
  if (!/^\d{1,2}$/.test(trimmedText) || Number(trimmedText) > LAST_HOUR_OF_DAY) {
    return null
  }
  return { ...timeSegments, hourText: padTwoDigits(Number(trimmedText)) }
}

// The boxes after the person typed or picked a minute, or null when the text is
// not a minute from 0 to 59. The minute is shown with two digits, so "7" becomes
// "07". Empty text clears the box.
export function applyMinuteText(timeSegments: TimeSegments, typedText: string): TimeSegments | null {
  const trimmedText = typedText.trim()
  if (trimmedText === "") {
    return { ...timeSegments, minuteText: "" }
  }
  if (!/^\d{1,2}$/.test(trimmedText) || Number(trimmedText) > LAST_MINUTE_OF_HOUR) {
    return null
  }
  return { ...timeSegments, minuteText: padTwoDigits(Number(trimmedText)) }
}
