import type { ShotList } from "../../../api/shotTypes.ts"
import type { ShootDay, Timeline, TimelineEntry } from "../../../api/timelineTypes.ts"
import { buildEntryNamer, buildShotSetupIdByShotId } from "../../../schedule/entryNames.ts"
import {
  MINUTES_IN_SCHEDULE,
  clockTextOfMinute,
  formatDurationMinutes,
  formatShootWindowRange,
} from "../../../schedule/scheduleMinutes.ts"
import { buildRowKeyOfBlock, buildScheduleRows, type RowKeyOfBlock } from "../../../schedule/scheduleRows.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import {
  entryKindIconNames,
  entryKindLabels,
  lightZoneClassNames,
  lightZoneIconNames,
  lightZoneLabels,
} from "../day/dayLabels.ts"
import type { TimelineFormat } from "../day/TimelineFormatToggle.tsx"
import { lightZonesOf, minutesOfIsoTime, type LightZone } from "../day/shootDayLightMath.ts"
import { PrintChip, PrintEmptyMessage, PrintGroupHeading } from "./PrintSectionParts.tsx"
import { TimelinePrintGantt } from "./TimelinePrintGantt.tsx"

const NEXT_DAY_NOTE = " (next day)"

// The light at the moment a block starts, so the reader sees which block lands
// in golden hour without the chart. Null when the plan has no sun times, or
// when the start falls in no named light.
function lightZoneAtMinute(lightZones: LightZone[], minuteOfShootDay: number): LightZone | null {
  return (
    lightZones.find(
      (lightZone) =>
        lightZone.range.startMinutes <= minuteOfShootDay && minuteOfShootDay < lightZone.range.endMinutes,
    ) ?? null
  )
}

function SunTimesStrip({ shootDay }: { shootDay: ShootDay }) {
  const shootWindowStart = minutesOfIsoTime(shootDay.shoot_window_start, shootDay.shoot_date)
  const shootWindowEnd = minutesOfIsoTime(shootDay.shoot_window_end, shootDay.shoot_date)
  return (
    <div className="mb-8 flex flex-col gap-4 rounded-shape-md bg-surface-container p-5 break-inside-avoid">
      <div className="flex items-center gap-3">
        <MaterialIcon size="md" name="schedule" className="text-primary" />
        <span className="text-title-md text-on-surface">
          Shoot window {formatShootWindowRange({ startMinutes: shootWindowStart, endMinutes: shootWindowEnd })}
        </span>
        <span className="text-body-sm text-outline">{shootDay.timezone_name}</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {shootDay.events.map((sunEvent) => {
          const startLabel = clockTextOfMinute(minutesOfIsoTime(sunEvent.start, shootDay.shoot_date))
          const endLabel =
            sunEvent.end === null ? null : clockTextOfMinute(minutesOfIsoTime(sunEvent.end, shootDay.shoot_date))
          const lastMomentDate = (sunEvent.end ?? sunEvent.start).slice(0, shootDay.shoot_date.length)
          const nextDayNote = lastMomentDate > shootDay.shoot_date ? NEXT_DAY_NOTE : ""
          return (
            <PrintChip
              key={`${sunEvent.kind}-${sunEvent.start}`}
              label={`${sunEvent.label} ${endLabel === null ? startLabel : `${startLabel}–${endLabel}`}${nextDayNote}`}
            />
          )
        })}
      </div>
    </div>
  )
}

type CallSheetProps = {
  // The accepted blocks in start order.
  entriesInTimeOrder: TimelineEntry[]
  nameOfEntry: (entry: TimelineEntry) => string
  rowKeyOfBlock: RowKeyOfBlock
  rowNameByRowKey: ReadonlyMap<string, string>
  lightZones: LightZone[]
  // With one row there is nothing to tell apart, so the call sheet leaves the row out.
  showsRowName: boolean
}

