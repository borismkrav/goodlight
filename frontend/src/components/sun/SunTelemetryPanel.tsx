import type { MissingSunEvent, Plan, SunChart, SunChartEvent } from "../../api/types.ts"
import { useSunChart } from "../../hooks/useSunChart.ts"
import { ApertureLoader } from "../ApertureLoader.tsx"
import { ErrorMessage } from "../ErrorMessage.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ReadoutTile } from "../ReadoutTile.tsx"
import { sunEventIconNames } from "./sunEventIconNames.ts"
import { conditionsRefreshKeyOf } from "./conditionsRefreshKey.ts"
import { SolarTrajectoryChart } from "./SolarTrajectoryChart.tsx"
import { SunCompass } from "./SunCompass.tsx"
import {
  formatEventTimes,
  formatShadowLength,
  initialPointIndexOf,
  nearestPointIndex,
  shootDateOf,
  sunEventKeyOf,
  timeMillisecondsOf,
} from "./sunMath.ts"
import { Button } from "../Button.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

type SunEventRowProps = {
  event: SunChartEvent
  timezoneName: string
  shootDate: string
  onJumpToEvent: (event: SunChartEvent) => void
}

// One key time of the day. Pressing it moves the sun on the chart to when that
// event starts. An event inside the shoot window is highlighted, because that
// is the light the shoot will actually see.
function SunEventRow({ event, timezoneName, shootDate, onJumpToEvent }: SunEventRowProps) {
  const rowClassName = event.overlaps_shoot_window
    ? "border-primary/30 bg-primary-container/10 ring-1 ring-primary/20"
    : "border-surface-container-high/40 bg-surface-container/40 hover:border-surface-container-high"
  return (
    <Button
      type="button"
      className={`flex w-full cursor-pointer items-center gap-3 rounded-shape-sm border p-3 text-left transition-colors ${rowClassName}`}
      onClick={() => onJumpToEvent(event)}
    >
      <MaterialIcon
        size="md"
        name={sunEventIconNames[event.kind]}
        className={`shrink-0 ${event.overlaps_shoot_window ? "text-primary" : "text-outline"}`}
      />
      <span className="min-w-0 flex-1">
        <TruncatedText text={event.label} className="block text-body-md font-semibold text-on-surface" />
        <span className="block text-label-md text-on-surface-variant">{formatEventTimes({ event, timezoneName, shootDate })}</span>
      </span>
      {event.overlaps_shoot_window ? (
        <span className="shrink-0 rounded-shape-xs border border-primary/30 bg-primary-container/15 px-2 py-1 text-label-md text-primary">
          In your shoot
        </span>
      ) : null}
    </Button>
  )
}

type MissingSunEventListProps = {
  missingSunEvents: MissingSunEvent[]
}

// The events that do not happen on the shoot's dates, each with the server's
// reason, such as "There is no sunset on this date: the sun stays above the
// horizon all day (midnight sun)." Without it a polar shoot shows a short or
// empty Key times list and the person cannot tell whether something went wrong.
// Nothing is drawn when every event happens.
function MissingSunEventList({ missingSunEvents }: MissingSunEventListProps) {
  if (missingSunEvents.length === 0) {
    return null
  }
  return (
    <ul className="space-y-1 pt-2" aria-label="Sun events that do not happen on this date">
      {missingSunEvents.map((missingSunEvent) => (
        <li key={missingSunEvent.kind} className="flex items-start gap-2 text-label-md text-on-surface-variant">
          <MaterialIcon size="sm" name="info" className="shrink-0" />
          <span>{missingSunEvent.reason}</span>
        </li>
      ))}
    </ul>
  )
}

type SunTelemetryContentProps = {
  sunChart: SunChart
  // The plan's shoot date, such as "2027-06-21", that the key times are worded against.
  shootDate: string
  // The shared scrubber time, or null until the user first drags either graph.
  selectedTimeMilliseconds: number | null
  onSelectTimeMilliseconds: (timeMilliseconds: number) => void
}

