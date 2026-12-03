// Every date and time the app shows is written here, and this is the only file
// that names a language. A screen asks for a named format ("weekdayDate") and
// gets the text in the browser's own language, so the plans list, the plan page,
// the session cards and the PDF write the same day the same way.
//
// Two kinds of day exist and they are formatted differently:
// - A calendar day is text such as "2026-10-31", like a plan's `shoot_date`. It
//   has no timezone, so it is read as that day in UTC and printed in UTC. The
//   browser's timezone can then never move it to the day before or after.
// - An instant is a moment in time, such as when a note was saved. It is printed
//   in the browser's own timezone, unless a timezone is passed.
//
// Clock times are always on the 24-hour clock with plain digits ("16:42", never
// "4:42 PM"), whatever the language. The app has no AM or PM anywhere, and one
// style keeps a shoot window such as "06:30 – 09:00" readable and aligned.
//
// Every function takes an optional `locale` as its last argument. The app
// leaves it out, so the browser's language is used. A test passes one, so its
// result does not depend on the computer that runs it.

const FALLBACK_LOCALE = "en-US"

// The named date formats. Each one is a set of `Intl.DateTimeFormat` options.
// - weekdayDate: a shoot day, as every screen shows it: "Sat, Oct 31, 2026".
// - date: a day with no weekday, such as when something was saved: "Oct 31, 2026".
// - monthDay: a day in the current year, where space is tight: "Oct 31".
// - longMonthDay: "October 31".
// - longMonthYear and shortMonthYear: the words a person may search for a plan
//   by: "October 2026" and "Oct 2026".
const DATE_STYLE_OPTIONS = {
  weekdayDate: { weekday: "short", month: "short", day: "numeric", year: "numeric" },
  date: { month: "short", day: "numeric", year: "numeric" },
  monthDay: { month: "short", day: "numeric" },
  longMonthDay: { month: "long", day: "numeric" },
  longMonthYear: { month: "long", year: "numeric" },
  shortMonthYear: { month: "short", year: "numeric" },
} satisfies Record<string, Intl.DateTimeFormatOptions>

export type DateStyle = keyof typeof DATE_STYLE_OPTIONS

// The browser's preferred language as a tag such as "ja-JP" or "de-DE". The
// first language in the browser's list that this browser can format is used. Falls
// back to US English where there is no `navigator` (a test run in Node) or the
// browser reports a tag it cannot format.
export function browserLocale(): string {
  if (typeof navigator === "undefined") {
    return FALLBACK_LOCALE
  }
  const preferredLocales = [...(navigator.languages ?? []), navigator.language]
  for (const preferredLocale of preferredLocales) {
    if (isFormattableLocale(preferredLocale)) {
      return preferredLocale
    }
  }
  return FALLBACK_LOCALE
}

function isFormattableLocale(candidateLocale: string | undefined): candidateLocale is string {
  if (!candidateLocale) {
    return false
  }
  try {
    return Intl.DateTimeFormat.supportedLocalesOf([candidateLocale]).length > 0
  } catch {
    // `supportedLocalesOf` throws a RangeError for text that is not a language tag.
    return false
  }
}

// Building a formatter is slow compared with using one, and a calendar year draws
// hundreds of days, so a formatter with a fixed timezone is built once per
// locale-and-options pair. One without a timezone follows the browser's current
// timezone, which can change while the page is open, so it is built each time.
const dateFormatterByKey = new Map<string, Intl.DateTimeFormat>()

function dateFormatterFor(locale: string, options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  if (options.timeZone === undefined) {
    return new Intl.DateTimeFormat(locale, options)
  }
  const formatterKey = `${locale}|${JSON.stringify(options)}`
  const cachedFormatter = dateFormatterByKey.get(formatterKey)
  if (cachedFormatter !== undefined) {
    return cachedFormatter
  }
  const formatter = new Intl.DateTimeFormat(locale, options)
  dateFormatterByKey.set(formatterKey, formatter)
  return formatter
}

// The instant when "2026-10-31" starts in UTC, or null when the text is not a
// plain `YYYY-MM-DD` day. Formatting that instant in UTC gives back the same day
// in every timezone.
function utcStartOfCalendarDay(isoDate: string): Date | null {
  const dayParts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate)
  if (dayParts === null) {
    return null
  }
  const [, yearText, monthText, dayText] = dayParts
  return new Date(Date.UTC(Number(yearText), Number(monthText) - 1, Number(dayText)))
}

// "2026-10-31" is a calendar day; `Date` objects made from local parts (as the
// plan calendar makes them) are turned back into that text without going
// through UTC, which would move the day in a timezone ahead of UTC.
function isoDateOfLocalDate(localDate: Date): string {
  const monthText = String(localDate.getMonth() + 1).padStart(2, "0")
  const dayText = String(localDate.getDate()).padStart(2, "0")
  return `${localDate.getFullYear()}-${monthText}-${dayText}`
}

// A calendar day such as "2026-10-31" written in the browser's language, for
// example "Sat, Oct 31, 2026" for `weekdayDate` in English and "2026年10月31日(土)"
// in Japanese. The day never shifts with the timezone. Text that is not a
// `YYYY-MM-DD` day is returned unchanged, so a bad value shows rather than
// breaking the screen.
export function formatCalendarDate(isoDate: string, style: DateStyle, locale: string = browserLocale()): string {
  const calendarDayStart = utcStartOfCalendarDay(isoDate)
  if (calendarDayStart === null) {
    return isoDate
  }
  return dateFormatterFor(locale, { ...DATE_STYLE_OPTIONS[style], timeZone: "UTC" }).format(calendarDayStart)
}

