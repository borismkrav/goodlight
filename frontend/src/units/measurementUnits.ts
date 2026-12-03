import type { DistanceUnit, TemperatureUnit } from "../api/types.ts"

// The units a person can pick on the Appearance settings page, and the
// conversions from what the server sends. The forecast always arrives in
// Celsius, kilometres per hour and metres (see `WeatherChartPoint`), so every
// screen that shows one of these numbers converts it here and nowhere else.

const KILOMETERS_PER_MILE = 1.609344
const METERS_PER_MILE = 1609.344
const METERS_PER_KILOMETER = 1000

// 20 °C is 68 °F: multiply by 9/5, then add 32.
export function convertCelsiusToUnit({
  temperatureCelsius,
  temperatureUnit,
}: {
  temperatureCelsius: number
  temperatureUnit: TemperatureUnit
}): number {
  return temperatureUnit === "fahrenheit" ? (temperatureCelsius * 9) / 5 + 32 : temperatureCelsius
}

// The suffix written after a temperature, such as "°F".
export function temperatureUnitSymbolOf(temperatureUnit: TemperatureUnit): string {
  return temperatureUnit === "fahrenheit" ? "°F" : "°C"
}

// 100 km/h is about 62 mph.
export function convertKilometersPerHourToUnit({
  speedKilometersPerHour,
  distanceUnit,
}: {
  speedKilometersPerHour: number
  distanceUnit: DistanceUnit
}): number {
  return distanceUnit === "miles" ? speedKilometersPerHour / KILOMETERS_PER_MILE : speedKilometersPerHour
}

// The suffix written after a speed: "mph" with miles, "km/h" with kilometres.
export function speedUnitSymbolOf(distanceUnit: DistanceUnit): string {
  return distanceUnit === "miles" ? "mph" : "km/h"
}

// 10,000 m is 10 km, or about 6.2 mi.
export function convertMetersToUnit({
  distanceMeters,
  distanceUnit,
}: {
  distanceMeters: number
  distanceUnit: DistanceUnit
}): number {
  return distanceUnit === "miles" ? distanceMeters / METERS_PER_MILE : distanceMeters / METERS_PER_KILOMETER
}

// The suffix written after a distance, such as "mi".
export function distanceUnitSymbolOf(distanceUnit: DistanceUnit): string {
  return distanceUnit === "miles" ? "mi" : "km"
}
