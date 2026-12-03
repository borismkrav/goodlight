import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react"
import type { TemperatureUnit, WeatherChart, WeatherChartPoint } from "../../api/types.ts"
import { convertCelsiusToUnit } from "../../units/measurementUnits.ts"
import { formatClockTime, timeMillisecondsOf } from "../sun/sunMath.ts"
import { timeTickMillisecondsBetween } from "../chartTimeAxis.ts"
import { ScrollArea } from "../ScrollArea.tsx"
import { formatPercent, formatTemperature, nearestWeatherPointIndex } from "./weatherMath.ts"

// The plot uses the same left and right edges as the sun chart's, so when the
// two are stacked a time lines up vertically between them.
const VIEW_WIDTH = 1000
const VIEW_HEIGHT = 250
const PLOT_LEFT = 56
const PLOT_RIGHT = 976
const PLOT_TOP = 20
const PLOT_BOTTOM = 206
const AXIS_LABEL_Y = 228
const RIGHT_AXIS_LABEL_X = PLOT_RIGHT + 6

const CLOUD_TICK_PERCENTS = [0, 25, 50, 75, 100]
const TEMPERATURE_PADDING_DEGREES = 2
const MINIMUM_TEMPERATURE_SPAN_DEGREES = 4

const CALLOUT_WIDTH = 170
const CALLOUT_HEIGHT = 62

type Series = (number | null)[]

type ChartScale = {
  xOf: (timeMilliseconds: number) => number
  timeOf: (viewX: number) => number
  cloudYOf: (cloudPercent: number) => number
  // Takes a temperature already converted to the person's unit.
  temperatureYOf: (shownTemperature: number) => number
  temperatureTicks: number[]
}

// The chart is drawn in the person's unit, so the scale's range, ticks and
// `temperatureYOf` all work in degrees of `temperatureUnit`, not Celsius.
// A temperature from the forecast converted to the person's unit, or null when
// the provider left it out.
function shownTemperatureOf({
  temperatureCelsius,
  temperatureUnit,
}: {
  temperatureCelsius: number | null
  temperatureUnit: TemperatureUnit
}): number | null {
  return temperatureCelsius === null ? null : convertCelsiusToUnit({ temperatureCelsius, temperatureUnit })
}

function buildChartScale({
  weatherChart,
  temperatureUnit,
}: {
  weatherChart: WeatherChart
  temperatureUnit: TemperatureUnit
}): ChartScale {
  const chartStartMilliseconds = timeMillisecondsOf(weatherChart.chart_start)
  const chartDurationMilliseconds = timeMillisecondsOf(weatherChart.chart_end) - chartStartMilliseconds
  const temperatures = weatherChart.points
    .map((point) => shownTemperatureOf({ temperatureCelsius: point.temperature_c, temperatureUnit }))
    .filter((temperature): temperature is number => temperature !== null)
  const lowestTemperature = temperatures.length > 0 ? Math.min(...temperatures) : 0
  const highestTemperature = temperatures.length > 0 ? Math.max(...temperatures) : 0
  const spanPadding = Math.max(TEMPERATURE_PADDING_DEGREES, (MINIMUM_TEMPERATURE_SPAN_DEGREES - (highestTemperature - lowestTemperature)) / 2)
  const bottomDegrees = lowestTemperature - spanPadding
  const topDegrees = highestTemperature + spanPadding
  return {
    xOf: (timeMilliseconds) =>
      PLOT_LEFT + ((timeMilliseconds - chartStartMilliseconds) / chartDurationMilliseconds) * (PLOT_RIGHT - PLOT_LEFT),
    timeOf: (viewX) =>
      chartStartMilliseconds + ((viewX - PLOT_LEFT) / (PLOT_RIGHT - PLOT_LEFT)) * chartDurationMilliseconds,
    cloudYOf: (cloudPercent) => PLOT_TOP + ((100 - cloudPercent) / 100) * (PLOT_BOTTOM - PLOT_TOP),
    temperatureYOf: (shownTemperature) =>
      PLOT_TOP + ((topDegrees - shownTemperature) / (topDegrees - bottomDegrees)) * (PLOT_BOTTOM - PLOT_TOP),
    temperatureTicks: [bottomDegrees, (bottomDegrees + topDegrees) / 2, topDegrees],
  }
}

