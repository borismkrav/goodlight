import type { Shot, ShotLocation, ShotSetup } from "../api/shotTypes.ts"
import type { TimelineEntry, TimelineEntryKind } from "../api/timelineTypes.ts"

// The rows of the Shoot Day chart, and the one rule that says which row a block
// is in. Every part of the app that groups blocks (the chart, the ripple, the
// overlap check, the Overview, the printed call sheet) asks this file, so they
// cannot disagree.
//
// A row is a location of the plan, taken from the Shots tab. The row of a block
// is worked out from the shot list each time and is never stored:
//
// - A setup block is in the row of its setup's location.
// - A shot block is in the row of its shot's setup's location.
// - A setup with no location, a shot with no setup, and a setup or shot that is
//   no longer on the shot list are in the "No location" row.
// - An activity (arrive, travel, break, ...) is in the "Production" row.
//
// Because the row comes from the shot list, changing a setup's location on the
// Shots tab moves its blocks on the chart by itself, and a block can only move
// sideways in time, never to another row.

// The keys of the two rows that are not a location. A location's key is its
// `shot_location_id`, which is a generated id and so never equals either of these.
export const NO_LOCATION_ROW_KEY = "no-location"
export const PRODUCTION_ROW_KEY = "production"

export const NO_LOCATION_ROW_NAME = "No location"
export const PRODUCTION_ROW_NAME = "Production"

// One row of the chart, top to bottom.
export type ScheduleRow = {
  // A location's id, `NO_LOCATION_ROW_KEY`, or `PRODUCTION_ROW_KEY`.
  rowKey: string
  // What the sticky column shows: the location's name, "No location", or "Production".
  rowName: string
}

// True for a row that is a location of the plan, which a person can move up or
// down. "No location" and "Production" are not locations, so they stay where
// they are, below every location.
export function isLocationRow(row: ScheduleRow): boolean {
  return row.rowKey !== NO_LOCATION_ROW_KEY && row.rowKey !== PRODUCTION_ROW_KEY
}

// What the row rule needs to know about a block. A saved `TimelineEntry` has it,
// and so does a shot or setup that is being dragged from the palette and has no
// entry yet.
export type BlockRowSubject = {
  entry_kind: TimelineEntryKind
  shot_id?: string | null
  shot_setup_id?: string | null
}

export type RowKeyOfBlock = (block: BlockRowSubject) => string

// The same rule, asked about a saved entry. The schedule rules (ripple, overlap,
// linked resize, layout) only ever ask about entries, so they take this type. A
// `RowKeyOfBlock` is accepted wherever a `RowKeyOfEntry` is wanted, and a test
// can pass a small function of its own.
export type RowKeyOfEntry = (entry: TimelineEntry) => string

// Builds the function that answers "which row is this block in?" from the shot
// list. A location id that is not in `locations` (for example while the shot
// list is changing) counts as no location, so a block always has a row that
// the chart draws.
export function buildRowKeyOfBlock({
  locations,
  setups,
  shots,
}: {
  locations: Pick<ShotLocation, "shot_location_id">[]
  setups: Pick<ShotSetup, "shot_setup_id" | "shot_location_id">[]
  shots: Pick<Shot, "shot_id" | "shot_setup_id">[]
}): RowKeyOfBlock {
  const knownLocationIds = new Set(locations.map((location) => location.shot_location_id))
  const shotLocationIdBySetupId = new Map(setups.map((setup) => [setup.shot_setup_id, setup.shot_location_id]))
  const shotSetupIdByShotId = new Map(shots.map((shot) => [shot.shot_id, shot.shot_setup_id]))

  function rowKeyOfSetupId(shotSetupId: string | null | undefined): string {
    if (shotSetupId === null || shotSetupId === undefined) {
      return NO_LOCATION_ROW_KEY
    }
    const shotLocationId = shotLocationIdBySetupId.get(shotSetupId) ?? null
    if (shotLocationId === null || !knownLocationIds.has(shotLocationId)) {
      return NO_LOCATION_ROW_KEY
    }
    return shotLocationId
  }

  return (block) => {
    if (block.entry_kind === "shot_setup") {
      return rowKeyOfSetupId(block.shot_setup_id)
    }
    if (block.entry_kind === "shot") {
      const shotSetupId = block.shot_id === null || block.shot_id === undefined ? null : shotSetupIdByShotId.get(block.shot_id)
      return rowKeyOfSetupId(shotSetupId)
    }
    return PRODUCTION_ROW_KEY
  }
}

// The rows of the chart from top to bottom:
// 1. Every location of the plan in `sequence` order, even a location with no
//    block, so a person can see where a setup of that location would land.
// 2. "No location", only when a block is in it.
// 3. "Production", only when a block is in it. It is also the only row when
//    there are no locations and no other row, so the chart always has a time
//    area to drop on.
//
// Removed blocks are not drawn, so they never make a row appear. A suggested
// block is drawn (dashed), so it does. `draggedBlock` is a palette item being
// dragged: its row appears while the pointer is down, so the drop preview has a
// row to be drawn in even when no block is there yet.
export function buildScheduleRows({
  locations,
  entries,
  rowKeyOfBlock,
  draggedBlock = null,
}: {
  locations: ShotLocation[]
  entries: TimelineEntry[]
  rowKeyOfBlock: RowKeyOfBlock
  draggedBlock?: BlockRowSubject | null
}): ScheduleRow[] {
  const rowKeysInUse = new Set(
    entries.filter((entry) => entry.timeline_status !== "removed").map((entry) => rowKeyOfBlock(entry)),
  )
  if (draggedBlock !== null) {
    rowKeysInUse.add(rowKeyOfBlock(draggedBlock))
  }

  const locationsInSequenceOrder = [...locations].sort((first, second) => first.sequence - second.sequence)
  const rows: ScheduleRow[] = locationsInSequenceOrder.map((location) => ({
    rowKey: location.shot_location_id,
    rowName: location.location_name,
  }))
  if (rowKeysInUse.has(NO_LOCATION_ROW_KEY)) {
    rows.push({ rowKey: NO_LOCATION_ROW_KEY, rowName: NO_LOCATION_ROW_NAME })
  }
  if (rowKeysInUse.has(PRODUCTION_ROW_KEY) || rows.length === 0) {
    rows.push({ rowKey: PRODUCTION_ROW_KEY, rowName: PRODUCTION_ROW_NAME })
  }
  return rows
}
