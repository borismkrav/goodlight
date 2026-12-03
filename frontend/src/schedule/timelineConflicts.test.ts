import { describe, expect, it } from "vitest"
import type { TimelineEntry, TimelineEntryKind, TimelineStatus } from "../api/timelineTypes.ts"
import type { ClockChange } from "./clockChange.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"
import { conflictedEntryIdsOf, findTimelineConflicts as findConflictsInRows } from "./timelineConflicts.ts"

// The row of a block comes from the shot list in the app. These tests only need
// to say which blocks share a row, so each block built below is recorded here.
const rowKeyByEntryId = new Map<string, string>()
const rowKeyOfEntry: RowKeyOfEntry = (entry) => rowKeyByEntryId.get(entry.timeline_entry_id) ?? ""

// Every test runs on an ordinary day unless it passes a clock change.
function findTimelineConflicts(
  options: Omit<Parameters<typeof findConflictsInRows>[0], "rowKeyOfEntry" | "clockChange"> & {
    clockChange?: ClockChange
  },
) {
  return findConflictsInRows({ ...options, rowKeyOfEntry, clockChange: options.clockChange ?? null })
}

function buildEntry({
  id,
  row = "row-a",
  start,
  end,
  kind = "shot",
  shotId,
  setupId,
  status = "accepted",
}: {
  id: string
  row?: string
  start: number
  end: number
  kind?: TimelineEntryKind
  shotId?: string
  setupId?: string
  status?: TimelineStatus
}): TimelineEntry {
  rowKeyByEntryId.set(id, row)
  const isActivity = kind !== "shot" && kind !== "shot_setup"
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: start,
    end_minute_of_shoot_day: end,
    title: isActivity ? id : null,
    entry_kind: kind,
    shot_id: kind === "shot" ? (shotId ?? `shot-${id}`) : null,
    shot_setup_id: kind === "shot_setup" ? (setupId ?? `setup-${id}`) : null,
    is_locked: false,
    timeline_status: status,
    created_at: "2026-10-21T00:00:00Z",
  }
}

const NO_SETUPS: ReadonlyMap<string, string | null> = new Map()
const SHOOT_WINDOW = { startMinutes: 1000, endMinutes: 1200 }

describe("findTimelineConflicts: overlap", () => {
  it("reports two blocks of one row that share time", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1060 }),
      buildEntry({ id: "second", start: 1030, end: 1090 }),
    ]
    const conflicts = findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId: NO_SETUPS })

    expect(conflicts).toEqual([{ conflictKind: "overlap", timelineEntryIds: ["first", "second"] }])
  })

  it("does not report blocks that only touch", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1060 }),
      buildEntry({ id: "second", start: 1060, end: 1090 }),
    ]

    expect(findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })

  it("does not report blocks that share time in different rows, because that can be intentional", () => {
    const entries = [
      buildEntry({ id: "first", row: "row-a", start: 1000, end: 1060 }),
      buildEntry({ id: "second", row: "row-b", start: 1030, end: 1090 }),
    ]

    expect(findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })

  it("does not report a shot block inside the block of its own setup in the same row", () => {
    const entries = [
      buildEntry({ id: "setup", kind: "shot_setup", setupId: "setup-1", start: 1000, end: 1120 }),
      buildEntry({ id: "inside", shotId: "shot-1", start: 1010, end: 1040 }),
    ]
    const shotSetupIdByShotId = new Map([["shot-1", "setup-1"]])

    expect(findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId })).toEqual([])
  })

  it("reports a shot block that overlaps a setup block of a different setup", () => {
    const entries = [
      buildEntry({ id: "setup", kind: "shot_setup", setupId: "setup-1", start: 1000, end: 1120 }),
      buildEntry({ id: "stranger", shotId: "shot-2", start: 1010, end: 1040 }),
    ]
    const shotSetupIdByShotId = new Map([["shot-2", "setup-2"]])
    const conflicts = findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId })

    expect(conflicts).toEqual([{ conflictKind: "overlap", timelineEntryIds: ["setup", "stranger"] }])
  })

  it("ignores removed blocks", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1060 }),
      buildEntry({ id: "dropped", start: 1030, end: 1090, status: "removed" }),
    ]

    expect(findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })
})

describe("findTimelineConflicts: outside its setup", () => {
  it("reports a shot block that sticks out of its setup block", () => {
    const entries = [
      buildEntry({ id: "setup", kind: "shot_setup", setupId: "setup-1", start: 1000, end: 1060 }),
      buildEntry({ id: "sticking-out", shotId: "shot-1", start: 1040, end: 1090 }),
    ]
    const shotSetupIdByShotId = new Map([["shot-1", "setup-1"]])
    const conflicts = findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId })

    expect(conflicts).toEqual([{ conflictKind: "outside_setup", timelineEntryIds: ["sticking-out", "setup"] }])
  })
})