// The chart beside the compass and shadow length, then the key times, all driven by one
// selected point. The selected time is shared with the weather graph, so
// dragging the sun here, or the marker there, changes it, and everything else
// reads it. The sun snaps to the sampled point nearest that time.
function SunTelemetryContent({
  sunChart,
  shootDate,
  selectedTimeMilliseconds,
  onSelectTimeMilliseconds,
}: SunTelemetryContentProps) {
  const selectedPointIndex =
    selectedTimeMilliseconds === null
      ? initialPointIndexOf(sunChart)
      : nearestPointIndex({ points: sunChart.points, timeMilliseconds: selectedTimeMilliseconds })
  const selectedPoint = sunChart.points[selectedPointIndex]

  function selectPointIndex(pointIndex: number) {
    onSelectTimeMilliseconds(timeMillisecondsOf(sunChart.points[pointIndex].time))
  }

  function jumpToEvent(event: SunChartEvent) {
    onSelectTimeMilliseconds(timeMillisecondsOf(event.start))
  }

  return (
    <>
      <div className="layout-grid p-5 page-medium:p-6">
        <div className="col-span-4 flex items-center page-expanded:col-span-8 page-large:col-span-9">
          <div className="w-full">
            <SolarTrajectoryChart
              sunChart={sunChart}
              selectedPointIndex={selectedPointIndex}
              onSelectPointIndex={selectPointIndex}
            />
          </div>
        </div>
        <div className="col-span-4 flex flex-col gap-4 page-large:col-span-3">
          <div className="flex justify-center">
            <SunCompass sunChart={sunChart} selectedPoint={selectedPoint} />
          </div>
          <div className="mx-auto w-full max-w-3xs">
            <ReadoutTile
              iconName="straighten"
              label="Shadow length"
              value={formatShadowLength(selectedPoint.shadow_length_ratio)}
            />
          </div>
        </div>
        <div className="col-span-full space-y-2 border-t border-surface-container-high/60 pt-5">
          <div className="text-label-md font-semibold uppercase tracking-wider text-outline">Key times</div>
          <div className="grid grid-cols-1 gap-3 page-medium:grid-cols-2 page-expanded:grid-cols-3">
            {sunChart.events.map((event) => (
              <SunEventRow
                key={sunEventKeyOf(event)}
                event={event}
                timezoneName={sunChart.timezone_name}
                shootDate={shootDate}
                onJumpToEvent={jumpToEvent}
              />
            ))}
          </div>
          <MissingSunEventList missingSunEvents={sunChart.missing_events} />
        </div>
      </div>
    </>
  )
}

type SunTelemetryPanelProps = {
  plan: Plan
  selectedTimeMilliseconds: number | null
  onSelectTimeMilliseconds: (timeMilliseconds: number) => void
}

// The sun section of the plan screen. It reads the sun chart for the plan's
// approved location and shoot window, and shows the loading and error states
// around it. The chart is read again when the approved place or the schedule
// changes, because the plan then carries a new pairing id.
export function SunTelemetryPanel({ plan, selectedTimeMilliseconds, onSelectTimeMilliseconds }: SunTelemetryPanelProps) {
  const { sunChart, errorMessage, isLoading } = useSunChart(plan.plan_id, conditionsRefreshKeyOf(plan))

  return (
    <div className="overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-low shadow-floating">
      <div className="flex items-center gap-3 border-b border-surface-container-high/60 bg-surface-container-low/80 p-5 page-medium:px-6 page-medium:py-4">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center self-start rounded-shape-sm border border-primary/20 bg-primary-container/15 text-primary">
          <MaterialIcon size="md" name="wb_sunny" />
        </div>
        <div className="flex flex-col gap-1">
          <h2 className="text-title-lg font-semibold tracking-tight text-on-surface">Natural Light &amp; Sun Path</h2>
          <p className="text-label-md text-outline">Drag the sun along the curve to see the light at any time.</p>
        </div>
      </div>
      {isLoading ? (
        <div className="flex min-h-65 items-center justify-center">
          <ApertureLoader sizePixels={32} />
        </div>
      ) : null}
      {errorMessage !== null ? (
        <div className="p-5 page-medium:p-6">
          <ErrorMessage message={errorMessage} />
        </div>
      ) : null}
      {sunChart !== null ? (
        <SunTelemetryContent
          key={`${sunChart.chart_start}:${sunChart.latitude}:${sunChart.longitude}`}
          sunChart={sunChart}
          shootDate={shootDateOf({ plan, sunChart })}
          selectedTimeMilliseconds={selectedTimeMilliseconds}
          onSelectTimeMilliseconds={onSelectTimeMilliseconds}
        />
      ) : null}
    </div>
  )
}
