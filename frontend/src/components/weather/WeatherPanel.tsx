import type { Plan, WeatherChart } from "../../api/types.ts"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useWeatherChart, type ForecastOpening } from "../../hooks/useWeatherChart.ts"
import { ApertureLoader } from "../ApertureLoader.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { conditionsRefreshKeyOf } from "../sun/conditionsRefreshKey.ts"
import { WeatherChartLegend } from "./WeatherChartLegend.tsx"
import { WeatherReadoutTiles } from "./WeatherReadoutTiles.tsx"
import { WeatherTrendChart } from "./WeatherTrendChart.tsx"
import { formatForecastOpeningDate, initialTimeMillisecondsOf, nearestWeatherPointIndex } from "./weatherMath.ts"

type WeatherContentProps = {
  weatherChart: WeatherChart
  // The shared scrubber time, or null until the user first drags either graph.
  selectedTimeMilliseconds: number | null
  onSelectTimeMilliseconds: (timeMilliseconds: number) => void
}

// The graph and the two readouts, all driven by the shared scrubber time.
// The readouts show the forecast point nearest that time.
function WeatherContent({ weatherChart, selectedTimeMilliseconds, onSelectTimeMilliseconds }: WeatherContentProps) {
  const timeMilliseconds = selectedTimeMilliseconds ?? initialTimeMillisecondsOf(weatherChart)
  const selectedPoint = weatherChart.points[nearestWeatherPointIndex({ points: weatherChart.points, timeMilliseconds })]
  const { temperature_unit: temperatureUnit, distance_unit: distanceUnit } = useSelectedPerson()

  return (
    <>
      <div className="px-4 pt-5 pb-3 page-medium:px-6">
        <WeatherChartLegend temperatureUnit={temperatureUnit} />
        <WeatherTrendChart
          weatherChart={weatherChart}
          temperatureUnit={temperatureUnit}
          selectedTimeMilliseconds={timeMilliseconds}
          onSelectTimeMilliseconds={onSelectTimeMilliseconds}
        />
      </div>
      <div className="grid grid-cols-1 gap-3 border-t border-surface-container-high/60 p-5 page-medium:grid-cols-2 page-medium:p-6">
        <WeatherReadoutTiles weatherPoint={selectedPoint} distanceUnit={distanceUnit} />
      </div>
    </>
  )
}

type ForecastNotOpenYetProps = {
  forecastOpening: ForecastOpening
}

// Shown while the shoot is further away than the forecast reaches: a faded
// outline of the graph under a frosted message that says when it opens.
function ForecastNotOpenYet({ forecastOpening }: ForecastNotOpenYetProps) {
  return (
    <div className="relative flex min-h-35 items-center justify-center overflow-hidden">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 px-6 py-5 opacity-20 blur-2xs">
        <svg viewBox="0 0 1000 200" preserveAspectRatio="none" className="h-full w-full">
          <path d="M 0,150 Q 250,90 500,130 T 1000,70" fill="none" className="stroke-outline" strokeWidth="2" />
          <path d="M 0,170 C 300,150 600,90 1000,60" fill="none" className="stroke-outline" strokeDasharray="6 5" strokeWidth="2" />
        </svg>
      </div>
      <div className="absolute inset-0 bg-gradient-to-b from-surface-container-lowest/85 via-surface-container-lowest/70 to-surface-container-lowest/90 backdrop-blur-md" />
      <div className="relative layer-raised mx-auto flex max-w-xl flex-col items-center px-6 py-6 text-center">
        <h3 className="mb-2 text-title-lg font-semibold tracking-tight text-on-surface">
          Forecast opens on <span className="text-primary">{formatForecastOpeningDate(forecastOpening.availableOn)}</span>
        </h3>
        <p className="max-w-md text-body-lg leading-relaxed text-on-surface-variant">{forecastOpening.detail}</p>
      </div>
    </div>
  )
}

type WeatherPanelProps = {
  plan: Plan
  selectedTimeMilliseconds: number | null
  onSelectTimeMilliseconds: (timeMilliseconds: number) => void
}

// The weather section of the plan screen. It reads the forecast for the plan's
// approved location and shoot window, and shows the loading, error, and
// "forecast not open yet" states around it.
export function WeatherPanel({ plan, selectedTimeMilliseconds, onSelectTimeMilliseconds }: WeatherPanelProps) {
  const { weatherChart, forecastOpening, errorMessage, isLoading } = useWeatherChart(
    plan.plan_id,
    conditionsRefreshKeyOf(plan),
  )

  return (
    <div className="overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-low shadow-floating">
      <div className="flex items-center gap-3 border-b border-surface-container-high/60 bg-surface-container-low/80 p-5 page-medium:px-6 page-medium:py-4">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center self-start rounded-shape-sm border border-primary/20 bg-primary-container/15 text-primary">
          <MaterialIcon size="md" name="partly_cloudy_day" />
        </div>
        <div className="flex flex-col gap-1">
          <h2 className="text-title-lg font-semibold tracking-tight text-on-surface">Weather Forecast</h2>
          <p className="text-label-md text-outline">Drag the marker to see conditions at any time. The sun path moves with it.</p>
        </div>
      </div>
      {isLoading ? (
        <div className="flex min-h-65 items-center justify-center">
          <ApertureLoader sizePixels={32} />
        </div>
      ) : null}
      {forecastOpening !== null ? <ForecastNotOpenYet forecastOpening={forecastOpening} /> : null}
      {errorMessage !== null && forecastOpening === null ? (
        <div className="p-5 page-medium:p-6">
          <ErrorMessage message={errorMessage} />
        </div>
      ) : null}
      {weatherChart !== null ? (
        <WeatherContent
          weatherChart={weatherChart}
          selectedTimeMilliseconds={selectedTimeMilliseconds}
          onSelectTimeMilliseconds={onSelectTimeMilliseconds}
        />
      ) : null}
    </div>
  )
}