// Every accepted block in time order, with its times, kind, location, and the
// light it starts in. A list in time order reads the way a crew runs the day.
function TimelineCallSheet({
  entriesInTimeOrder,
  nameOfEntry,
  rowKeyOfBlock,
  rowNameByRowKey,
  lightZones,
  showsRowName,
}: CallSheetProps) {
  return (
    <ol className="flex flex-col">
      {entriesInTimeOrder.map((entry: TimelineEntry) => {
        const lightZone = lightZoneAtMinute(lightZones, entry.start_minute_of_shoot_day)
        const durationMinutes = entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day
        return (
          <li
            key={entry.timeline_entry_id}
            className="flex items-center gap-5 border-b border-surface-container-high py-4 break-inside-avoid last:border-b-0"
          >
            <div className="flex w-28 shrink-0 flex-col">
              <span className="font-mono text-title-md text-on-surface">
                {clockTextOfMinute(entry.start_minute_of_shoot_day)}
              </span>
              <span className="text-body-sm text-outline">
                to {clockTextOfMinute(entry.end_minute_of_shoot_day)} · {formatDurationMinutes(durationMinutes)}
              </span>
            </div>
            <span className="flex size-10 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high text-on-surface-variant">
              <MaterialIcon size="md" name={entryKindIconNames[entry.entry_kind]} />
            </span>
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <span className="text-title-md text-on-surface">{nameOfEntry(entry)}</span>
              <span className="text-body-sm text-on-surface-variant">
                {entryKindLabels[entry.entry_kind]}
                {showsRowName ? ` · ${rowNameByRowKey.get(rowKeyOfBlock(entry)) ?? ""}` : ""}
              </span>
            </div>
            {lightZone === null ? null : (
              <PrintChip
                iconName={lightZoneIconNames[lightZone.lightZoneKind]}
                label={lightZoneLabels[lightZone.lightZoneKind]}
                className={lightZoneClassNames[lightZone.lightZoneKind]}
              />
            )}
          </li>
        )
      })}
    </ol>
  )
}

type TimelinePrintSectionProps = {
  timeline: Timeline | null
  shootDay: ShootDay | null
  shotList: ShotList | null
  timelineFormat: TimelineFormat
}

// The Timeline tab on paper, as the person chose in the export dialog. "list" is
// the call sheet: the shoot window and sun times, then the accepted blocks in
// time order. "gantt" is the chart the tab shows on screen
// (`TimelinePrintGantt`), alone, because the chart already shows the shoot
// window and the day's light, and the sun times above it would push it onto a
// second page. "both" is the chart, then the call sheet with its sun times on a
// page of its own, each under its own heading. The call sheet suits a crew
// running the day, and the chart shows how the day overlaps and where the light
// falls.
export function TimelinePrintSection({ timeline, shootDay, shotList, timelineFormat }: TimelinePrintSectionProps) {
  if (timeline === null) {
    return <PrintEmptyMessage message="The timeline could not be loaded." />
  }
  const shots = shotList?.shots ?? []
  const setups = shotList?.setups ?? []
  const acceptedEntries = timeline.entries.filter((entry) => entry.timeline_status === "accepted")
  const entriesInTimeOrder = [...acceptedEntries].sort(
    (firstEntry, secondEntry) => firstEntry.start_minute_of_shoot_day - secondEntry.start_minute_of_shoot_day,
  )
  const rowKeyOfBlock = buildRowKeyOfBlock({
    locations: shotList?.locations ?? [],
    setups,
    shots,
  })
  const scheduleRows = buildScheduleRows({
    locations: shotList?.locations ?? [],
    entries: acceptedEntries,
    rowKeyOfBlock,
  })
  const nameOfEntry = buildEntryNamer(shots, setups)
  const showsChart = timelineFormat !== "list"
  const showsCallSheet = timelineFormat !== "gantt"
  const showsFormatHeadings = showsChart && showsCallSheet

  return (
    <div className="flex flex-col">
      {entriesInTimeOrder.length === 0 ? (
        <>
          {shootDay === null ? null : <SunTimesStrip shootDay={shootDay} />}
          <PrintEmptyMessage message="No blocks on the timeline yet." />
        </>
      ) : (
        <>
          {showsChart ? (
            <div className="flex flex-col break-inside-avoid">
              {showsFormatHeadings ? <PrintGroupHeading>Chart</PrintGroupHeading> : null}
              <TimelinePrintGantt
                shootDay={shootDay}
                scheduleRows={scheduleRows}
                rowKeyOfEntry={rowKeyOfBlock}
                entries={acceptedEntries}
                shots={shots}
                shotSetupIdByShotId={buildShotSetupIdByShotId(shots)}
                nameOfEntry={nameOfEntry}
              />
            </div>
          ) : null}
          {showsCallSheet ? (
            <div className={`flex flex-col ${showsFormatHeadings ? "mt-10 break-before-page" : ""}`}>
              {showsFormatHeadings ? <PrintGroupHeading>Call sheet</PrintGroupHeading> : null}
              {shootDay === null ? null : <SunTimesStrip shootDay={shootDay} />}
              <TimelineCallSheet
                entriesInTimeOrder={entriesInTimeOrder}
                nameOfEntry={nameOfEntry}
                rowKeyOfBlock={rowKeyOfBlock}
                rowNameByRowKey={new Map(scheduleRows.map((row) => [row.rowKey, row.rowName]))}
                lightZones={
                  shootDay === null
                    ? []
                    : lightZonesOf(shootDay, {
                        startMinutes: 0,
                        endMinutes: MINUTES_IN_SCHEDULE,
                      })
                }
                showsRowName={scheduleRows.length > 1}
              />
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}
