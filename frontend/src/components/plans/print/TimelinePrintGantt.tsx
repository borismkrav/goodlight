import type { Shot } from "../../../api/shotTypes.ts"
import type { ShootDay, TimelineEntry } from "../../../api/timelineTypes.ts"
import { printedChartRangeOf, printedChartTickMinutesOf } from "../../../schedule/printChartRange.ts"
import {
  MINUTES_PER_HOUR,
  clockTextOfMinute,
  formatDurationMinutes,
  formatMinuteRange,
  type MinuteRange,
} from "../../../schedule/scheduleMinutes.ts"
import type { RowKeyOfEntry, ScheduleRow } from "../../../schedule/scheduleRows.ts"
import { buildScheduleLayout, findFoldableSetupEntryIds, type BlockRow } from "../../../schedule/timelineLayout.ts"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import {
  entryKindBlockClassNames,
  entryKindIconNames,
  lightZoneClassNames,
  lightZoneIconNames,
  lightZoneLabels,
} from "../day/dayLabels.ts"
import { lightZonesOf, minutesOfIsoTime } from "../day/shootDayLightMath.ts"

// The chart is drawn like the Shoot Day tab, with time running left to right and
// a row per location, upright on a portrait page. The area between a US Letter
// page's margins is 7.3 in (about 43.8 rem) across, so the chart is 43.5 rem wide
// and spans the page without being cut off at the right margin.
const PRINT_CHART_WIDTH_REMS = 43.5
const ROW_LABEL_WIDTH_REMS = 8
const AXIS_HEIGHT_REMS = 2
const LIGHT_ROW_HEIGHT_REMS = 2.5
// The room before the first minute and after the last, so a time label centered
// on the first or last tick is not cut off.
const TIME_AREA_HORIZONTAL_PADDING_REMS = 1.5
// The gap between a block and the edge of its lane, on each side.
const BLOCK_LANE_GAP_REMS = 0.125

// The height of one lane. It leaves a block 4.25 rem, tall enough for its name
// and, on a wide block, the times under it (`TIMES_BLOCK_HEIGHT_REMS`). The
// chart prints only setups and loose shots, so a day has few lanes and the chart
// still fits under its heading on one page.
const LANE_HEIGHT_REMS = 4.5
// The chart's 1px border above and below, which its explicit height must include
// so the last lane is not cut off.
const CHART_BORDER_REMS = 0.125
const MINIMUM_TICK_SPACING_REMS = 4.5

// The smallest block size's picture, so a shot's picture fits a short block.
const THUMBNAIL_REMS = 1.5
// A block narrower than this draws nothing inside it. From the second width it has
// room for its picture or icon, from the third for the name, and from the fourth
// for the times under the name. The name and the times also need a lane that is
// tall enough for their lines.
const EMPTY_BLOCK_WIDTH_REMS = 1.25
const NAME_BLOCK_WIDTH_REMS = 5
const TIMES_BLOCK_WIDTH_REMS = 9
const NAME_BLOCK_HEIGHT_REMS = 2
const TIMES_BLOCK_HEIGHT_REMS = 4
const PICTURE_BLOCK_HEIGHT_REMS = 2.5

type TimelinePrintBlockProps = {
  entry: TimelineEntry
  displayName: string
  leftRems: number
  widthRems: number
  topRems: number
  heightRems: number
  // A shot's picture, or null for a block that has none.
  thumbnailUrl: string | null
}

