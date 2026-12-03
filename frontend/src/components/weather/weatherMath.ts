import type { WeatherChart, WeatherChartPoint } from "../../api/types.ts"
import { formatCalendarDate } from "../../dateFormat.ts"
import type { DistanceUnit, TemperatureUnit } from "../../api/types.ts"
import {
  convertCelsiusToUnit,
  convertKilometersPerHourToUnit,
  convertMetersToUnit,
  distanceUnitSymbolOf,
  speedUnitSymbolOf,
  temperatureUnitSymbolOf,
} from "../../units/measurementUnits.ts"
import { compassNameOf, timeMillisecondsOf } from "../sun/sunMath.ts"

// Helpers the weather graph and its readouts share. The weather numbers come
// from the server; this file only turns them into labels and picks the point
// nearest the scrubber.

// How far you can see, in kilometres, and what a photographer should call it.
// These are the usual meteorological cut-offs between clear air, haze, and mist.
const CLEAR_VISIBILITY_KM = 10
const SLIGHT_HAZE_VISIBILITY_KM = 5
const HAZY_VISIBILITY_KM = 2

const METERS_PER_KILOMETER = 1000
const NO_VALUE_LABEL = "—"

// The index of the forecast point closest in time to `timeMilliseconds`. The
// readouts show the numbers of this point, so every number is one the server
// returned.
export function nearestWeatherPointIndex({
  points,
  timeMilliseconds,
}: {
  points: WeatherChartPoint[]
  timeMilliseconds: number
}): number {
  let nearestIndex = 0
  let nearestDistanceMilliseconds = Infinity
  points.forEach((point, pointIndex) => {
    const distanceMilliseconds = Math.abs(timeMillisecondsOf(point.time) - timeMilliseconds)
    if (distanceMilliseconds < nearestDistanceMilliseconds) {
      nearestIndex = pointIndex
      nearestDistanceMilliseconds = distanceMilliseconds
    }
  })
  return nearestIndex
}

// The time to show before the user drags: the middle of the shoot window.
export function initialTimeMillisecondsOf(weatherChart: WeatherChart): number {
  return (timeMillisecondsOf(weatherChart.shoot_window_start) + timeMillisecondsOf(weatherChart.shoot_window_end)) / 2
}

export function formatTemperature({
  temperatureCelsius,
  temperatureUnit,
}: {
  temperatureCelsius: number | null
  temperatureUnit: TemperatureUnit
}): string {
  if (temperatureCelsius === null) {
    return NO_VALUE_LABEL
  }
  const shownTemperature = convertCelsiusToUnit({ temperatureCelsius, temperatureUnit })
  return `${Math.round(shownTemperature)}${temperatureUnitSymbolOf(temperatureUnit)}`
}

export function formatPercent(percent: number | null): string {
  return percent === null ? NO_VALUE_LABEL : `${Math.round(percent)}%`
}

export function formatWindSpeed({
  speedKilometersPerHour,
  distanceUnit,
}: {
  speedKilometersPerHour: number | null
  distanceUnit: DistanceUnit
}): string {
  if (speedKilometersPerHour === null) {
    return NO_VALUE_LABEL
  }
  const shownSpeed = convertKilometersPerHourToUnit({ speedKilometersPerHour, distanceUnit })
  return `${Math.round(shownSpeed)} ${speedUnitSymbolOf(distanceUnit)}`
}

// The wind direction is where the wind comes from, so 315° reads "From NW".
export function formatWindDirection(directionDegrees: number | null): string {
  return directionDegrees === null ? NO_VALUE_LABEL : `From ${compassNameOf(directionDegrees)}`
}

// Whole units once the air is clear (10 km or more, whichever unit is shown),
// because the exact figure stops mattering, and one decimal below that.
export function formatVisibility({
  visibilityMeters,
  distanceUnit,
}: {
  visibilityMeters: number | null
  distanceUnit: DistanceUnit
}): string {
  if (visibilityMeters === null) {
    return NO_VALUE_LABEL
  }
  const isClear = visibilityMeters / METERS_PER_KILOMETER >= CLEAR_VISIBILITY_KM
  const decimalPlaces = isClear ? 0 : 1
  const shownDistance = convertMetersToUnit({ distanceMeters: visibilityMeters, distanceUnit })
  return `${shownDistance.toFixed(decimalPlaces)} ${distanceUnitSymbolOf(distanceUnit)}`
}

export function visibilityLabelOf(visibilityMeters: number | null): string | undefined {
  if (visibilityMeters === null) {
    return undefined
  }
  const visibilityKilometers = visibilityMeters / METERS_PER_KILOMETER
  if (visibilityKilometers >= CLEAR_VISIBILITY_KM) {
    return "Clear air"
  }
  if (visibilityKilometers >= SLIGHT_HAZE_VISIBILITY_KM) {
    return "Slight haze"
  }
  if (visibilityKilometers >= HAZY_VISIBILITY_KM) {
    return "Hazy"
  }
  return "Poor visibility"
}

// The date a forecast opens, such as "Oct 2", from a "YYYY-MM-DD" string. The
// string is a calendar date with no timezone, so no timezone moves it.
export function formatForecastOpeningDate(availableOn: string): string {
  return formatCalendarDate(availableOn, "monthDay")
}
