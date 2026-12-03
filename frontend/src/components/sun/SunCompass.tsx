import type { SunChart, SunChartPoint } from "../../api/types.ts"
import { compassNameOf, formatElevation, timeMillisecondsOf } from "./sunMath.ts"

// The compass is a view of the sky from above: the center is straight up, the
// rim is the horizon, and the sun is drawn at its bearing and height. The
// numbers come from the same sampled points as the chart, so dragging the sun
// on the chart moves the dot here.
const VIEW_SIZE = 460
const CENTER = VIEW_SIZE / 2
const SKY_RADIUS = 190
const TICK_STEP_DEGREES = 15
const MAJOR_TICK_STEP_DEGREES = 45
const CARDINAL_LABELS: { label: string; bearingDegrees: number }[] = [
  { label: "N", bearingDegrees: 0 },
  { label: "E", bearingDegrees: 90 },
  { label: "S", bearingDegrees: 180 },
  { label: "W", bearingDegrees: 270 },
]
const ELEVATION_RINGS_DEGREES = [30, 60]

// A shadow this many times its object's height reaches the rim of the dial.
// Longer shadows stop at the rim, because the dial has no room beyond it.
const SHADOW_FULL_LENGTH_RATIO = 8

type DialPosition = { x: number; y: number }

// Where a bearing and a distance from the center land on the dial. A bearing
// of 0 points up the screen and grows clockwise.
function dialPositionOf({
  bearingDegrees,
  distanceFromCenter,
}: {
  bearingDegrees: number
  distanceFromCenter: number
}): DialPosition {
  const bearingRadians = (bearingDegrees * Math.PI) / 180
  return {
    x: CENTER + distanceFromCenter * Math.sin(bearingRadians),
    y: CENTER - distanceFromCenter * Math.cos(bearingRadians),
  }
}

// The sun's place in the sky. A higher sun is closer to the center, and a sun
// at or below the horizon sits on the rim.
function skyPositionOf(point: SunChartPoint): DialPosition {
  const visibleElevationDegrees = Math.max(0, point.elevation_degrees)
  return dialPositionOf({
    bearingDegrees: point.azimuth_degrees,
    distanceFromCenter: SKY_RADIUS * (1 - visibleElevationDegrees / 90),
  })
}

function pathThrough(positions: DialPosition[]): string {
  return positions
    .map((position, positionIndex) => {
      const commandLetter = positionIndex === 0 ? "M" : "L"
      return `${commandLetter} ${position.x.toFixed(1)},${position.y.toFixed(1)}`
    })
    .join(" ")
}

type SunCompassProps = {
  sunChart: SunChart
  selectedPoint: SunChartPoint
}

