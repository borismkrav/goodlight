import type { ShotLocation } from "../api/shotTypes.ts"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { clockTextOfMinute } from "./scheduleMinutes.ts"
import { buildScheduleRows, type RowKeyOfBlock } from "./scheduleRows.ts"

// One row of the Overview's Shoot plan: a row of the Timeline tab (a location,
// "No location", or "Production"), with the time its first block starts. A row
// has no time of its own, so the Overview row takes it from the row's earliest
// accepted block.
export type ShootPlanLocationRow = {
  rowKey: string
  // What the Timeline tab's sticky column shows for the row: the location's
  // name, "No location", or "Production".
  rowName: string
  startMinute: number
  // The start as a clock time, such as "07:00".
  startClockText: string
  // The names of the row's blocks, earliest first, without a shot block that its
  // setup block already stands for.
  blockNames: string[]
}

// True for a shot block that lies inside the setup block of its own setup. The
// Timeline tab folds such a shot into its setup block, so the Overview names
// only the setup, and a location with one setup does not list the setup and each
// of its shots. The shot and its setup block are always in the same row, so the
// row does not need to be compared.
function isShotHeldBySetupBlock({
  entry,
  acceptedEntries,
  shotSetupIdByShotId,
}: {
  entry: TimelineEntry
  acceptedEntries: TimelineEntry[]
  shotSetupIdByShotId: Map<string, string | null>
}): boolean {
  if (entry.shot_id === null) {
    return false
  }
  const shotSetupId = shotSetupIdByShotId.get(entry.shot_id) ?? null
  if (shotSetupId === null) {
    return false
  }
  return acceptedEntries.some(
    (candidate) => candidate.entry_kind === "shot_setup" && candidate.shot_setup_id === shotSetupId,
  )
}

// Turns the Timeline's rows and blocks into the rows of the Overview's Shoot
// plan, sorted by the time each row's first block starts.
//
// Only accepted blocks count: a suggested block is not on the schedule yet and a
// removed block is off it. A row with no accepted block has no time to show, so
// it is left out. Rows that start at the same minute keep their order on the
// Timeline tab (`buildScheduleRows`).
export function buildShootPlanLocationRows({
  locations,
  entries,
  nameOfEntry,
  shotSetupIdByShotId,
  rowKeyOfBlock,
}: {
  locations: ShotLocation[]
  entries: TimelineEntry[]
  nameOfEntry: (entry: TimelineEntry) => string
  shotSetupIdByShotId: Map<string, string | null>
  rowKeyOfBlock: RowKeyOfBlock
}): ShootPlanLocationRow[] {
  const acceptedEntries = entries.filter((entry) => entry.timeline_status === "accepted")
  const scheduleRows = buildScheduleRows({ locations, entries: acceptedEntries, rowKeyOfBlock })
  const locationRows: ShootPlanLocationRow[] = []

  for (const scheduleRow of scheduleRows) {
    const rowEntries = acceptedEntries.filter((entry) => rowKeyOfBlock(entry) === scheduleRow.rowKey)
    if (rowEntries.length === 0) {
      continue
    }
    rowEntries.sort((first, second) => first.start_minute_of_shoot_day - second.start_minute_of_shoot_day)
    const namedEntries = rowEntries.filter(
      (entry) => !isShotHeldBySetupBlock({ entry, acceptedEntries, shotSetupIdByShotId }),
    )
    const startMinute = rowEntries[0].start_minute_of_shoot_day
    locationRows.push({
      rowKey: scheduleRow.rowKey,
      rowName: scheduleRow.rowName,
      startMinute,
      startClockText: clockTextOfMinute(startMinute),
      blockNames: namedEntries.map(nameOfEntry),
    })
  }

  // `Array.prototype.sort` keeps the order of equal items, so rows that start at
  // the same minute stay in the order `buildScheduleRows` gave them.
  locationRows.sort((first, second) => first.startMinute - second.startMinute)
  return locationRows
}
