import { describe, expect, it } from "vitest"
import type { TimelineEntry, TimelineEntryKind, TimelineStatus } from "../api/timelineTypes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"
import { buildScheduleLayout, findFoldableSetupEntryIds } from "./timelineLayout.ts"

// The row of a block comes from the shot list in the app. These tests only need
// to say which blocks share a row, so each block built below is recorded here.
const rowKeyByEntryId = new Map<string, string>()
const rowKeyOfEntry: RowKeyOfEntry = (entry) => rowKeyByEntryId.get(entry.timeline_entry_id) ?? ""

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
const NOTHING_COLLAPSED: ReadonlySet<string> = new Set()

function idsOfBlockRows(blockRows: { blocks: { entry: TimelineEntry }[] }[]): string[][] {
  return blockRows.map((blockRow) => blockRow.blocks.map((block) => block.entry.timeline_entry_id))
}

describe("buildScheduleLayout: block rows", () => {
  it("puts blocks that share time in separate block rows", () => {
    const layout = buildScheduleLayout({
      entries: [buildEntry({ id: "first", start: 1000, end: 1060 }), buildEntry({ id: "second", start: 1030, end: 1090 })],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId: NO_SETUPS,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })

    expect(idsOfBlockRows(layout.rowLayouts[0].blockRows)).toEqual([["first"], ["second"]])
  })

  it("lets blocks that only touch share a block row", () => {
    const layout = buildScheduleLayout({
      entries: [buildEntry({ id: "first", start: 1000, end: 1060 }), buildEntry({ id: "second", start: 1060, end: 1090 })],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId: NO_SETUPS,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })

    expect(idsOfBlockRows(layout.rowLayouts[0].blockRows)).toEqual([["first", "second"]])
  })

  it("gives an empty row one empty block row", () => {
    const layout = buildScheduleLayout({
      entries: [],
      rowKeys: ["row-a", "row-b"],
      rowKeyOfEntry,
      shotSetupIdByShotId: NO_SETUPS,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })

    expect(layout.rowLayouts.map((rowLayout) => rowLayout.rowKey)).toEqual(["row-a", "row-b"])
    expect(layout.rowLayouts[0].blockRows).toEqual([{ blocks: [] }])
    expect(layout.rowLayouts[1].blockRows).toEqual([{ blocks: [] }])
  })

  it("skips removed blocks and blocks of rows that are not listed", () => {
    const layout = buildScheduleLayout({
      entries: [
        buildEntry({ id: "dropped", start: 1000, end: 1060, status: "removed" }),
        buildEntry({ id: "elsewhere", row: "row-z", start: 1000, end: 1060 }),
      ],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId: NO_SETUPS,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })

    expect(layout.rowLayouts[0].blockRows).toEqual([{ blocks: [] }])
  })
})

describe("buildScheduleLayout: setups with shots", () => {
  const setupEntry = buildEntry({ id: "setup", kind: "shot_setup", setupId: "setup-1", start: 1000, end: 1120 })
  const firstShot = buildEntry({ id: "shot-a", shotId: "shot-1", start: 1000, end: 1030 })
  const secondShot = buildEntry({ id: "shot-b", shotId: "shot-2", start: 1020, end: 1050 })
  const shotSetupIdByShotId = new Map<string, string | null>([
    ["shot-1", "setup-1"],
    ["shot-2", "setup-1"],
  ])

  it("hides the nested shot blocks of a collapsed setup but counts them", () => {
    const layout = buildScheduleLayout({
      entries: [setupEntry, firstShot, secondShot],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId,
      collapsedSetupEntryIds: new Set(["setup"]),
    })

    expect(idsOfBlockRows(layout.rowLayouts[0].blockRows)).toEqual([["setup"]])
    expect(layout.nestedShotCountBySetupEntryId.get("setup")).toBe(2)
  })

  it("adds nested block rows right under the block row of a setup that is not collapsed", () => {
    const layout = buildScheduleLayout({
      entries: [setupEntry, firstShot, secondShot],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })
    const blockRows = layout.rowLayouts[0].blockRows

    expect(idsOfBlockRows(blockRows)).toEqual([["setup"], ["shot-a"], ["shot-b"]])
    expect(blockRows[0].blocks[0].isNestedInSetup).toBe(false)
    expect(blockRows[1].blocks[0].isNestedInSetup).toBe(true)
    expect(blockRows[2].blocks[0].isNestedInSetup).toBe(true)
  })

  it("draws a shot that sticks out of its setup at the top level, so the problem stays visible", () => {
    const stickingOutShot = buildEntry({ id: "sticking-out", shotId: "shot-1", start: 1100, end: 1160 })
    const layout = buildScheduleLayout({
      entries: [setupEntry, stickingOutShot],
      rowKeys: ["row-a"],
      rowKeyOfEntry,
      shotSetupIdByShotId,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })
    const blocks = layout.rowLayouts[0].blockRows.flatMap((blockRow) => blockRow.blocks)

    expect(blocks.find((block) => block.entry.timeline_entry_id === "sticking-out")?.isNestedInSetup).toBe(false)
    expect(layout.nestedShotCountBySetupEntryId.get("setup")).toBe(0)
  })

  it("does not nest a shot that sits in a different row from its setup block", () => {
    const shotInOtherRow = buildEntry({ id: "other-row-shot", row: "row-b", shotId: "shot-1", start: 1000, end: 1030 })
    const layout = buildScheduleLayout({
      entries: [setupEntry, shotInOtherRow],
      rowKeys: ["row-a", "row-b"],
      rowKeyOfEntry,
      shotSetupIdByShotId,
      collapsedSetupEntryIds: NOTHING_COLLAPSED,
    })

    expect(idsOfBlockRows(layout.rowLayouts[0].blockRows)).toEqual([["setup"]])
    expect(idsOfBlockRows(layout.rowLayouts[1].blockRows)).toEqual([["other-row-shot"]])
  })
})

describe("findFoldableSetupEntryIds", () => {
  it("lists only the setup blocks that have a shot block inside them", () => {
    const shotSetupIdByShotId = new Map([["shot-a", "setup-with-shots"]])
    const foldableIds = findFoldableSetupEntryIds(
      [
        buildEntry({ id: "with-shots", kind: "shot_setup", setupId: "setup-with-shots", start: 1000, end: 1060 }),
        buildEntry({ id: "empty", kind: "shot_setup", setupId: "setup-empty", start: 1100, end: 1160 }),
        buildEntry({ id: "inside", shotId: "shot-a", start: 1000, end: 1005 }),
      ],
      shotSetupIdByShotId,
    )

    expect(foldableIds).toEqual(["with-shots"])
  })
})
