import type { TimelineEntry } from "../../../api/timelineTypes.ts"
import { describeClockChange, type ClockChange } from "../../../schedule/clockChange.ts"
import { formatMinuteRange, type MinuteRange } from "../../../schedule/scheduleMinutes.ts"
import type { RowKeyOfEntry, ScheduleRow } from "../../../schedule/scheduleRows.ts"
import type { TimelineConflict } from "../../../schedule/timelineConflicts.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"

type ScheduleConflictListProps = {
  conflicts: TimelineConflict[]
  entries: TimelineEntry[]
  // The chart's rows and the rule that puts a block in one, so an overlap can
  // name the location where it happens.
  rows: ScheduleRow[]
  rowKeyOfEntry: RowKeyOfEntry
  shootWindow: MinuteRange | null
  // The clocks changing on the shoot date, or null on an ordinary day.
  clockChange: ClockChange | null
  nameOfEntry: (entry: TimelineEntry) => string
  onSelectEntry: (timelineEntryId: string) => void
}

// The findings under the chart, in words. Nothing here is an error and nothing is
// moved: two blocks may overlap on purpose, and a shot may sit outside its
// setup or the window when that is the plan. The list says what it found and
// each line selects the first block it names, so the person can look and decide.
export function ScheduleConflictList({
  conflicts,
  entries,
  rows,
  rowKeyOfEntry,
  shootWindow,
  clockChange,
  nameOfEntry,
  onSelectEntry,
}: ScheduleConflictListProps) {
  if (conflicts.length === 0) {
    return null
  }
  const entryById = new Map(entries.map((entry) => [entry.timeline_entry_id, entry]))
  const rowNameByRowKey = new Map(rows.map((row) => [row.rowKey, row.rowName]))

  function describeConflict(conflict: TimelineConflict): string {
    const [firstEntryId, secondEntryId] = conflict.timelineEntryIds
    const firstEntry = entryById.get(firstEntryId)
    const secondEntry = secondEntryId === undefined ? undefined : entryById.get(secondEntryId)
    const firstName = firstEntry === undefined ? "A block" : nameOfEntry(firstEntry)
    const secondName = secondEntry === undefined ? "another block" : nameOfEntry(secondEntry)
    if (conflict.conflictKind === "overlap") {
      const rowName =
        firstEntry === undefined ? "the same row" : (rowNameByRowKey.get(rowKeyOfEntry(firstEntry)) ?? "the same row")
      return `${firstName} and ${secondName} overlap in ${rowName}.`
    }
    if (conflict.conflictKind === "outside_setup") {
      return `${firstName} is not inside the time of ${secondName}.`
    }
    if (conflict.conflictKind === "clock_change" && clockChange !== null) {
      return describeClockChange(clockChange, firstName)
    }
    const windowText =
      shootWindow === null ? "" : ` (${formatMinuteRange(shootWindow.startMinutes, shootWindow.endMinutes)})`
    return `${firstName} is outside the shoot window${windowText}.`
  }

  return (
    <section aria-label="Schedule conflicts" className="flex flex-col gap-2">
      <h3 className="eyebrow-label">
        To check · {conflicts.length}
      </h3>
      <p className="text-body-md text-on-surface-variant">
        These are only flagged. Overlap can be on purpose, and nothing was moved.
      </p>
      <ul className="flex flex-col gap-1">
        {conflicts.map((conflict) => (
          <li key={`${conflict.conflictKind}-${conflict.timelineEntryIds.join("-")}`}>
            <Button
              type="button"
              className="flex cursor-pointer items-center gap-2 rounded-shape-sm px-2 py-1 text-left text-body-md text-on-surface transition-colors hover:bg-surface-container-high"
              onClick={() => onSelectEntry(conflict.timelineEntryIds[0])}
            >
              <MaterialIcon size="sm" name="warning" className="shrink-0 text-error" />
              {describeConflict(conflict)}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}
