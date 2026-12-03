import { motion, useReducedMotion } from "motion/react"
import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react"
import type { SunChart, SunChartEvent } from "../../api/types.ts"
import { timeTickMillisecondsBetween } from "../chartTimeAxis.ts"
import { ScrollArea } from "../ScrollArea.tsx"
import {
  compassNameOf,
  formatClockTime,
  formatElevation,
  formatElevationTick,
  isBlueHour,
  isGoldenHour,
  nearestPointIndex,
  phaseAt,
  sunEventKeyOf,
  timeMillisecondsOf,
  type SunPhase,
} from "./sunMath.ts"

// The chart is drawn in a fixed coordinate box and scaled to the card's width.
// Keeping the box fixed lets the pointer position be turned back into a time
// with one multiplication.
const VIEW_WIDTH = 1000
const VIEW_HEIGHT = 380
const PLOT_LEFT = 56
const PLOT_RIGHT = 976
const PLOT_TOP = 20
const PLOT_BOTTOM = 336
const AXIS_LABEL_Y = 358

// Elevation range always includes the horizon and the bottom of blue hour, so a
// short evening window still shows the sun sinking below the line.
const MINIMUM_VISIBLE_TOP_DEGREES = 10
const MINIMUM_VISIBLE_BOTTOM_DEGREES = -8
const ELEVATION_PADDING_DEGREES = 3

const KEYBOARD_STEP_POINTS = 1
const KEYBOARD_BIG_STEP_POINTS = 3

const BAND_LABEL_MINIMUM_WIDTH = 74

const SUN_COLOR_CLASSES: Record<SunPhase, { core: string; glow: string }> = {
  golden_hour: { core: "stroke-primary-container", glow: "fill-primary-container" },
  blue_hour: { core: "stroke-chart-blue-hour", glow: "fill-chart-blue-hour" },
  daylight: { core: "stroke-chart-daylight", glow: "fill-chart-daylight" },
  night: { core: "stroke-chart-night", glow: "fill-chart-night" },
}

type ChartScale = {
  xOf: (timeMilliseconds: number) => number
  yOf: (elevationDegrees: number) => number
  timeOf: (viewX: number) => number
  elevationTicks: number[]
}

function buildChartScale(sunChart: SunChart): ChartScale {
  const chartStartMilliseconds = timeMillisecondsOf(sunChart.chart_start)
  const chartEndMilliseconds = timeMillisecondsOf(sunChart.chart_end)
  const chartDurationMilliseconds = chartEndMilliseconds - chartStartMilliseconds
  const elevations = sunChart.points.map((point) => point.elevation_degrees)
  const topDegrees = Math.max(MINIMUM_VISIBLE_TOP_DEGREES, ...elevations) + ELEVATION_PADDING_DEGREES
  const bottomDegrees = Math.min(MINIMUM_VISIBLE_BOTTOM_DEGREES, ...elevations) - ELEVATION_PADDING_DEGREES
  const degreesBetweenTicks = topDegrees - bottomDegrees > 70 ? 20 : 10
  const elevationTicks: number[] = []
  for (
    let tickDegrees = Math.ceil(bottomDegrees / degreesBetweenTicks) * degreesBetweenTicks;
    tickDegrees <= topDegrees;
    tickDegrees += degreesBetweenTicks
  ) {
    elevationTicks.push(tickDegrees)
  }
  return {
    xOf: (timeMilliseconds) =>
      PLOT_LEFT + ((timeMilliseconds - chartStartMilliseconds) / chartDurationMilliseconds) * (PLOT_RIGHT - PLOT_LEFT),
    yOf: (elevationDegrees) =>
      PLOT_TOP + ((topDegrees - elevationDegrees) / (topDegrees - bottomDegrees)) * (PLOT_BOTTOM - PLOT_TOP),
    timeOf: (viewX) =>
      chartStartMilliseconds + ((viewX - PLOT_LEFT) / (PLOT_RIGHT - PLOT_LEFT)) * chartDurationMilliseconds,
    elevationTicks,
  }
}

function clampToChart({ value, low, high }: { value: number; low: number; high: number }): number {
  return Math.min(high, Math.max(low, value))
}

type EventBandProps = {
  event: SunChartEvent
  scale: ChartScale
  chartStartMilliseconds: number
  chartEndMilliseconds: number
}