// Shows where the sun is for the point picked on the chart, the path the sun
// takes across the sky, the part of that path inside the shoot window, and the
// direction and length of the shadow it casts.
export function SunCompass({ sunChart, selectedPoint }: SunCompassProps) {
  const windowStartMilliseconds = timeMillisecondsOf(sunChart.shoot_window_start)
  const windowEndMilliseconds = timeMillisecondsOf(sunChart.shoot_window_end)
  const pointsAboveHorizon = sunChart.points.filter((point) => point.elevation_degrees >= 0)
  const pointsInShootWindow = pointsAboveHorizon.filter((point) => {
    const pointMilliseconds = timeMillisecondsOf(point.time)
    return windowStartMilliseconds <= pointMilliseconds && pointMilliseconds <= windowEndMilliseconds
  })

  const sunPosition = skyPositionOf(selectedPoint)
  const sunIsUp = selectedPoint.elevation_degrees > 0
  const shadowBearingDegrees = (selectedPoint.azimuth_degrees + 180) % 360
  const shadowReachFraction =
    selectedPoint.shadow_length_ratio === null
      ? 0
      : Math.min(1, selectedPoint.shadow_length_ratio / SHADOW_FULL_LENGTH_RATIO)
  const shadowEnd = dialPositionOf({
    bearingDegrees: shadowBearingDegrees,
    distanceFromCenter: SKY_RADIUS * shadowReachFraction,
  })

  const rimTicks = []
  for (let tickBearing = 0; tickBearing < 360; tickBearing += TICK_STEP_DEGREES) {
    const isMajorTick = tickBearing % MAJOR_TICK_STEP_DEGREES === 0
    const tickStart = dialPositionOf({
      bearingDegrees: tickBearing,
      distanceFromCenter: SKY_RADIUS + (isMajorTick ? -2 : 3),
    })
    const tickEnd = dialPositionOf({ bearingDegrees: tickBearing, distanceFromCenter: SKY_RADIUS + 10 })
    rimTicks.push(
      <line
        key={tickBearing}
        x1={tickStart.x}
        y1={tickStart.y}
        x2={tickEnd.x}
        y2={tickEnd.y}
        className={isMajorTick ? "stroke-outline" : "stroke-outline-variant"}
        strokeWidth={isMajorTick ? 1.5 : 1}
      />,
    )
  }

  return (
    <svg
      viewBox={`0 0 ${VIEW_SIZE} ${VIEW_SIZE}`}
      className="h-auto w-full max-w-3xs overflow-visible select-none"
      role="img"
      aria-label={`Sun compass: the sun is at ${Math.round(selectedPoint.azimuth_degrees)} degrees ${compassNameOf(selectedPoint.azimuth_degrees)}, ${formatElevation(selectedPoint.elevation_degrees)} above the horizon`}
    >
      <defs>
        <radialGradient id="compassGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="var(--color-primary-container)" stopOpacity="0.16" />
          <stop offset="70%" stopColor="var(--color-primary-container)" stopOpacity="0.04" />
          <stop offset="100%" stopColor="var(--color-surface)" stopOpacity="0.4" />
        </radialGradient>
        <filter id="compassSunGlow" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="4" />
        </filter>
      </defs>

      <circle
        cx={CENTER}
        cy={CENTER}
        r={SKY_RADIUS}
        fill="url(#compassGlow)"
        className="stroke-surface-container-highest"
        strokeWidth="1.5"
      />
      {ELEVATION_RINGS_DEGREES.map((ringDegrees) => {
        const ringRadius = SKY_RADIUS * (1 - ringDegrees / 90)
        return (
          <g key={ringDegrees}>
            <circle
              cx={CENTER}
              cy={CENTER}
              r={ringRadius}
              fill="none"
              className="stroke-surface-container-highest"
              strokeDasharray="3 4"
              strokeWidth="1"
            />
            <text
              x={CENTER}
              y={CENTER - ringRadius - 4}
              textAnchor="middle"
              className="fill-outline-variant text-chart-sm font-medium"
            >
              {ringDegrees}° UP
            </text>
          </g>
        )
      })}
      <line
        x1={CENTER - SKY_RADIUS}
        x2={CENTER + SKY_RADIUS}
        y1={CENTER}
        y2={CENTER}
        className="stroke-surface-container-highest"
        strokeWidth="1"
      />
      <line
        x1={CENTER}
        x2={CENTER}
        y1={CENTER - SKY_RADIUS}
        y2={CENTER + SKY_RADIUS}
        className="stroke-surface-container-highest"
        strokeWidth="1"
      />
      {rimTicks}
      {CARDINAL_LABELS.map(({ label, bearingDegrees }) => {
        const labelPosition = dialPositionOf({ bearingDegrees, distanceFromCenter: SKY_RADIUS + 28 })
        return (
          <text
            key={label}
            x={labelPosition.x}
            y={labelPosition.y + 5}
            textAnchor="middle"
            className={`${label === "N" ? "fill-primary" : "fill-on-surface-variant"} text-title-lg font-bold`}
          >
            {label}
          </text>
        )
      })}

      {pointsAboveHorizon.length > 1 ? (
        <path
          d={pathThrough(pointsAboveHorizon.map(skyPositionOf))}
          fill="none"
          className="stroke-primary-container/35"
          strokeDasharray="3 4"
          strokeWidth="1.5"
        />
      ) : null}
      {pointsInShootWindow.length > 1 ? (
        <path
          d={pathThrough(pointsInShootWindow.map(skyPositionOf))}
          fill="none"
          className="stroke-primary-container"
          strokeLinecap="round"
          strokeWidth="3.5"
        />
      ) : null}

      {sunIsUp ? (
        <line
          x1={CENTER}
          y1={CENTER}
          x2={shadowEnd.x}
          y2={shadowEnd.y}
          className="stroke-on-surface-variant/55"
          strokeLinecap="round"
          strokeWidth="5"
        />
      ) : null}
      <circle cx={CENTER} cy={CENTER} r="6" className="fill-surface-container-high stroke-on-surface-variant" strokeWidth="1.5" />

      <line
        x1={CENTER}
        y1={CENTER}
        x2={sunPosition.x}
        y2={sunPosition.y}
        className={sunIsUp ? "stroke-primary-container/80" : "stroke-primary-container/30"}
        strokeDasharray="4 3"
        strokeWidth="1.5"
      />
      <g transform={`translate(${sunPosition.x}, ${sunPosition.y})`} opacity={sunIsUp ? 1 : 0.55}>
        <circle r="14" filter="url(#compassSunGlow)" className="fill-primary-container opacity-60" />
        <circle r="5.5" className="fill-on-surface stroke-primary-container" strokeWidth="2" />
      </g>
    </svg>
  )
}
