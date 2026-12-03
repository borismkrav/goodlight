import type { TimelineEntry } from "../api/timelineTypes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"

// Where each block sits inside its chart row. A chart row is one location of the
// shot list (`scheduleRows.ts`). It is drawn as several block rows stacked on top
// of each other, so blocks that share time never print on top of each other. A
// setup block is followed by its shot blocks, which get block rows of their own
// right under it. The person can collapse a setup with many shots into one
// compact bar, and the shots are then hidden until it is opened again.

export type LaidOutBlock = {
  entry: TimelineEntry
  // True for a shot block drawn under the block of its own setup.
  isNestedInSetup: boolean
}

// One horizontal strip of blocks inside a chart row.
export type BlockRow = {
  blocks: LaidOutBlock[]
}

export type RowLayout = {
  // The chart row these block rows belong to (`ScheduleRow.rowKey`).
  rowKey: string
  blockRows: BlockRow[]
}

export type ScheduleLayout = {
  rowLayouts: RowLayout[]
  // For each setup block: how many of the setup's shots have a block under it.
  // The bar shows it as "2 shots".
  nestedShotCountBySetupEntryId: Map<string, number>
}

function isActive(entry: TimelineEntry): boolean {
  return entry.timeline_status !== "removed"
}

// Puts blocks in start order, each in the first block row whose last block has
// already ended. A block that starts where another ends may share its block row.
function packIntoBlockRows(entries: TimelineEntry[]): TimelineEntry[][] {
  const entriesInStartOrder = [...entries].sort(
    (first, second) =>
      first.start_minute_of_shoot_day - second.start_minute_of_shoot_day ||
      first.end_minute_of_shoot_day - second.end_minute_of_shoot_day,
  )
  const blockRows: TimelineEntry[][] = []
  const blockRowEndMinutes: number[] = []
  for (const entry of entriesInStartOrder) {
    let blockRowIndex = blockRowEndMinutes.findIndex((endMinute) => endMinute <= entry.start_minute_of_shoot_day)
    if (blockRowIndex === -1) {
      blockRowIndex = blockRowEndMinutes.length
      blockRows.push([])
    }
    blockRows[blockRowIndex].push(entry)
    blockRowEndMinutes[blockRowIndex] = entry.end_minute_of_shoot_day
  }
  return blockRows
}

// The shot blocks that belong inside a setup block: a shot of that setup, and a
// time range that fits within the setup's. A shot block that sticks out of its
// setup is drawn on its own, so the problem stays visible. `candidateEntries` is
// the blocks of one chart row; a shot of the setup is always in the setup's row,
// because both rows come from that one setup's location.
function findNestedShotBlocks(
  setupEntry: TimelineEntry,
  candidateEntries: TimelineEntry[],
  shotSetupIdByShotId: ReadonlyMap<string, string | null>,
): TimelineEntry[] {
  return candidateEntries.filter(
    (entry) =>
      entry.entry_kind === "shot" &&
      entry.shot_id !== null &&
      shotSetupIdByShotId.get(entry.shot_id) === setupEntry.shot_setup_id &&
      entry.start_minute_of_shoot_day >= setupEntry.start_minute_of_shoot_day &&
      entry.end_minute_of_shoot_day <= setupEntry.end_minute_of_shoot_day,
  )
}

// The ids of the setup blocks that have shot blocks nested inside them, which
// are the only setups that show a fold button. The "Collapse all" button folds
// exactly these, so it never marks a setup that has nothing to hide.
export function findFoldableSetupEntryIds(
  entries: TimelineEntry[],
  shotSetupIdByShotId: ReadonlyMap<string, string | null>,
): string[] {
  const activeEntries = entries.filter(isActive)
  return activeEntries
    .filter((entry) => entry.entry_kind === "shot_setup")
    .filter((setupEntry) => findNestedShotBlocks(setupEntry, activeEntries, shotSetupIdByShotId).length > 0)
    .map((setupEntry) => setupEntry.timeline_entry_id)
}

// Lays out every chart row. `collapsedSetupEntryIds` are the setup blocks the
// person folded up; every other setup shows its shots. `rowKeys` is the chart
// rows top to bottom (`ScheduleRow.rowKey`), so an empty row still gets one empty
// block row. `rowKeyOfEntry` says which row each block is in; a block whose row
// is not listed is not laid out.
export function buildScheduleLayout({
  entries,
  rowKeys,
  rowKeyOfEntry,
  shotSetupIdByShotId,
  collapsedSetupEntryIds,
}: {
  entries: TimelineEntry[]
  rowKeys: string[]
  rowKeyOfEntry: RowKeyOfEntry
  shotSetupIdByShotId: ReadonlyMap<string, string | null>
  collapsedSetupEntryIds: ReadonlySet<string>
}): ScheduleLayout {
  const activeEntries = entries.filter(isActive)
  const nestedShotCountBySetupEntryId = new Map<string, number>()
  const rowLayouts: RowLayout[] = []

  for (const rowKey of rowKeys) {
    const rowEntries = activeEntries.filter((entry) => rowKeyOfEntry(entry) === rowKey)
    const setupEntries = rowEntries.filter((entry) => entry.entry_kind === "shot_setup")
    const nestedShotEntryIds = new Set<string>()
    const nestedShotsBySetupEntryId = new Map<string, TimelineEntry[]>()
    for (const setupEntry of setupEntries) {
      const nestedShots = findNestedShotBlocks(setupEntry, rowEntries, shotSetupIdByShotId)
      nestedShotsBySetupEntryId.set(setupEntry.timeline_entry_id, nestedShots)
      nestedShotCountBySetupEntryId.set(setupEntry.timeline_entry_id, nestedShots.length)
      for (const nestedShot of nestedShots) {
        nestedShotEntryIds.add(nestedShot.timeline_entry_id)
      }
    }

    const topLevelEntries = rowEntries.filter((entry) => !nestedShotEntryIds.has(entry.timeline_entry_id))
    const blockRows: BlockRow[] = []
    for (const topLevelBlockRow of packIntoBlockRows(topLevelEntries)) {
      blockRows.push({ blocks: topLevelBlockRow.map((entry) => ({ entry, isNestedInSetup: false })) })
      const expandedSetupsInBlockRow = topLevelBlockRow.filter(
        (entry) => entry.entry_kind === "shot_setup" && !collapsedSetupEntryIds.has(entry.timeline_entry_id),
      )
      const nestedShotsOfBlockRow = expandedSetupsInBlockRow.flatMap(
        (setupEntry) => nestedShotsBySetupEntryId.get(setupEntry.timeline_entry_id) ?? [],
      )
      for (const nestedBlockRow of packIntoBlockRows(nestedShotsOfBlockRow)) {
        blockRows.push({ blocks: nestedBlockRow.map((entry) => ({ entry, isNestedInSetup: true })) })
      }
    }
    rowLayouts.push({ rowKey, blockRows: blockRows.length === 0 ? [{ blocks: [] }] : blockRows })
  }
  return { rowLayouts, nestedShotCountBySetupEntryId }
}
