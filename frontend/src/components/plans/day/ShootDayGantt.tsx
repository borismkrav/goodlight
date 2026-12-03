import { closestCenter, DndContext, MeasuringStrategy } from "@dnd-kit/core"
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable"
import type { KeyboardEvent as ReactKeyboardEvent, ReactNode, RefObject } from "react"
import type { Shot, ShotSetup } from "../../../api/shotTypes.ts"
import type { ShootDay, TimelineEntry, TimelineTimeChange } from "../../../api/timelineTypes.ts"
import { useLocationRowDrag } from "../../../hooks/useLocationRowDrag.ts"
import type { DragPreview, ScheduleDrag } from "../../../hooks/useScheduleDrag.ts"
import {
  clockTextOfMinute,
  minuteToRems,
  type MinuteRange,
  type ScheduleZoom,
} from "../../../schedule/scheduleMinutes.ts"
import { buildResizeReadout } from "../../../schedule/resizeReadout.ts"
import { isSetupBlockWithShots } from "../../../schedule/setupBlockFit.ts"
import { isLocationRow, type RowKeyOfEntry, type ScheduleRow } from "../../../schedule/scheduleRows.ts"
import { buildScheduleLayout } from "../../../schedule/timelineLayout.ts"
import { ScrollArea } from "../../ScrollArea.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { LightZoneBand } from "./LightZoneBand.tsx"
import { LocationLabelResizeHandle } from "./LocationLabelResizeHandle.tsx"
import { SortableLocationRow, type SortableLocationRowParts } from "./SortableLocationRow.tsx"
import type { BlockSize } from "./scheduleChartSizes.ts"
import { TimelineBlock, type ResizeTooltip } from "./TimelineBlock.tsx"
import { lightZonesOf } from "./shootDayLightMath.ts"

// The room above the first block row and below the last block row of a chart
// row, in rem. The height of a block and of a block row comes from the chosen
// `BlockSize`.
const ROW_VERTICAL_PADDING_REMS = 0.25

// The left padding of the location-name cell (`px-3`), in rem.
const LOCATION_LABEL_PADDING_REMS = 0.75

// The width of the grip a location row is picked up by, in rem: the icon
// (`text-icon-md`, 1.125 rem) plus `p-2` on both sides. A row with no grip
// keeps an empty space of this width, so every row name starts at the same
// place. The connector line measures its way to the cell's right edge from the
// padding and this width.
const ROW_GRIP_WIDTH_REMS = 2.125

export type ShootDayGanttProps = {
  // The day's sun events, for the light track. Null when there is none yet; the
  // chart still works, without that track.
  shootDay: ShootDay | null
  // The confirmed shoot window, drawn as a lit band behind the rows, or null.
  shootWindow: MinuteRange | null
  // The minutes the time axis spans, and how wide an hour is.
  range: MinuteRange
  zoom: ScheduleZoom
  // How tall a block and its picture are; each row's height follows it.
  blockSize: BlockSize
  // How wide the location-name column is, in rem, and the report of a new width
  // when the person drags the column's edge.
  locationLabelWidthRems: number
  onLocationLabelWidthChange: (widthRems: number) => void
  // The chart's rows top to bottom: the plan's locations, then "No location" and
  // "Production" when a block is in them (`buildScheduleRows`).
  rows: ScheduleRow[]
  // Reports that the person dropped the location row `shotLocationId` on another
  // location row, which has the place `targetIndex` among the locations. The
  // chart does not reorder anything itself.
  onLocationRowMoved: (shotLocationId: string, targetIndex: number) => void
  // Which row each block is in, so every block is drawn in its location's row.
  rowKeyOfEntry: RowKeyOfEntry
  // The blocks as they are drawn: a block being dragged is already at its dragged
  // position here.
  entries: TimelineEntry[]
  // The same blocks as saved, before any drag, so a drag can show how much it
  // changes a length.
  savedEntries: TimelineEntry[]
  // Where later shots would land if the ripple were applied, drawn as dashed
  // outlines next to the blocks that would move.
  ripplePreviewChanges: TimelineTimeChange[]
  isRipplePreviewBlocked: boolean
  shots: Shot[]
  setups: ShotSetup[]
  selectedEntryId: string | null
  // The setup blocks the person folded up. Every other setup shows its shots.
  collapsedSetupEntryIds: ReadonlySet<string>
  conflictedEntryIds: ReadonlySet<string>
  shotSetupIdByShotId: ReadonlyMap<string, string | null>
  nameOfEntry: (entry: TimelineEntry) => string
  // The palette item being dragged, drawn as a dashed block where it would land,
  // in the row (`rowKey`) the dragged item belongs to.
  palettePreview: { dragPreview: DragPreview; label: string; rowKey: string } | null
  scrollContainerRef: RefObject<HTMLDivElement | null>
  drag: ScheduleDrag
  onSelectEntry: (timelineEntryId: string) => void
  onToggleSetupExpanded: (timelineEntryId: string) => void
  onEntryKeyDown: (keyEvent: ReactKeyboardEvent, entry: TimelineEntry) => void
}

