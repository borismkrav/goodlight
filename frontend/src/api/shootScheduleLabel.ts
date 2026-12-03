import { formatCalendarDate, formatClockOfDay, formatRelativeDay } from "../dateFormat.ts"
import {
  MINUTES_PER_HOUR,
  clockLabelOfMinuteWithDayNote,
  formatShootWindowRange,
  shootWindowMinuteRange,
  shootWindowStartMinute,
  type MinuteRange,
  type ShootWindowClockTimes,
} from "../schedule/scheduleMinutes.ts"
import type { RelativeDay, ShootSchedule } from "./types.ts"

// A shoot closer than this many days away shows its countdown under the date.
// Further away, the date alone is enough and a day count would only be noise.
const COUNTDOWN_SHOWN_WITHIN_DAYS = 14

// The countdown shown under a shoot date, such as "Today", "Tomorrow" or "In 9 days".
// It counts whole calendar days from the ISO shoot date (`2026-12-24`), the same
// date the "Date" column shows. Null when the schedule has no ISO date yet (a word
// like "next Friday" has no day count), when the shoot is already past, or when it
// is more than COUNTDOWN_SHOWN_WITHIN_DAYS days away.
export function upcomingShootCountdownLabel(shootSchedule: ShootSchedule, today: Date): string | null {
  if (shootSchedule.shoot_date === null) {
    return null
  }
  const [shootYear, shootMonth, shootDay] = shootSchedule.shoot_date.split("-").map(Number)
  if ([shootYear, shootMonth, shootDay].some(Number.isNaN)) {
    return null
  }
  // Both days are built in UTC so a daylight saving change between them
  // cannot make the gap 23 or 25 hours and round to the wrong day count.
  const shootDayUtcMs = Date.UTC(shootYear, shootMonth - 1, shootDay)
  const todayUtcMs = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())
  const millisecondsPerDay = 24 * 60 * 60 * 1000
  const daysUntilShoot = Math.round((shootDayUtcMs - todayUtcMs) / millisecondsPerDay)
  const shootIsPast = daysUntilShoot < 0
  const shootIsTooFarAway = daysUntilShoot > COUNTDOWN_SHOWN_WITHIN_DAYS
  if (shootIsPast || shootIsTooFarAway) {
    return null
  }
  return formatRelativeDay(daysUntilShoot)
}

function relativeDayPhrase(relativeDay: RelativeDay | null): string | null {
  if (relativeDay === null) {
    return null
  }
  if (relativeDay.offset_days !== null) {
    return formatRelativeDay(relativeDay.offset_days)
  }
  const occurrenceLabel = occurrencePhrase(relativeDay.occurrence)
  if (relativeDay.weekday !== null && occurrenceLabel !== null) {
    const weekdayName = relativeDay.weekday[0].toUpperCase() + relativeDay.weekday.slice(1)
    return `${occurrenceLabel} ${weekdayName}`
  }
  return null
}

function occurrencePhrase(occurrence: RelativeDay["occurrence"]): string | null {
  switch (occurrence) {
    case "this":
      return "This"
    case "next":
      return "Next"
    case null:
      return null
    default: {
      const unexpectedOccurrence: never = occurrence
      return unexpectedOccurrence
    }
  }
}

type ClockParts = { hour: number; minute: number }

function parseClockParts(localTime: string): ClockParts | null {
  const timeParts = localTime.split(":")
  const hour = Number(timeParts[0])
  const minute = Number(timeParts[1])
  const isValidClock = hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59
  if (Number.isNaN(hour) || Number.isNaN(minute) || !isValidClock) {
    return null
  }
  return { hour, minute }
}

// "16:00" for "16:00:00": the clock time on the 24-hour clock, with no AM or PM.
function formatClockLabel(localTime: string): string {
  const clockParts = parseClockParts(localTime)
  if (clockParts === null) {
    return localTime
  }
  return formatClockOfDay(clockParts.hour, clockParts.minute)
}

// The start of a shoot window as a clock time, followed by "(next day)" when it
// is on the day after the shoot date: "00:02 (next day)". Null while the
// schedule has no start.
export function formatShootWindowStartLabel(shootWindowClockTimes: ShootWindowClockTimes): string | null {
  const startMinute = shootWindowStartMinute(shootWindowClockTimes)
  return startMinute === null ? null : clockLabelOfMinuteWithDayNote(startMinute)
}