// A local-parts `Date` (the plan calendar and the date picker use these) as a
// calendar day, written like `formatCalendarDate`.
export function formatLocalDate(localDate: Date, style: DateStyle, locale: string = browserLocale()): string {
  return formatCalendarDate(isoDateOfLocalDate(localDate), style, locale)
}

// Two calendar days as one range with the repeated parts joined, such as
// "Oct 19 – 25, 2026" or "Oct 26 – Nov 1, 2026" in English. The browser knows
// how each language joins a range.
export function formatCalendarDateRange(
  firstIsoDate: string,
  lastIsoDate: string,
  locale: string = browserLocale(),
): string {
  const firstDayStart = utcStartOfCalendarDay(firstIsoDate)
  const lastDayStart = utcStartOfCalendarDay(lastIsoDate)
  if (firstDayStart === null || lastDayStart === null) {
    return `${firstIsoDate} – ${lastIsoDate}`
  }
  const rangeFormatter = dateFormatterFor(locale, { ...DATE_STYLE_OPTIONS.date, timeZone: "UTC" })
  return rangeFormatter.formatRange(firstDayStart, lastDayStart)
}

// A moment in time as a date, in the browser's own timezone: "Oct 31, 2026" for
// `date`. Use it for when something happened (a save, a note's last change); use
// `formatCalendarDate` for a shoot day.
export function formatInstantDate(instant: Date, style: DateStyle, locale: string = browserLocale()): string {
  return dateFormatterFor(locale, DATE_STYLE_OPTIONS[style]).format(instant)
}

// The twelve month names in the browser's language, January first.
export function monthNamesOf(locale: string = browserLocale()): string[] {
  const monthFormatter = dateFormatterFor(locale, { month: "long", timeZone: "UTC" })
  return Array.from({ length: 12 }, (_, monthIndex) => monthFormatter.format(new Date(Date.UTC(2026, monthIndex, 1))))
}

// The seven weekday names in the browser's language, Monday first because the
// plan calendar and the date picker start their weeks on Monday. "short" is
// "Mon" in English and "narrow" is "M".
export function weekdayNamesFromMonday(width: "short" | "narrow", locale: string = browserLocale()): string[] {
  const weekdayFormatter = dateFormatterFor(locale, { weekday: width, timeZone: "UTC" })
  // 2024-01-01 was a Monday.
  return Array.from({ length: 7 }, (_, dayOffset) =>
    weekdayFormatter.format(new Date(Date.UTC(2024, 0, 1 + dayOffset))),
  )
}

function capitalizeFirstLetter(text: string, locale: string): string {
  return text.charAt(0).toLocaleUpperCase(locale) + text.slice(1)
}

// A day count from today as a phrase that starts a sentence: "Today", "Tomorrow",
// "Yesterday", "In 9 days", in the browser's language. Zero is today, one is
// tomorrow.
export function formatRelativeDay(dayOffset: number, locale: string = browserLocale()): string {
  const relativeFormatter = new Intl.RelativeTimeFormat(locale, { numeric: "auto" })
  return capitalizeFirstLetter(relativeFormatter.format(dayOffset, "day"), locale)
}

const MINUTES_PER_HOUR = 60
const HOURS_PER_DAY = 24
const DAYS_SHOWN_AS_TIME_AGO = 7

// How long ago something happened: "Now", "12 minutes ago", "3 hours ago",
// "2 days ago", and the date once it is more than a week old. The phrases come
// from the browser's language. `now` is passed in so a list of labels all
// measure from the same moment.
export function formatTimeAgo(instant: Date, now: Date, locale: string = browserLocale()): string {
  const relativeFormatter = new Intl.RelativeTimeFormat(locale, { numeric: "auto" })
  const elapsedMinutes = Math.max(0, Math.floor((now.getTime() - instant.getTime()) / 60_000))
  if (elapsedMinutes < 1) {
    return capitalizeFirstLetter(relativeFormatter.format(0, "second"), locale)
  }
  if (elapsedMinutes < MINUTES_PER_HOUR) {
    return relativeFormatter.format(-elapsedMinutes, "minute")
  }
  const elapsedHours = Math.floor(elapsedMinutes / MINUTES_PER_HOUR)
  if (elapsedHours < HOURS_PER_DAY) {
    return relativeFormatter.format(-elapsedHours, "hour")
  }
  const elapsedDays = Math.floor(elapsedHours / HOURS_PER_DAY)
  if (elapsedDays <= DAYS_SHOWN_AS_TIME_AGO) {
    return relativeFormatter.format(-elapsedDays, "day")
  }
  return formatInstantDate(instant, "date", locale)
}

// A time of day on the 24-hour clock: "06:05". The one place that decides how a
// clock time is written.
export function formatClockOfDay(hour: number, minute: number): string {
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`
}

// The clock time of a moment on the 24-hour clock, in the browser's own timezone
// or in `timeZone` (an IANA name such as "Asia/Tokyo") when a shoot city's clock
// is wanted whatever the viewer's timezone is. The `h23` hour cycle keeps
// midnight as "00:10", where some languages write "24:10", and the `latn`
// numbering system keeps plain digits where a language such as Arabic would use
// its own.
export function formatInstantClock(instant: Date, timeZone?: string): string {
  const clockFormatter = dateFormatterFor(browserLocale(), {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    numberingSystem: "latn",
    timeZone,
  })
  const clockParts = clockFormatter.formatToParts(instant)
  const hourText = clockParts.find((clockPart) => clockPart.type === "hour")?.value ?? "0"
  const minuteText = clockParts.find((clockPart) => clockPart.type === "minute")?.value ?? "0"
  return formatClockOfDay(Number(hourText), Number(minuteText))
}