// A shaded column for golden hour or blue hour, cut off at the chart's edges.
function EventBand({ event, scale, chartStartMilliseconds, chartEndMilliseconds }: EventBandProps) {
  if (event.end === null) {
    return null
  }
  const bandLeft = scale.xOf(clampToChart({ value: timeMillisecondsOf(event.start), low: chartStartMilliseconds, high: chartEndMilliseconds }))
  const bandRight = scale.xOf(clampToChart({ value: timeMillisecondsOf(event.end), low: chartStartMilliseconds, high: chartEndMilliseconds }))
  const bandWidth = bandRight - bandLeft
  if (bandWidth <= 0) {
    return null
  }
  const bandFillClass = isGoldenHour(event.kind) ? "fill-primary-container/10" : "fill-chart-blue-hour/15"
  const bandLabelClass = isGoldenHour(event.kind) ? "fill-primary" : "fill-chart-blue-hour"
  return (
    <g>
      <rect x={bandLeft} y={PLOT_TOP} width={bandWidth} height={PLOT_BOTTOM - PLOT_TOP} className={bandFillClass} />
      {bandWidth >= BAND_LABEL_MINIMUM_WIDTH ? (
        <text
          x={bandLeft + bandWidth / 2}
          y={PLOT_TOP + 14}
          textAnchor="middle"
          className={`${bandLabelClass} text-chart-sm font-semibold tracking-wide uppercase`}
        >
          {isBlueHour(event.kind) ? "Blue hour" : "Golden hour"}
        </text>
      ) : null}
    </g>
  )
}

type SolarTrajectoryChartProps = {
  sunChart: SunChart
  selectedPointIndex: number
  onSelectPointIndex: (pointIndex: number) => void
}