type LocationLabelProps = {
  rowName: string
  // The grip that picks the row up, or null for a row that cannot be moved.
  dragHandle: ReactNode | null
  // How far, in rem, the thin L line drops from the location name's block row to
  // the middle of the row's second block row, or null when the row has one block
  // row.
  connectorDropRems: number | null
  locationLabelWidthRems: number
}

// The name of a row's location in the sticky column, after the grip that moves
// the row (or an empty space of the same width). When the row has a second
// block row, a thin L line starts at the horizontal middle of the name text,
// drops below it to the middle of that block row, and turns right to the edge of
// the column. The line is a child of the name's box, so it follows the text
// width; its length to the column edge is the column width minus the cell
// padding, the grip's width, and half of that box.
function LocationLabel({ rowName, dragHandle, connectorDropRems, locationLabelWidthRems }: LocationLabelProps) {
  return (
    <div className="flex w-full min-w-0 items-center">
      {dragHandle ?? <div aria-hidden="true" className="shrink-0" style={{ width: `${ROW_GRIP_WIDTH_REMS}rem` }} />}
      <div className="relative min-w-0">
        <TruncatedText text={rowName} className="block text-label-lg font-medium text-on-surface" />
        {connectorDropRems === null ? null : (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-full left-1/2 border-b border-l border-outline-variant"
            style={{
              height: `calc(${connectorDropRems}rem - 50%)`,
              width: `calc(${locationLabelWidthRems - LOCATION_LABEL_PADDING_REMS - ROW_GRIP_WIDTH_REMS}rem - 50%)`,
            }}
          />
        )}
      </div>
    </div>
  )
}