// One block of the chart on paper. It looks like `TimelineBlock` (the same
// colors, icon, picture, name, and times) without the buttons,
// resize handles, and tooltips, which mean nothing on a page. The block's width is
// its length in time, so what it shows depends on its width and its lane's
// height: a short block is its icon, a wider one adds the name, and a wide, tall
// one adds its times.
function TimelinePrintBlock({
  entry,
  displayName,
  leftRems,
  widthRems,
  topRems,
  heightRems,
  thumbnailUrl,
}: TimelinePrintBlockProps) {
  const timeRangeText = formatMinuteRange(entry.start_minute_of_shoot_day, entry.end_minute_of_shoot_day)
  const durationText = formatDurationMinutes(entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day)
  const hasContent = widthRems >= EMPTY_BLOCK_WIDTH_REMS
  const showsThumbnail = thumbnailUrl !== null && heightRems >= PICTURE_BLOCK_HEIGHT_REMS
  const showsName = widthRems >= NAME_BLOCK_WIDTH_REMS && heightRems >= NAME_BLOCK_HEIGHT_REMS
  const showsTimes = showsName && widthRems >= TIMES_BLOCK_WIDTH_REMS && heightRems >= TIMES_BLOCK_HEIGHT_REMS

  return (
    <div
      data-entry-id={entry.timeline_entry_id}
      role="img"
      aria-label={`${displayName}, ${timeRangeText}, ${durationText}`}
      className={`absolute flex items-center gap-1 overflow-hidden rounded-shape-sm border ${hasContent ? "p-1" : ""} ${entryKindBlockClassNames[entry.entry_kind]}`}
      style={{
        left: `${leftRems}rem`,
        width: `${widthRems}rem`,
        top: `${topRems}rem`,
        height: `${heightRems}rem`,
      }}
    >
      {hasContent ? (
        <span className="flex shrink-0 items-center gap-1">
          {showsThumbnail ? (
            <img
              src={thumbnailUrl}
              alt=""
              className="shrink-0 rounded-shape-xs object-cover"
              style={{
                width: `${THUMBNAIL_REMS}rem`,
                height: `${THUMBNAIL_REMS}rem`,
              }}
            />
          ) : (
            <MaterialIcon size="sm" name={entryKindIconNames[entry.entry_kind]} className="shrink-0" />
          )}
        </span>
      ) : null}
      {showsName ? (
        <span className="flex min-w-0 flex-1 flex-col">
          <TruncatedText text={displayName} maxLines={2} className="w-full min-w-0 text-label-md font-semibold" />
          {showsTimes ? (
            <TruncatedText
              text={`${timeRangeText} · ${durationText}`}
              maxLines={2}
              className="w-full min-w-0 text-label-md font-medium opacity-80"
            />
          ) : null}
        </span>
      ) : null}
    </div>
  )
}

type PrintedRow = {
  row: ScheduleRow
  // The block rows of the location, each drawn as one lane inside the row, so
  // blocks that share time sit one under the other.
  blockRows: BlockRow[]
  // How many lanes of the whole chart come before this row.
  firstLaneIndex: number
}

type TimelinePrintGanttProps = {
  // The sun times for the light column, or null when the plan has none yet. The
  // chart is drawn without the column.
  shootDay: ShootDay | null
  scheduleRows: ScheduleRow[]
  rowKeyOfEntry: RowKeyOfEntry
  // The blocks to draw, at least one. The caller passes only the accepted ones,
  // because the PDF prints only what the person accepted.
  entries: TimelineEntry[]
  // Where each shot's picture comes from.
  shots: Shot[]
  shotSetupIdByShotId: ReadonlyMap<string, string | null>
  nameOfEntry: (entry: TimelineEntry) => string
}