describe("findTimelineConflicts: outside the shoot window", () => {
  it("reports a shot block that starts before the window opens or ends after it closes", () => {
    const entries = [
      buildEntry({ id: "early", row: "row-a", start: 950, end: 1010 }),
      buildEntry({ id: "late", row: "row-b", start: 1150, end: 1250 }),
      buildEntry({ id: "inside", row: "row-c", start: 1050, end: 1100 }),
    ]
    const conflicts = findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })

    expect(conflicts).toEqual([
      { conflictKind: "outside_shoot_window", timelineEntryIds: ["early"] },
      { conflictKind: "outside_shoot_window", timelineEntryIds: ["late"] },
    ])
  })

  it("reports a setup block outside the window", () => {
    const entries = [buildEntry({ id: "setup", kind: "shot_setup", start: 900, end: 1100 })]
    const conflicts = findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })

    expect(conflicts).toEqual([{ conflictKind: "outside_shoot_window", timelineEntryIds: ["setup"] }])
  })

  it("does not report an activity such as arriving before the window opens", () => {
    const entries = [buildEntry({ id: "arrive", kind: "arrive", start: 940, end: 1000 })]

    expect(findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })

  it("reports an activity such as cutting the cake that runs past the window's end", () => {
    const entries = [buildEntry({ id: "cake", kind: "other", start: 1180, end: 1230 })]
    const conflicts = findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })

    expect(conflicts).toEqual([{ conflictKind: "outside_shoot_window", timelineEntryIds: ["cake"] }])
  })

  it("reports a break that starts before the window opens", () => {
    const entries = [buildEntry({ id: "coffee", kind: "break", start: 960, end: 1020 })]
    const conflicts = findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })

    expect(conflicts).toEqual([{ conflictKind: "outside_shoot_window", timelineEntryIds: ["coffee"] }])
  })

  it("does not report packing up or travel after the window closes", () => {
    const entries = [
      buildEntry({ id: "packup", kind: "packup", start: 1190, end: 1250, row: "row-b" }),
      buildEntry({ id: "drive", kind: "travel", start: 1210, end: 1270, row: "row-c" }),
    ]

    expect(findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })

  it("does not flag an activity that overlaps a block in another row", () => {
    const entries = [
      buildEntry({ id: "shot", start: 1000, end: 1040, row: "row-a" }),
      buildEntry({ id: "cake", kind: "other", start: 1010, end: 1030, row: "row-b" }),
    ]

    expect(findTimelineConflicts({ entries, shootWindow: SHOOT_WINDOW, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })

  it("reports nothing about the window when the plan has none", () => {
    const entries = [buildEntry({ id: "anywhere", start: 100, end: 160 })]

    expect(findTimelineConflicts({ entries, shootWindow: null, shotSetupIdByShotId: NO_SETUPS })).toEqual([])
  })
})

describe("conflictedEntryIdsOf", () => {
  it("collects every id named by any conflict once", () => {
    const conflictedEntryIds = conflictedEntryIdsOf([
      { conflictKind: "overlap", timelineEntryIds: ["a", "b"] },
      { conflictKind: "outside_shoot_window", timelineEntryIds: ["b"] },
      { conflictKind: "outside_setup", timelineEntryIds: ["c", "d"] },
    ])

    expect([...conflictedEntryIds].sort()).toEqual(["a", "b", "c", "d"])
  })
})

describe("findTimelineConflicts on the day the clocks change", () => {
  const CLOCKS_GO_FORWARD_AT_TWO = { changeMinute: 120, shiftMinutes: 60 }

  it("flags a block across the skipped hour and leaves the blocks before and after it alone", () => {
    const entries = [
      buildEntry({ id: "travel", kind: "travel", start: 60, end: 240 }),
      buildEntry({ id: "early", kind: "arrive", row: "row-b", start: 0, end: 120 }),
      buildEntry({ id: "late", kind: "arrive", row: "row-b", start: 180, end: 240 }),
    ]

    const conflicts = findTimelineConflicts({
      entries,
      shootWindow: null,
      shotSetupIdByShotId: NO_SETUPS,
      clockChange: CLOCKS_GO_FORWARD_AT_TWO,
    })

    expect(conflicts).toEqual([{ conflictKind: "clock_change", timelineEntryIds: ["travel"] }])
  })
})