// The Shoot Day as a Gantt chart. From the top: an hour axis, the day's light
// (night, blue hour, golden hour, midday) as a context track that never covers
// a block, then one row of the schedule for each location of the shot list
// (plus "No location" and "Production" when blocks are in them). A block is a
// horizontal bar whose left edge is its start, whose right edge is its end, and
// whose width is its length. Blocks of one row that share time stack in block
// rows instead of colliding, and the shots of a setup are drawn in block rows
// right under the setup's bar until the person folds the setup up. The confirmed
// shoot window is a lit band behind the rows.
// A location row can be dragged by its grip above or below the other location
// rows, with its blocks going along; the drop is reported through
// `onLocationRowMoved`.
// The location names stay in view while the time area scrolls sideways. They sit
// in one solid column with no gaps between its rows, so a block slides cleanly
// behind it and never shows through between two names.
//
// The chart only draws and reports gestures. Where a drop or a drag lands, and
// what it does to the schedule, is decided by the Shoot Day tab.
export function ShootDayGantt({
  shootDay,
  shootWindow,
  range,
  zoom,
  blockSize,
  locationLabelWidthRems,
  onLocationLabelWidthChange,
  rows,
  onLocationRowMoved,
  rowKeyOfEntry,
  entries,
  savedEntries,
  ripplePreviewChanges,
  isRipplePreviewBlocked,
  shots,
  setups,
  selectedEntryId,
  collapsedSetupEntryIds,
  conflictedEntryIds,
  shotSetupIdByShotId,
  nameOfEntry,
  palettePreview,
  scrollContainerRef,
  drag,
  onSelectEntry,
  onToggleSetupExpanded,
  onEntryKeyDown,
}: ShootDayGanttProps) {
  const chartWidthRems = minuteToRems(range.endMinutes, range.startMinutes, zoom.remsPerHour)
  const locationRows = rows.filter(isLocationRow)
  const locationRowDrag = useLocationRowDrag(locationRows, onLocationRowMoved)
  const lightZones = shootDay === null ? [] : lightZonesOf(shootDay, range)
  const scheduleLayout = buildScheduleLayout({
    entries,
    rowKeys: rows.map((row) => row.rowKey),
    rowKeyOfEntry,
    shotSetupIdByShotId,
    collapsedSetupEntryIds,
  })
  const ghostChangeByEntryId = new Map(ripplePreviewChanges.map((change) => [change.timeline_entry_id, change]))
  const shotById = new Map(shots.map((shot) => [shot.shot_id, shot]))
  const setupNameById = new Map(setups.map((setup) => [setup.shot_setup_id, setup.setup_name]))

  const resizeReadout =
    drag.draggedEdge === null || drag.draggedEntryId === null
      ? null
      : buildResizeReadout({
          draggedEntryId: drag.draggedEntryId,
          drawnEntries: entries,
          savedEntries,
          shotSetupIdByShotId,
          setupNameById,
        })

  // The tooltip each block shows while an edge is dragged: a shot gets its length
  // and its setup's block gets the setup's total; a dragged setup gets its own
  // total. All are on the dragged side.
  function resizeTooltipOf(entry: TimelineEntry): ResizeTooltip | null {
    if (resizeReadout === null || drag.draggedEdge === null) {
      return null
    }
    if (entry.timeline_entry_id === drag.draggedEntryId) {
      return { edge: drag.draggedEdge, text: resizeReadout.draggedBlockText }
    }
    if (resizeReadout.setupText !== null && entry.timeline_entry_id === resizeReadout.setupEntryId) {
      return { edge: drag.draggedEdge, text: resizeReadout.setupText }
    }
    return null
  }

  const tickMinutes: number[] = []
  for (
    let tickMinute = Math.ceil(range.startMinutes / zoom.tickMinutes) * zoom.tickMinutes;
    tickMinute <= range.endMinutes;
    tickMinute += zoom.tickMinutes
  ) {
    tickMinutes.push(tickMinute)
  }

  function leftRemsOf(minuteOfShootDay: number): number {
    return minuteToRems(minuteOfShootDay, range.startMinutes, zoom.remsPerHour)
  }

  function renderLocationLabelResizeHandle(isKeyboardReachable: boolean) {
    return (
      <LocationLabelResizeHandle
        locationLabelWidthRems={locationLabelWidthRems}
        onLocationLabelWidthChange={onLocationLabelWidthChange}
        isKeyboardReachable={isKeyboardReachable}
      />
    )
  }

  // The middle of the block row `blockRowIndex` of a chart row, in rem from the
  // top of the chart row.
  function blockRowCenterRemsOf(blockRowIndex: number): number {
    return ROW_VERTICAL_PADDING_REMS + blockRowIndex * blockSize.rowHeightRems + blockSize.blockHeightRems / 2
  }

  // The location name sits level with the first block row, the setup's bar, so
  // it stays beside the setup when the setup expands.
  function renderLocationLabelCell(label: ReactNode) {
    return (
      <div
        className="flex w-full items-center"
        style={{ marginTop: `${ROW_VERTICAL_PADDING_REMS}rem`, height: `${blockSize.blockHeightRems}rem` }}
      >
        {label}
      </div>
    )
  }

  // How far the connector line drops from the middle of the first block row to
  // the middle of the second, or null when the chart row has only one block row.
  function connectorDropRemsOf(blockRowCount: number): number | null {
    return blockRowCount > 1 ? blockRowCenterRemsOf(1) - blockRowCenterRemsOf(0) : null
  }

  // One full-width line of the chart: the sticky name cell on the left and the
  // time cells on the right. `cellsKey` is "axis", "light", or a row's key.
  // `blockRowCount` is given only for a location row, whose name sits level with
  // the first block row instead of in the middle of the cell. `sortableParts` is
  // given only for a row that can be dragged: it makes the row move with the
  // pointer, and while it does, the row is raised above the rows it passes over
  // and is given a solid background and shadow so the rows beneath do not show
  // through it.
  function renderRowCells(
    label: ReactNode,
    timeCells: ReactNode,
    cellsKey: string,
    heightStyle?: string,
    blockRowCount?: number,
    sortableParts?: SortableLocationRowParts,
  ) {
    const isNamedRow = blockRowCount !== undefined
    const draggingClassName = sortableParts?.isDragging ? "layer-drawer bg-surface-container-low shadow-raised" : ""
    return (
      <div key={cellsKey} ref={sortableParts?.rowRef} style={sortableParts?.rowStyle} className={`flex ${draggingClassName}`}>
        <div
          className={`layer-sticky sticky left-0 flex shrink-0 border-r border-surface-container-high/60 bg-surface-container-low px-3 ${
            isNamedRow ? "items-start" : "items-center"
          }`}
          style={{ width: `${locationLabelWidthRems}rem` }}
        >
          {isNamedRow ? renderLocationLabelCell(label) : label}
          {renderLocationLabelResizeHandle(cellsKey === "axis")}
        </div>
        <div className="relative shrink-0" style={{ width: `${chartWidthRems}rem`, height: heightStyle }}>
          {timeCells}
        </div>
      </div>
    )
  }

  function renderGridLines() {
    return tickMinutes.map((tickMinute) => (
      <div
        key={tickMinute}
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 border-l border-surface-container-high/40"
        style={{ left: `${leftRemsOf(tickMinute)}rem` }}
      />
    ))
  }

  function renderBlockRows(blockRows: { entry: TimelineEntry }[][]) {
    return blockRows.flatMap((blockRowBlocks, blockRowIndex) =>
      blockRowBlocks.map(({ entry }) => {
        const topRems = ROW_VERTICAL_PADDING_REMS + blockRowIndex * blockSize.rowHeightRems
        const leftRems = leftRemsOf(entry.start_minute_of_shoot_day)
        const widthRems = Math.max(
          leftRemsOf(entry.end_minute_of_shoot_day) - leftRems,
          0.5,
        )
        const ghostChange = ghostChangeByEntryId.get(entry.timeline_entry_id)
        const thumbnailUrl =
          entry.shot_id === null ? null : (shotById.get(entry.shot_id)?.reference_image_url ?? null)
        return (
          <div key={entry.timeline_entry_id}>
            {ghostChange === undefined ? null : (
              <div
                aria-hidden="true"
                className={`pointer-events-none absolute rounded-shape-sm border-2 border-dashed ${
                  isRipplePreviewBlocked ? "border-error bg-error/10" : "border-primary bg-primary/10"
                }`}
                style={{
                  left: `${leftRemsOf(ghostChange.start_minute_of_shoot_day)}rem`,
                  width: `${leftRemsOf(ghostChange.end_minute_of_shoot_day) - leftRemsOf(ghostChange.start_minute_of_shoot_day)}rem`,
                  top: `${topRems}rem`,
                  height: `${blockSize.blockHeightRems}rem`,
                }}
              />
            )}
            <TimelineBlock
              entry={entry}
              displayName={nameOfEntry(entry)}
              leftRems={leftRems}
              widthRems={widthRems}
              topRems={topRems}
              heightRems={blockSize.blockHeightRems}
              isSelected={entry.timeline_entry_id === selectedEntryId}
              isConflicted={conflictedEntryIds.has(entry.timeline_entry_id)}
              isBeingDragged={entry.timeline_entry_id === drag.draggedEntryId}
              activeResizeEdge={entry.timeline_entry_id === drag.draggedEntryId ? drag.draggedEdge : null}
              resizeTooltip={resizeTooltipOf(entry)}
              thumbnailUrl={thumbnailUrl}
              thumbnailRems={blockSize.thumbnailRems}
              nestedShotCount={
                entry.entry_kind === "shot_setup"
                  ? (scheduleLayout.nestedShotCountBySetupEntryId.get(entry.timeline_entry_id) ?? 0)
                  : null
              }
              isExpanded={!collapsedSetupEntryIds.has(entry.timeline_entry_id)}
              onToggleExpanded={() => onToggleSetupExpanded(entry.timeline_entry_id)}
              onSelect={() => onSelectEntry(entry.timeline_entry_id)}
              onStartMove={(pointerEvent) => drag.startMove(pointerEvent, entry)}
              onStartResize={(pointerEvent, edge) =>
                drag.startResize(
                  pointerEvent,
                  entry,
                  edge,
                  isSetupBlockWithShots(entry, entries, shotSetupIdByShotId),
                )
              }
              onKeyDown={(keyEvent) => onEntryKeyDown(keyEvent, entry)}
              consumeClickAfterDrag={drag.consumeClickAfterDrag}
            />
          </div>
        )
      }),
    )
  }

  function renderPalettePreview(rowKey: string) {
    if (palettePreview === null || palettePreview.rowKey !== rowKey) {
      return null
    }
    const { dragPreview, label } = palettePreview
    const leftRems = leftRemsOf(dragPreview.startMinute)
    return (
      <div
        aria-hidden="true"
        className="pointer-events-none absolute flex items-center rounded-shape-sm border-2 border-dashed border-primary bg-primary/15 px-2 text-label-md font-medium text-primary"
        style={{
          left: `${leftRems}rem`,
          width: `${leftRemsOf(dragPreview.endMinute) - leftRems}rem`,
          top: `${ROW_VERTICAL_PADDING_REMS}rem`,
          height: `${blockSize.blockHeightRems}rem`,
        }}
      >
        <TruncatedText text={`${label} · ${clockTextOfMinute(dragPreview.startMinute)}`} className="min-w-0" />
      </div>
    )
  }

  return (
    <ScrollArea
      ref={scrollContainerRef}
      scrollDirection="horizontal"
      className="rounded-shape-md border border-surface-container-high/60 bg-surface-container-low shadow-raised"
      // The sticky location names cover the left of the chart, so a block behind
      // them counts as hidden when the Shoot Day tab scrolls a block into view.
      style={{ scrollPaddingLeft: `${locationLabelWidthRems}rem` }}
    >
      <DndContext
        sensors={locationRowDrag.sensors}
        collisionDetection={closestCenter}
        modifiers={locationRowDrag.modifiers}
        measuring={{ droppable: { strategy: MeasuringStrategy.Always } }}
        accessibility={{ announcements: locationRowDrag.announcements }}
        onDragEnd={locationRowDrag.finishDrag}
      >
      <div
        className="relative flex flex-col"
        style={{ width: `${locationLabelWidthRems + chartWidthRems}rem` }}
      >
        {shootWindow === null ? null : (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 border-x border-primary-container/40 bg-primary-container/10"
            style={{
              left: `${locationLabelWidthRems + leftRemsOf(shootWindow.startMinutes)}rem`,
              width: `${leftRemsOf(shootWindow.endMinutes) - leftRemsOf(shootWindow.startMinutes)}rem`,
            }}
          />
        )}
        {renderRowCells(
          null,
          tickMinutes.map((tickMinute) => (
            <span
              key={tickMinute}
              className="absolute inset-y-0 flex -translate-x-1/2 items-center text-label-md text-outline"
              style={{ left: `${leftRemsOf(tickMinute)}rem` }}
            >
              {clockTextOfMinute(tickMinute)}
            </span>
          )),
          "axis",
          "1.75rem",
        )}
        {shootDay === null
          ? null
          : renderRowCells(
              null,
              lightZones.map((lightZone) => (
                <LightZoneBand
                  key={`${lightZone.lightZoneKind}-${lightZone.range.startMinutes}`}
                  lightZone={lightZone}
                  range={range}
                  remsPerHour={zoom.remsPerHour}
                />
              )),
              "light",
              "3rem",
            )}
        <SortableContext
          items={locationRows.map((row) => row.rowKey)}
          strategy={verticalListSortingStrategy}
        >
          {rows.map((row) => {
            const rowLayout = scheduleLayout.rowLayouts.find((layout) => layout.rowKey === row.rowKey)
            const blockRows = rowLayout === undefined ? [{ blocks: [] }] : rowLayout.blockRows
            const rowHeightRems = blockRows.length * blockSize.rowHeightRems + ROW_VERTICAL_PADDING_REMS * 2
            const timeCells = (
              <div data-schedule-time-area="" className="absolute inset-0">
                {renderGridLines()}
                {renderBlockRows(blockRows.map((blockRow) => blockRow.blocks))}
                {renderPalettePreview(row.rowKey)}
              </div>
            )
            function renderRow(sortableParts?: SortableLocationRowParts) {
              return renderRowCells(
                <LocationLabel
                  rowName={row.rowName}
                  dragHandle={sortableParts?.dragHandle ?? null}
                  connectorDropRems={connectorDropRemsOf(blockRows.length)}
                  locationLabelWidthRems={locationLabelWidthRems}
                />,
                timeCells,
                row.rowKey,
                `${rowHeightRems}rem`,
                blockRows.length,
                sortableParts,
              )
            }
            if (!isLocationRow(row)) {
              return renderRow()
            }
            return (
              <SortableLocationRow key={row.rowKey} shotLocationId={row.rowKey} locationName={row.rowName}>
                {renderRow}
              </SortableLocationRow>
            )
          })}
        </SortableContext>
      </div>
      </DndContext>
    </ScrollArea>
  )
}