// The Shoot Day tab's Gantt chart on paper, read-only, with time running left to
// right. An hour axis is on top, then the day's light, then one row for each
// location with its blocks. The shoot window is a lit band across the rows. It
// uses the same row rule (`scheduleRows`), the same placing of blocks that share
// time (`buildScheduleLayout`), and the same light zones as the tab, so the page
// shows what the person saw. Every setup is drawn folded: the setup block shows
// how many shots it holds, and its shots get no lane of their own, because the
// shots inside a setup would crowd the page and the call sheet lists them.
//
// Only what carries information is drawn. A location with no block has no row,
// and the hours are the span of the blocks or of the shoot window, whichever is
// longer (`printedChartRangeOf`). The chart is scaled to the width of a portrait
// page, so a long range makes each minute shorter than in the tab.
export function TimelinePrintGantt({
  shootDay,
  scheduleRows,
  rowKeyOfEntry,
  entries,
  shots,
  shotSetupIdByShotId,
  nameOfEntry,
}: TimelinePrintGanttProps) {
  const shootWindow: MinuteRange | null =
    shootDay === null
      ? null
      : {
          startMinutes: minutesOfIsoTime(shootDay.shoot_window_start, shootDay.shoot_date),
          endMinutes: minutesOfIsoTime(shootDay.shoot_window_end, shootDay.shoot_date),
        }
  const range = printedChartRangeOf({ entries, shootWindow })
  const rangeHours = (range.endMinutes - range.startMinutes) / MINUTES_PER_HOUR
  const timeAreaWidthRems = PRINT_CHART_WIDTH_REMS - ROW_LABEL_WIDTH_REMS
  const remsPerHour = (timeAreaWidthRems - TIME_AREA_HORIZONTAL_PADDING_REMS * 2) / rangeHours

  const scheduleLayout = buildScheduleLayout({
    entries,
    rowKeys: scheduleRows.map((row) => row.rowKey),
    rowKeyOfEntry,
    shotSetupIdByShotId,
    collapsedSetupEntryIds: new Set(findFoldableSetupEntryIds(entries, shotSetupIdByShotId)),
  })
  const printedRows: PrintedRow[] = []
  let laneCount = 0
  for (const row of scheduleRows) {
    const rowLayout = scheduleLayout.rowLayouts.find((layout) => layout.rowKey === row.rowKey)
    const blockRows = rowLayout === undefined ? [] : rowLayout.blockRows
    const hasBlocks = blockRows.some((blockRow) => blockRow.blocks.length > 0)
    if (hasBlocks) {
      printedRows.push({ row, blockRows, firstLaneIndex: laneCount })
      laneCount += blockRows.length
    }
  }
  const laneHeightRems = LANE_HEIGHT_REMS
  const lanesAreaHeightRems = laneCount * laneHeightRems
  const lightRowHeightRems = shootDay === null ? 0 : LIGHT_ROW_HEIGHT_REMS
  const chartHeightRems = AXIS_HEIGHT_REMS + lightRowHeightRems + lanesAreaHeightRems + CHART_BORDER_REMS
  const shotById = new Map(shots.map((shot) => [shot.shot_id, shot]))

  const tickMinutes = printedChartTickMinutesOf(remsPerHour, MINIMUM_TICK_SPACING_REMS)
  const tickMinuteList: number[] = []
  for (
    let tickMinute = Math.ceil(range.startMinutes / tickMinutes) * tickMinutes;
    tickMinute <= range.endMinutes;
    tickMinute += tickMinutes
  ) {
    tickMinuteList.push(tickMinute)
  }

  // Where a minute falls along the time area, counted from its left edge.
  function leftRemsOf(minuteOfShootDay: number): number {
    return (
      TIME_AREA_HORIZONTAL_PADDING_REMS + ((minuteOfShootDay - range.startMinutes) / MINUTES_PER_HOUR) * remsPerHour
    )
  }

  // The light zones that fall inside the chart's hours, cut to them.
  const lightZonesInRange = (shootDay === null ? [] : lightZonesOf(shootDay, range))
    .map((lightZone) => ({
      lightZoneKind: lightZone.lightZoneKind,
      startMinutes: Math.max(lightZone.range.startMinutes, range.startMinutes),
      endMinutes: Math.min(lightZone.range.endMinutes, range.endMinutes),
    }))
    .filter((lightZone) => lightZone.endMinutes > lightZone.startMinutes)

  return (
    <div
      className="flex flex-col overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-low"
      style={{
        width: `${PRINT_CHART_WIDTH_REMS}rem`,
        height: `${chartHeightRems}rem`,
      }}
    >
      <div className="flex border-b border-surface-container-high/60" style={{ height: `${AXIS_HEIGHT_REMS}rem` }}>
        <span
          className="flex shrink-0 items-center px-3 text-label-md text-outline"
          style={{ width: `${ROW_LABEL_WIDTH_REMS}rem` }}
        >
          Location
        </span>
        <div className="relative shrink-0" style={{ width: `${timeAreaWidthRems}rem` }}>
          {tickMinuteList.map((tickMinute) => (
            <span
              key={tickMinute}
              className="absolute inset-y-0 flex -translate-x-1/2 items-center text-label-md whitespace-nowrap text-outline"
              style={{ left: `${leftRemsOf(tickMinute)}rem` }}
            >
              {clockTextOfMinute(tickMinute)}
            </span>
          ))}
        </div>
      </div>
      {shootDay === null ? null : (
        <div
          className="flex border-b border-surface-container-high/60"
          style={{ height: `${LIGHT_ROW_HEIGHT_REMS}rem` }}
        >
          <span
            className="flex shrink-0 items-center px-3 text-label-md text-outline"
            style={{ width: `${ROW_LABEL_WIDTH_REMS}rem` }}
          >
            Light
          </span>
          <div className="relative shrink-0" style={{ width: `${timeAreaWidthRems}rem` }}>
            {lightZonesInRange.map((lightZone) => (
              <div
                key={`${lightZone.lightZoneKind}-${lightZone.startMinutes}`}
                role="img"
                aria-label={lightZoneLabels[lightZone.lightZoneKind]}
                className={`absolute inset-y-1 flex items-center gap-1 overflow-hidden rounded-shape-sm px-1 ${lightZoneClassNames[lightZone.lightZoneKind]}`}
                style={{
                  left: `${leftRemsOf(lightZone.startMinutes)}rem`,
                  width: `${leftRemsOf(lightZone.endMinutes) - leftRemsOf(lightZone.startMinutes)}rem`,
                }}
              >
                <MaterialIcon size="sm" name={lightZoneIconNames[lightZone.lightZoneKind]} className="shrink-0" />
                <TruncatedText
                  text={lightZoneLabels[lightZone.lightZoneKind]}
                  maxLines={1}
                  className="min-w-0 flex-1 text-label-md font-medium"
                />
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="flex" style={{ height: `${lanesAreaHeightRems}rem` }}>
        <div className="flex shrink-0 flex-col" style={{ width: `${ROW_LABEL_WIDTH_REMS}rem` }}>
          {printedRows.map((printedRow) => (
            <div
              key={printedRow.row.rowKey}
              className="flex items-center border-t border-surface-container-high/60 px-3 first:border-t-0"
              style={{
                height: `${printedRow.blockRows.length * laneHeightRems}rem`,
              }}
            >
              <TruncatedText
                text={printedRow.row.rowName}
                maxLines={2}
                className="text-label-lg font-medium text-on-surface"
              />
            </div>
          ))}
        </div>
        <div className="relative shrink-0" style={{ width: `${timeAreaWidthRems}rem` }}>
          {shootWindow === null ? null : (
            <div
              aria-hidden="true"
              className="absolute inset-y-0 border-x border-primary-container/40 bg-primary-container/10"
              style={{
                left: `${leftRemsOf(Math.max(shootWindow.startMinutes, range.startMinutes))}rem`,
                width: `${leftRemsOf(Math.min(shootWindow.endMinutes, range.endMinutes)) - leftRemsOf(Math.max(shootWindow.startMinutes, range.startMinutes))}rem`,
              }}
            />
          )}
          {tickMinuteList.map((tickMinute) => (
            <div
              key={tickMinute}
              aria-hidden="true"
              className="absolute inset-y-0 border-l border-surface-container-high/40"
              style={{ left: `${leftRemsOf(tickMinute)}rem` }}
            />
          ))}
          {printedRows.slice(1).map((printedRow) => (
            <div
              key={printedRow.row.rowKey}
              aria-hidden="true"
              className="absolute inset-x-0 border-t border-surface-container-high/60"
              style={{
                top: `${printedRow.firstLaneIndex * laneHeightRems}rem`,
              }}
            />
          ))}
          {printedRows.flatMap((printedRow) =>
            printedRow.blockRows.flatMap((blockRow, blockRowIndex) =>
              blockRow.blocks.map(({ entry }) => (
                <TimelinePrintBlock
                  key={entry.timeline_entry_id}
                  entry={entry}
                  displayName={nameOfEntry(entry)}
                  leftRems={leftRemsOf(entry.start_minute_of_shoot_day)}
                  widthRems={Math.max(
                    leftRemsOf(entry.end_minute_of_shoot_day) - leftRemsOf(entry.start_minute_of_shoot_day),
                    0.25,
                  )}
                  topRems={(printedRow.firstLaneIndex + blockRowIndex) * laneHeightRems + BLOCK_LANE_GAP_REMS}
                  heightRems={laneHeightRems - BLOCK_LANE_GAP_REMS * 2}
                  thumbnailUrl={
                    entry.shot_id === null ? null : (shotById.get(entry.shot_id)?.reference_image_url ?? null)
                  }
                />
              )),
            ),
          )}
        </div>
      </div>
    </div>
  )
}
