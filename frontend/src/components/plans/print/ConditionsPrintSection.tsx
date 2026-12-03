import type { Person, SunChart } from "../../../api/types.ts"
import type { PrintedConditions } from "../../../hooks/usePlanPrintContent.ts"
import { SolarTrajectoryChart } from "../../sun/SolarTrajectoryChart.tsx"
import { initialPointIndexOf } from "../../sun/sunMath.ts"
import { WeatherChartLegend } from "../../weather/WeatherChartLegend.tsx"
import { WeatherReadoutTiles } from "../../weather/WeatherReadoutTiles.tsx"
import { WeatherTrendChart } from "../../weather/WeatherTrendChart.tsx"
import {
  formatForecastOpeningDate,
  initialTimeMillisecondsOf,
  nearestWeatherPointIndex,
} from "../../weather/weatherMath.ts"
import { PrintEmptyMessage, PrintGroupHeading } from "./PrintSectionParts.tsx"

// Paper has no mouse, so the charts print without a dragged time. They mark the
// middle of the shoot window, which is also where the plan screen puts the
// marker until someone drags it, and the wind and visibility tiles are read at
// that same moment.
function doNothingOnPaper(): void {}

const MARKED_AT_MIDDLE_NOTE = "Marked at the middle of the shoot window"

type SunPrintBlockProps = {
  sunChart: SunChart
}

// The sun's height through the shoot window, as the Light & Weather tab draws
// it. The compass, shadow length and key times stay on screen only, so the
// light and the forecast fit together on one printed page.
function SunPrintBlock({ sunChart }: SunPrintBlockProps) {
  return (
    <div className="flex flex-col gap-4">
      <PrintGroupHeading detail={MARKED_AT_MIDDLE_NOTE}>Natural light</PrintGroupHeading>
      <SolarTrajectoryChart
        sunChart={sunChart}
        selectedPointIndex={initialPointIndexOf(sunChart)}
        onSelectPointIndex={doNothingOnPaper}
      />
    </div>
  )
}

type WeatherPrintBlockProps = {
  conditions: PrintedConditions
  person: Person
}

// The forecast chart and the wind and visibility tiles, in the person's own
// units, or a sentence saying when the forecast opens.
function WeatherPrintBlock({ conditions, person }: WeatherPrintBlockProps) {
  const { weatherChart, forecastOpening } = conditions
  if (weatherChart === null) {
    return (
      <div className="flex flex-col gap-4">
        <PrintGroupHeading>Weather forecast</PrintGroupHeading>
        <PrintEmptyMessage
          message={
            forecastOpening === null
              ? "The forecast is not available for this plan yet."
              : `Forecast opens on ${formatForecastOpeningDate(forecastOpening.availableOn)}. ${forecastOpening.detail}`
          }
        />
      </div>
    )
  }
  const timeMilliseconds = initialTimeMillisecondsOf(weatherChart)
  const middleOfShootWindowPoint =
    weatherChart.points[nearestWeatherPointIndex({ points: weatherChart.points, timeMilliseconds })]

  return (
    <div className="flex flex-col gap-4">
      <PrintGroupHeading detail={MARKED_AT_MIDDLE_NOTE}>
        Weather forecast
      </PrintGroupHeading>
      <div className="flex flex-col">
        <WeatherChartLegend temperatureUnit={person.temperature_unit} />
        <WeatherTrendChart
          weatherChart={weatherChart}
          temperatureUnit={person.temperature_unit}
          selectedTimeMilliseconds={timeMilliseconds}
          onSelectTimeMilliseconds={doNothingOnPaper}
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <WeatherReadoutTiles weatherPoint={middleOfShootWindowPoint} distanceUnit={person.distance_unit} />
      </div>
    </div>
  )
}

type ConditionsPrintSectionProps = {
  person: Person
  conditions: PrintedConditions | null
}

// The Light & Weather tab on paper: the sun's height curve, then the forecast,
// all read before the page said it was ready. Both charts form one block that
// the printer keeps on a single page, so the light and the weather can be read
// side by side. A plan with no approved location has neither chart, so the
// section says so instead of printing an empty page.
export function ConditionsPrintSection({ person, conditions }: ConditionsPrintSectionProps) {
  const hasNothingToShow =
    conditions === null ||
    (conditions.sunChart === null && conditions.weatherChart === null && conditions.forecastOpening === null)
  if (hasNothingToShow) {
    return <PrintEmptyMessage message="Approve a location and set the shoot window to see the light and the weather." />
  }
  return (
    <div className="flex flex-col gap-8 break-inside-avoid">
      {conditions.sunChart === null ? null : <SunPrintBlock sunChart={conditions.sunChart} />}
      <WeatherPrintBlock conditions={conditions} person={person} />
    </div>
  )
}