// A line through the values, lifted at a missing one. A value the provider
// left out is a gap in the line, never a drop to zero.
function linePathOf({
  points,
  values,
  xOf,
  yOf,
}: {
  points: WeatherChartPoint[]
  values: Series
  xOf: (timeMilliseconds: number) => number
  yOf: (value: number) => number
}): string {
  let path = ""
  let isDrawing = false
  points.forEach((point, pointIndex) => {
    const value = values[pointIndex]
    if (value === null) {
      isDrawing = false
      return
    }
    const commandLetter = isDrawing ? "L" : "M"
    path += `${commandLetter} ${xOf(timeMillisecondsOf(point.time)).toFixed(1)},${yOf(value).toFixed(1)} `
    isDrawing = true
  })
  return path.trim()
}

function clamp({ value, low, high }: { value: number; low: number; high: number }): number {
  return Math.min(high, Math.max(low, value))
}

type WeatherTrendChartProps = {
  weatherChart: WeatherChart
  // The unit the temperature line and its axis are drawn in. The caller passes
  // it so the PDF, which is outside the signed-in app, can use the same chart.
  temperatureUnit: TemperatureUnit
  selectedTimeMilliseconds: number
  onSelectTimeMilliseconds: (timeMilliseconds: number) => void
}

// Cloud cover (filled) and chance of rain (dotted line), both on the left axis
// in percent, and air temperature (a line, on the right axis in degrees) through the shoot window and the hour on
// either side. The marker can be dragged, or moved with the arrow keys, and it
// shares its time with the sun chart: moving either one moves both.
export function WeatherTrendChart({
  weatherChart,
  temperatureUnit,
  selectedTimeMilliseconds,
  onSelectTimeMilliseconds,
}: WeatherTrendChartProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [isMarkerFocused, setIsMarkerFocused] = useState(false)

  const points = weatherChart.points
  const scale = buildChartScale({ weatherChart, temperatureUnit })
  const chartStartMilliseconds = timeMillisecondsOf(weatherChart.chart_start)
  const chartEndMilliseconds = timeMillisecondsOf(weatherChart.chart_end)
  const shootWindowLeft = scale.xOf(timeMillisecondsOf(weatherChart.shoot_window_start))
  const shootWindowRight = scale.xOf(timeMillisecondsOf(weatherChart.shoot_window_end))
  const selectedPointIndex = nearestWeatherPointIndex({ points, timeMilliseconds: selectedTimeMilliseconds })
  const selectedPoint = points[selectedPointIndex]
  const markerX = scale.xOf(clamp({ value: selectedTimeMilliseconds, low: chartStartMilliseconds, high: chartEndMilliseconds }))
  const selectedTimeLabel = formatClockTime({ isoTime: new Date(selectedTimeMilliseconds).toISOString(), timezoneName: weatherChart.timezone_name })

  const cloudCurvePath = linePathOf({
    points,
    values: points.map((point) => point.cloud_cover_percent),
    xOf: scale.xOf,
    yOf: scale.cloudYOf,
  })
  const cloudAreaPath = `${cloudCurvePath} L ${scale.xOf(timeMillisecondsOf(points[points.length - 1].time)).toFixed(1)},${PLOT_BOTTOM} L ${scale.xOf(timeMillisecondsOf(points[0].time)).toFixed(1)},${PLOT_BOTTOM} Z`
  const precipitationCurvePath = linePathOf({
    points,
    values: points.map((point) => point.precipitation_probability_percent),
    xOf: scale.xOf,
    yOf: scale.cloudYOf,
  })
  const temperatureCurvePath = linePathOf({
    points,
    values: points.map((point) => shownTemperatureOf({ temperatureCelsius: point.temperature_c, temperatureUnit })),
    xOf: scale.xOf,
    yOf: scale.temperatureYOf,
  })
  const hasCloudCurve = cloudCurvePath.startsWith("M")

  function selectTimeAtPointer(pointerEvent: PointerEvent<SVGSVGElement>) {
    const svgRectangle = svgRef.current?.getBoundingClientRect()
    if (svgRectangle === undefined || svgRectangle.width === 0) {
      return
    }
    const viewX = ((pointerEvent.clientX - svgRectangle.left) / svgRectangle.width) * VIEW_WIDTH
    onSelectTimeMilliseconds(clamp({ value: scale.timeOf(viewX), low: chartStartMilliseconds, high: chartEndMilliseconds }))
  }

  function handlePointerDown(pointerEvent: PointerEvent<SVGSVGElement>) {
    pointerEvent.currentTarget.setPointerCapture(pointerEvent.pointerId)
    setIsDragging(true)
    selectTimeAtPointer(pointerEvent)
  }

  function handlePointerMove(pointerEvent: PointerEvent<SVGSVGElement>) {
    if (isDragging) {
      selectTimeAtPointer(pointerEvent)
    }
  }

  function handlePointerEnd() {
    setIsDragging(false)
  }

  // The arrow keys step from one forecast point to the next, so each press
  // moves by the forecast's own 15-minute spacing.
  function handleKeyDown(keyboardEvent: KeyboardEvent<SVGGElement>) {
    const lastPointIndex = points.length - 1
    const keyToNextIndex: Record<string, number> = {
      ArrowLeft: selectedPointIndex - 1,
      ArrowDown: selectedPointIndex - 1,
      ArrowRight: selectedPointIndex + 1,
      ArrowUp: selectedPointIndex + 1,
      Home: 0,
      End: lastPointIndex,
    }
    const nextIndex = keyToNextIndex[keyboardEvent.key]
    if (nextIndex === undefined) {
      return
    }
    keyboardEvent.preventDefault()
    const nextPoint = points[clamp({ value: nextIndex, low: 0, high: lastPointIndex })]
    onSelectTimeMilliseconds(clamp({ value: timeMillisecondsOf(nextPoint.time), low: chartStartMilliseconds, high: chartEndMilliseconds }))
  }

  const calloutLeft = clamp({ value: markerX - CALLOUT_WIDTH / 2, low: PLOT_LEFT, high: PLOT_RIGHT - CALLOUT_WIDTH })
  const selectedShownTemperature = shownTemperatureOf({ temperatureCelsius: selectedPoint.temperature_c, temperatureUnit })
  const markerTopY = selectedShownTemperature === null ? PLOT_TOP + 40 : scale.temperatureYOf(selectedShownTemperature)
  const calloutIsBelowMarker = markerTopY - CALLOUT_HEIGHT - 16 < PLOT_TOP
  const calloutTop = calloutIsBelowMarker ? markerTopY + 16 : markerTopY - CALLOUT_HEIGHT - 16

  return (
    <ScrollArea scrollDirection="horizontal" className="relative w-full select-none">
      <div className="min-w-170">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${VIEW_WIDTH} ${VIEW_HEIGHT}`}
          className={`h-auto w-full touch-none overflow-visible ${isDragging ? "cursor-grabbing" : "cursor-pointer"}`}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerEnd}
          onPointerCancel={handlePointerEnd}
        >
          <defs>
            <linearGradient id="weatherCloudFill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" style={{ stopColor: "var(--color-info)" }} stopOpacity="0.3" />
              <stop offset="100%" style={{ stopColor: "var(--color-info)" }} stopOpacity="0.02" />
            </linearGradient>
            <pattern id="weatherShootWindowStripe" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="8" stroke="var(--color-primary-container)" strokeOpacity="0.14" strokeWidth="1.5" />
            </pattern>
            <clipPath id="weatherPlotClip">
              <rect x={PLOT_LEFT} y={PLOT_TOP} width={PLOT_RIGHT - PLOT_LEFT} height={PLOT_BOTTOM - PLOT_TOP} />
            </clipPath>
          </defs>

          {CLOUD_TICK_PERCENTS.map((tickPercent) => (
            <g key={tickPercent}>
              <line
                x1={PLOT_LEFT}
                x2={PLOT_RIGHT}
                y1={scale.cloudYOf(tickPercent)}
                y2={scale.cloudYOf(tickPercent)}
                className="stroke-surface-container-highest"
                strokeDasharray="3 3"
                strokeWidth="1"
              />
              <text x={PLOT_LEFT - 8} y={scale.cloudYOf(tickPercent) + 3} textAnchor="end" className="fill-info text-chart-sm font-medium">
                {tickPercent}%
              </text>
            </g>
          ))}
          {scale.temperatureTicks.map((tickTemperature) => (
            <text key={tickTemperature} x={RIGHT_AXIS_LABEL_X} y={scale.temperatureYOf(tickTemperature) + 3} className="fill-primary text-chart-sm font-medium">
              {Math.round(tickTemperature)}°
            </text>
          ))}

          <rect
            x={shootWindowLeft}
            y={PLOT_TOP}
            width={shootWindowRight - shootWindowLeft}
            height={PLOT_BOTTOM - PLOT_TOP}
            fill="url(#weatherShootWindowStripe)"
            className="stroke-primary-container/40"
            strokeWidth="1"
          />
          <g transform={`translate(${shootWindowLeft + 6}, ${PLOT_BOTTOM - 26})`}>
            <rect width="92" height="18" rx="4" className="fill-surface-container-low stroke-primary-container/50" strokeWidth="1" />
            <text x="9" y="12.5" className="fill-primary text-chart-sm font-semibold">
              Shoot window
            </text>
          </g>

          <g clipPath="url(#weatherPlotClip)">
            {hasCloudCurve ? <path d={cloudAreaPath} fill="url(#weatherCloudFill)" /> : null}
            <path d={cloudCurvePath} fill="none" className="stroke-info" strokeWidth="2" strokeDasharray="5 3" strokeLinecap="round" strokeLinejoin="round" />
            <path d={precipitationCurvePath} fill="none" className="stroke-chart-precipitation" strokeWidth="2" strokeDasharray="1 4" strokeLinecap="round" strokeLinejoin="round" />
            <path d={temperatureCurvePath} fill="none" className="stroke-primary" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          </g>

          <line x1={PLOT_LEFT} x2={PLOT_RIGHT} y1={PLOT_BOTTOM} y2={PLOT_BOTTOM} className="stroke-surface-container-highest" strokeWidth="1" />
          {timeTickMillisecondsBetween({ chartStartMilliseconds, chartEndMilliseconds }).map((tickMilliseconds) => (
            <g key={tickMilliseconds}>
              <line x1={scale.xOf(tickMilliseconds)} x2={scale.xOf(tickMilliseconds)} y1={PLOT_BOTTOM} y2={PLOT_BOTTOM + 5} className="stroke-outline-variant" strokeWidth="1" />
              <text x={scale.xOf(tickMilliseconds)} y={AXIS_LABEL_Y} textAnchor="middle" className="fill-outline text-chart-sm">
                {formatClockTime({ isoTime: new Date(tickMilliseconds).toISOString(), timezoneName: weatherChart.timezone_name })}
              </text>
            </g>
          ))}

          <line x1={markerX} x2={markerX} y1={PLOT_TOP} y2={PLOT_BOTTOM} className="stroke-primary/60" strokeWidth="1.5" strokeDasharray="2 3" />
          {selectedPoint.cloud_cover_percent === null ? null : (
            <circle cx={markerX} cy={scale.cloudYOf(selectedPoint.cloud_cover_percent)} r="4.5" className="fill-info stroke-surface" strokeWidth="2" />
          )}
          <g transform={`translate(${markerX}, ${markerTopY})`}>
            <g
              role="slider"
              tabIndex={0}
              aria-label="Time of day"
              aria-valuemin={0}
              aria-valuemax={points.length - 1}
              aria-valuenow={selectedPointIndex}
              aria-valuetext={`${selectedTimeLabel}, ${formatTemperature({ temperatureCelsius: selectedPoint.temperature_c, temperatureUnit })}, ${formatPercent(selectedPoint.cloud_cover_percent)} cloud cover, ${formatPercent(selectedPoint.precipitation_probability_percent)} chance of rain`}
              className={`outline-none ${isDragging ? "cursor-grabbing" : "cursor-grab"}`}
              onKeyDown={handleKeyDown}
              onFocus={() => setIsMarkerFocused(true)}
              onBlur={() => setIsMarkerFocused(false)}
            >
              <circle r="18" fill="transparent" />
              {isMarkerFocused ? <circle r="14" fill="none" className="stroke-on-surface" strokeWidth="1.5" strokeDasharray="3 2" /> : null}
              <circle r="5.5" className="fill-on-surface stroke-primary" strokeWidth="2" />
            </g>
          </g>

          <g transform={`translate(${calloutLeft}, ${calloutTop})`} className="pointer-events-none">
            <rect width={CALLOUT_WIDTH} height={CALLOUT_HEIGHT} rx="8" className="fill-surface stroke-primary-container/70" strokeWidth="1.2" />
            <text x="12" y="19" className="fill-primary text-chart-md font-semibold">
              {selectedTimeLabel}
            </text>
            <text x="12" y="35" className="fill-on-surface text-chart-sm font-medium">
              {formatTemperature({ temperatureCelsius: selectedPoint.temperature_c, temperatureUnit })} · {formatPercent(selectedPoint.cloud_cover_percent)} cloud
            </text>
            <text x="12" y="51" className="fill-chart-precipitation text-chart-sm font-medium">
              {formatPercent(selectedPoint.precipitation_probability_percent)} chance of rain
            </text>
          </g>
        </svg>
      </div>
    </ScrollArea>
  )
}