// The end of a shoot window as a clock time, followed by "(next day)" when it is
// on the day after the shoot date: "01:00 (next day)". The day comes from
// `shootWindowMinuteRange`, so a window from 22:00 to 01:00 never reads as ending
// before it starts. Without a start the end cannot be placed on a day, so the
// plain clock time is shown. Null while the schedule has no end.
export function formatShootWindowEndLabel(shootWindowClockTimes: ShootWindowClockTimes): string | null {
  if (shootWindowClockTimes.window_end_local === null) {
    return null
  }
  const shootWindow = shootWindowMinuteRange(shootWindowClockTimes)
  if (shootWindow === null) {
    return formatClockLabel(shootWindowClockTimes.window_end_local)
  }
  return clockLabelOfMinuteWithDayNote(shootWindow.endMinutes)
}

// The shoot window as one label: "17:15 – 18:45", "22:00 – 01:00 (next day)", or
// "00:02 (next day) – 00:32 (next day)" for a window that starts after midnight.
// Just the start when the schedule has no end, and null while it has no start.
export function formatShootWindowLabel(shootWindowClockTimes: ShootWindowClockTimes): string | null {
  const startLabel = formatShootWindowStartLabel(shootWindowClockTimes)
  if (startLabel === null) {
    return null
  }
  const shootWindow = shootWindowMinuteRange(shootWindowClockTimes)
  return shootWindow === null ? startLabel : formatShootWindowRange(shootWindow)
}

// The length of the window, such as "2h 30m Working Session". The window is
// measured as minutes of the shoot day, so 22:00 to 01:00 is "3h Working
// Session", and a start equal to the end is a whole day ("24h Working Session").
export function formatSessionLength(shootWindow: MinuteRange): string {
  const sessionMinutes = shootWindow.endMinutes - shootWindow.startMinutes
  const wholeHours = Math.floor(sessionMinutes / MINUTES_PER_HOUR)
  const remainingMinutes = sessionMinutes % MINUTES_PER_HOUR
  const hourLabel = wholeHours > 0 ? `${wholeHours}h` : ""
  const minuteLabel = remainingMinutes > 0 ? `${remainingMinutes}m` : ""
  return `${[hourLabel, minuteLabel].filter(Boolean).join(" ")} Working Session`
}

// A shoot day as every screen writes it, such as "Sat, Oct 31, 2026", in the
// browser's language. The day is read as a calendar day, so no timezone moves it.
export function formatShootDate(shootDateIso: string): string {
  return formatCalendarDate(shootDateIso, "weekdayDate")
}

// The words a person may type to find a plan by its shoot day: the date as the
// row shows it, the month with its year in long and short form ("March 2027" and
// "Mar 2027"), and the ISO date. The month names follow the browser's language,
// as the date on the row does. The search joins these with the plan's other
// words, so "March", "Mar 2027" and "2027" all find a plan shot in March 2027.
export function shootDateSearchWords(shootDateIso: string): string[] {
  return [
    formatShootDate(shootDateIso),
    formatCalendarDate(shootDateIso, "longMonthYear"),
    formatCalendarDate(shootDateIso, "shortMonthYear"),
    shootDateIso,
  ]
}

// The most specific place the schedule names: the spot, then the
// neighborhood, then the borough, then the city. "Brooklyn" shows as Brooklyn,
// not as New York, the city it belongs to. Null when the user named none.
export function mostSpecificPlaceName(shootSchedule: ShootSchedule): string | null {
  return (
    shootSchedule.place_name ??
    shootSchedule.neighborhood ??
    shootSchedule.sublocality ??
    shootSchedule.locality
  )
}

// The neighborhood and borough of a place as one line, such as "Dumbo,
// Brooklyn", so a card shows which part of the city the place is in. A part
// that repeats the place's own name or the part before it is left out, so the
// Trastevere card does not read "Trastevere" twice. Null when nothing is left.
export function formatPlaceArea(
  place: { neighborhood: string | null; sublocality: string | null },
  placeName: string | null,
): string | null {
  const areaParts: string[] = []
  for (const areaPart of [place.neighborhood, place.sublocality]) {
    if (areaPart === null || areaPart === "") {
      continue
    }
    const repeatsAShownName = [placeName, ...areaParts].some(
      (shownName) => shownName !== null && shownName.toLowerCase() === areaPart.toLowerCase(),
    )
    if (!repeatsAShownName) {
      areaParts.push(areaPart)
    }
  }
  return areaParts.length > 0 ? areaParts.join(", ") : null
}

// The place of a shoot as one label, such as "Vizcaya Museum, Florida". The
// most specific place the schedule names comes first, then the state. Null
// when the user gave neither.
export function formatLocation(shootSchedule: ShootSchedule): string | null {
  const placeLabel = mostSpecificPlaceName(shootSchedule)
  const locationParts = [placeLabel, shootSchedule.administrative_area_level_1].filter(
    (part): part is string => part !== null && part !== "",
  )
  return locationParts.length > 0 ? locationParts.join(", ") : null
}