// The sun's height through the shoot window and the hour on either side.
// Golden hour and blue hour are shaded, the shoot window is hatched, and the
// sun marker can be dragged (or moved with the arrow keys) along the curve.
// The panel above this component reads the marker's point to move the compass
// and the shadow numbers with it.
export function SolarTrajectoryChart({ sunChart, selectedPointIndex, onSelectPointIndex }: SolarTrajectoryChartProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [isSunFocused, setIsSunFocused] = useState(false)
  const prefersReducedMotion = useReducedMotion()

  const scale = buildChartScale(sunChart)
  const chartStartMilliseconds = timeMillisecondsOf(sunChart.chart_start)
  const chartEndMilliseconds = timeMillisecondsOf(sunChart.chart_end)
  const shootWindowLeft = scale.xOf(timeMillisecondsOf(sunChart.shoot_window_start))
  const shootWindowRight = scale.xOf(timeMillisecondsOf(sunChart.shoot_window_end))
  const selectedPoint = sunChart.points[selectedPointIndex]
  const selectedPhase = phaseAt({ sunChart, point: selectedPoint })
  const sunX = scale.xOf(timeMillisecondsOf(selectedPoint.time))
  const sunY = scale.yOf(selectedPoint.elevation_degrees)
  const horizonY = scale.yOf(0)

  const curvePath = sunChart.points
    .map((point, pointIndex) => {
      const commandLetter = pointIndex === 0 ? "M" : "L"
      return `${commandLetter} ${scale.xOf(timeMillisecondsOf(point.time)).toFixed(1)},${scale.yOf(point.elevation_degrees).toFixed(1)}`
    })
    .join(" ")
  const areaPath = `${curvePath} L ${PLOT_RIGHT},${PLOT_BOTTOM} L ${PLOT_LEFT},${PLOT_BOTTOM} Z`

  function selectPointAtPointer(pointerEvent: PointerEvent<SVGSVGElement>) {
    const svgRectangle = svgRef.current?.getBoundingClientRect()
    if (svgRectangle === undefined || svgRectangle.width === 0) {
      return
    }
    const viewX = ((pointerEvent.clientX - svgRectangle.left) / svgRectangle.width) * VIEW_WIDTH
    const timeMilliseconds = scale.timeOf(viewX)
    onSelectPointIndex(nearestPointIndex({ points: sunChart.points, timeMilliseconds }))
  }

  function handlePointerDown(pointerEvent: PointerEvent<SVGSVGElement>) {
    pointerEvent.currentTarget.setPointerCapture(pointerEvent.pointerId)
    setIsDragging(true)
    selectPointAtPointer(pointerEvent)
  }

  function handlePointerMove(pointerEvent: PointerEvent<SVGSVGElement>) {
    if (isDragging) {
      selectPointAtPointer(pointerEvent)
    }
  }

  function handlePointerEnd() {
    setIsDragging(false)
  }

  function handleKeyDown(keyboardEvent: KeyboardEvent<SVGGElement>) {
    const lastPointIndex = sunChart.points.length - 1
    const keyToNextIndex: Record<string, number> = {
      ArrowLeft: selectedPointIndex - KEYBOARD_STEP_POINTS,
      ArrowDown: selectedPointIndex - KEYBOARD_STEP_POINTS,
      ArrowRight: selectedPointIndex + KEYBOARD_STEP_POINTS,
      ArrowUp: selectedPointIndex + KEYBOARD_STEP_POINTS,
      PageDown: selectedPointIndex - KEYBOARD_BIG_STEP_POINTS,
      PageUp: selectedPointIndex + KEYBOARD_BIG_STEP_POINTS,
      Home: 0,
      End: lastPointIndex,
    }
    const nextIndex = keyToNextIndex[keyboardEvent.key]
    if (nextIndex === undefined) {
      return
    }
    keyboardEvent.preventDefault()
    onSelectPointIndex(clampToChart({ value: nextIndex, low: 0, high: lastPointIndex }))
  }

  const calloutWidth = 158
  const calloutHeight = 46
  const calloutLeft = clampToChart({ value: sunX - calloutWidth / 2, low: PLOT_LEFT, high: PLOT_RIGHT - calloutWidth })
  const calloutIsBelowSun = sunY - calloutHeight - 24 < PLOT_TOP
  const calloutTop = calloutIsBelowSun ? sunY + 24 : sunY - calloutHeight - 24
  const sunColorClasses = SUN_COLOR_CLASSES[selectedPhase]
  const selectedTimeLabel = formatClockTime({ isoTime: selectedPoint.time, timezoneName: sunChart.timezone_name })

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
            <linearGradient id="sunCurveFill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--color-primary-container)" stopOpacity="0.32" />
              <stop offset="100%" stopColor="var(--color-primary-container)" stopOpacity="0.02" />
            </linearGradient>
            <pattern id="shootWindowStripe" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="8" stroke="var(--color-primary-container)" strokeOpacity="0.14" strokeWidth="1.5" />
            </pattern>
            <filter id="sunGlow" x="-100%" y="-100%" width="300%" height="300%">
              <feGaussianBlur stdDeviation="4" />
            </filter>
            <clipPath id="plotClip">
              <rect x={PLOT_LEFT} y={PLOT_TOP} width={PLOT_RIGHT - PLOT_LEFT} height={PLOT_BOTTOM - PLOT_TOP} />
            </clipPath>
          </defs>

          {scale.elevationTicks.map((tickDegrees) => (
            <g key={tickDegrees}>
              <line
                x1={PLOT_LEFT}
                x2={PLOT_RIGHT}
                y1={scale.yOf(tickDegrees)}
                y2={scale.yOf(tickDegrees)}
                className={tickDegrees === 0 ? "stroke-on-surface-variant/45" : "stroke-surface-container-highest"}
                strokeDasharray={tickDegrees === 0 ? "5 4" : "3 3"}
                strokeWidth={tickDegrees === 0 ? 1.5 : 1}
              />
              <text x={PLOT_LEFT - 8} y={scale.yOf(tickDegrees) + 3} textAnchor="end" className="fill-outline text-chart-sm font-medium">
                {formatElevationTick(tickDegrees)}
              </text>
            </g>
          ))}
          <text x={PLOT_LEFT + 6} y={horizonY - 5} className="fill-primary text-chart-sm font-semibold tracking-wider">
            HORIZON
          </text>

          {sunChart.events.map((event) => (
            <EventBand
              key={sunEventKeyOf(event)}
              event={event}
              scale={scale}
              chartStartMilliseconds={chartStartMilliseconds}
              chartEndMilliseconds={chartEndMilliseconds}
            />
          ))}

          <rect
            x={shootWindowLeft}
            y={PLOT_TOP}
            width={shootWindowRight - shootWindowLeft}
            height={PLOT_BOTTOM - PLOT_TOP}
            fill="url(#shootWindowStripe)"
            className="stroke-primary-container/40"
            strokeWidth="1"
          />
          <g transform={`translate(${shootWindowLeft + 6}, ${PLOT_BOTTOM - 32})`}>
            <rect width="112" height="24" rx="5" className="fill-surface-container-low stroke-primary-container/50" strokeWidth="1" />
            <text x="10" y="16" className="fill-primary text-chart-md font-semibold">
              Shoot window
            </text>
          </g>

          <g clipPath="url(#plotClip)">
            <path d={areaPath} fill="url(#sunCurveFill)" />
          </g>
          <path d={curvePath} fill="none" className="stroke-primary" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" clipPath="url(#plotClip)" />

          {sunChart.events
            .filter((event) => event.end === null)
            .map((event) => {
              const eventX = scale.xOf(timeMillisecondsOf(event.start))
              const labelIsOnRight = eventX < (PLOT_LEFT + PLOT_RIGHT) / 2
              return (
                <g key={sunEventKeyOf(event)}>
                  <line x1={eventX} x2={eventX} y1={PLOT_TOP} y2={PLOT_BOTTOM} className="stroke-chart-sun-event/50" strokeDasharray="3 3" strokeWidth="1" />
                  <circle cx={eventX} cy={horizonY} r="4.5" className="fill-chart-sun-event stroke-surface" strokeWidth="2" />
                  <text
                    x={eventX + (labelIsOnRight ? 6 : -6)}
                    y={PLOT_TOP + 28}
                    textAnchor={labelIsOnRight ? "start" : "end"}
                    className="fill-chart-sun-event text-chart-sm font-semibold"
                  >
                    {event.label} · {formatClockTime({ isoTime: event.start, timezoneName: sunChart.timezone_name })}
                  </text>
                </g>
              )
            })}

          <line x1={PLOT_LEFT} x2={PLOT_RIGHT} y1={PLOT_BOTTOM} y2={PLOT_BOTTOM} className="stroke-surface-container-highest" strokeWidth="1" />
          {timeTickMillisecondsBetween({ chartStartMilliseconds, chartEndMilliseconds }).map((tickMilliseconds) => (
            <g key={tickMilliseconds}>
              <line x1={scale.xOf(tickMilliseconds)} x2={scale.xOf(tickMilliseconds)} y1={PLOT_BOTTOM} y2={PLOT_BOTTOM + 5} className="stroke-outline-variant" strokeWidth="1" />
              <text x={scale.xOf(tickMilliseconds)} y={AXIS_LABEL_Y} textAnchor="middle" className="fill-outline text-chart-sm">
                {formatClockTime({ isoTime: new Date(tickMilliseconds).toISOString(), timezoneName: sunChart.timezone_name })}
              </text>
            </g>
          ))}

          <line x1={sunX} x2={sunX} y1={sunY} y2={PLOT_BOTTOM} className={`${sunColorClasses.core} opacity-50`} strokeDasharray="2 3" strokeWidth="1.2" />
          <g transform={`translate(${sunX}, ${sunY})`}>
            <circle r="16" filter="url(#sunGlow)" className={`${sunColorClasses.glow} opacity-40`} />
            {prefersReducedMotion ? null : (
              <motion.circle
                className={`${sunColorClasses.glow} pointer-events-none`}
                initial={{ r: 9, opacity: 0.5 }}
                animate={isDragging ? { r: 9, opacity: 0.5 } : { r: [9, 17, 9], opacity: [0.5, 0, 0.5] }}
                transition={{ duration: 2.4, ease: "easeInOut", repeat: isDragging ? 0 : Infinity }}
              />
            )}
            <circle r="9" className={`${sunColorClasses.glow} opacity-50`} />
            <g
              role="slider"
              tabIndex={0}
              aria-label="Time of day"
              aria-valuemin={0}
              aria-valuemax={sunChart.points.length - 1}
              aria-valuenow={selectedPointIndex}
              aria-valuetext={`${selectedTimeLabel}, sun ${Math.abs(selectedPoint.elevation_degrees).toFixed(1)}° ${selectedPoint.elevation_degrees > 0 ? "above" : "below"} the horizon`}
              className={`outline-none ${isDragging ? "cursor-grabbing" : "cursor-grab"}`}
              onKeyDown={handleKeyDown}
              onFocus={() => setIsSunFocused(true)}
              onBlur={() => setIsSunFocused(false)}
            >
              <circle r="18" fill="transparent" />
              {isSunFocused ? <circle r="14" fill="none" className="stroke-on-surface" strokeWidth="1.5" strokeDasharray="3 2" /> : null}
              <circle r="5.5" className={`fill-on-surface ${sunColorClasses.core}`} strokeWidth="2" />
            </g>
          </g>

          <g transform={`translate(${calloutLeft}, ${calloutTop})`} className="pointer-events-none">
            <rect width={calloutWidth} height={calloutHeight} rx="8" className="fill-surface stroke-primary-container/70" strokeWidth="1.2" />
            <text x="12" y="19" className="fill-primary text-chart-md font-semibold">
              {selectedTimeLabel}
            </text>
            <text x="12" y="35" className="fill-on-surface text-chart-sm font-medium">
              {formatElevation(selectedPoint.elevation_degrees)} · {Math.round(selectedPoint.azimuth_degrees)}° {compassNameOf(selectedPoint.azimuth_degrees)}
            </text>
          </g>
        </svg>
      </div>
    </ScrollArea>
  )
}