// A place's name followed by its address, such as "Vizcaya Museum, 3251 South
// Miami Avenue, Miami, Florida 33129, United States". A geocoder's address often
// starts with the place's own name, and then the address alone is returned so the
// name is not written twice.
export function formatNameWithAddress(placeName: string, formattedAddress: string): string {
  const addressStartsWithName = formattedAddress.toLowerCase().startsWith(placeName.toLowerCase())
  return addressStartsWithName ? formattedAddress : `${placeName}, ${formattedAddress}`
}

// A place's name and its address as two separate lines, so a card can show
// "Brickell City Centre" on one line and "701 South Miami Avenue, Miami, Florida"
// on the next. A geocoder's address often starts with the place's own name; that
// leading name is removed from the address, because the name already has its own
// line. Falls back to the whole address when removing the name leaves nothing.
export function splitNameAndAddress(
  placeName: string,
  formattedAddress: string,
): { placeName: string; addressWithoutName: string } {
  const addressStartsWithName = formattedAddress.toLowerCase().startsWith(placeName.toLowerCase())
  if (!addressStartsWithName) {
    return { placeName, addressWithoutName: formattedAddress }
  }
  const remainingAddress = formattedAddress.slice(placeName.length).replace(/^[\s,]+/, "")
  return { placeName, addressWithoutName: remainingAddress === "" ? formattedAddress : remainingAddress }
}

// A one-line address as the lines of a postal address: the street, then the
// city, state and zip, then the country. "701 South Miami Avenue, Miami, FL
// 33131, United States" becomes ["701 South Miami Avenue", "Miami, FL 33131",
// "United States"]. The address is split at its commas, and the last two or three
// parts are taken as the region and the country, because the street is the only
// part that can hold more than one comma ("Suite 5, 701 Brickell Avenue"). An
// address with four or more parts ends with a country. One with three parts has
// none, which is how `splitNameAndAddress` leaves a US address, so its last two
// parts are the city and the state.
export function splitAddressIntoLines(formattedAddress: string): string[] {
  const addressParts = formattedAddress
    .split(",")
    .map((addressPart) => addressPart.trim())
    .filter((addressPart) => addressPart !== "")
  const hasCountry = addressParts.length >= 4
  const regionPartCount = Math.min(2, addressParts.length - 1)
  const countryPartCount = hasCountry ? 1 : 0
  const streetPartCount = addressParts.length - regionPartCount - countryPartCount
  if (streetPartCount <= 0) {
    return addressParts
  }
  const streetLine = addressParts.slice(0, streetPartCount).join(", ")
  const regionLine = addressParts.slice(streetPartCount, streetPartCount + regionPartCount).join(", ")
  const countryLines = addressParts.slice(addressParts.length - countryPartCount)
  return [streetLine, regionLine, ...countryLines].filter((addressLine) => addressLine !== "")
}

// The place a schedule names as one label before a location is approved. When the
// schedule names a landmark with a known address, the label is the landmark's
// name and address. Otherwise it is every level the schedule has, from the most
// specific to the country, such as "Dumbo, Brooklyn, New York, United States". A
// level that repeats one already shown is left out, so New York as a city and as
// a state is written once. Null when the user named no place.
export function formatLocationWithFullAddress(
  shootSchedule: ShootSchedule,
  landmarkFormattedAddress: string | null,
): string | null {
  if (shootSchedule.place_name && landmarkFormattedAddress) {
    return formatNameWithAddress(shootSchedule.place_name, landmarkFormattedAddress)
  }
  const placeLevels = [
    shootSchedule.place_name,
    shootSchedule.neighborhood,
    shootSchedule.sublocality,
    shootSchedule.locality,
    shootSchedule.administrative_area_level_1,
    shootSchedule.country,
  ]
  const shownLevels: string[] = []
  for (const placeLevel of placeLevels) {
    if (placeLevel === null || placeLevel === "") {
      continue
    }
    const repeatsAShownLevel = shownLevels.some((shownLevel) => shownLevel.toLowerCase() === placeLevel.toLowerCase())
    if (!repeatsAShownLevel) {
      shownLevels.push(placeLevel)
    }
  }
  return shownLevels.length > 0 ? shownLevels.join(", ") : null
}

// The day of a shoot as one label. A named day that is not a calendar date yet
// ("tomorrow") still shows.
export function shootDateLabelOf(shootSchedule: ShootSchedule): string | null {
  return shootSchedule.shoot_date ? formatShootDate(shootSchedule.shoot_date) : relativeDayPhrase(shootSchedule.relative_day)
}
