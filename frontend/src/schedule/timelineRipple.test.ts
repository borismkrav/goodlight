import { describe, expect, it } from "vitest"
import type { TimelineEntry, TimelineEntryKind, TimelineStatus } from "../api/timelineTypes.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"
import { applyTimeChanges, buildUndoChanges, planTimelineChange } from "./timelineRipple.ts"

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
  isLocked = false,
  status = "accepted",
}: {
  id: string
  row?: string
  start: number
  end: number
  kind?: TimelineEntryKind
  isLocked?: boolean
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
    shot_id: kind === "shot" ? `shot-${id}` : null,
    shot_setup_id: kind === "shot_setup" ? `setup-${id}` : null,
    is_locked: isLocked,
    timeline_status: status,
    created_at: "2026-10-21T00:00:00Z",
  }
}

function nameOfEntry(entry: TimelineEntry): string {
  return entry.timeline_entry_id
}

function planMove({ entries, id, start, end }: { entries: TimelineEntry[]; id: string; start: number; end: number }) {
  return planTimelineChange({
    entries,
    editedBlock: { timelineEntryId: id, startMinute: start, endMinute: end },
    nameOfEntry,
    rowKeyOfEntry,
  })
}

describe("planTimelineChange: which blocks ripple", () => {
  it("shifts later shots of the same row by the change in the end time when a block moves later", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1040, end: 1070 }),
      buildEntry({ id: "third", start: 1080, end: 1100 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.rippleMinutes).toBe(20)
    expect(changePlan.editedChange).toEqual({
      timeline_entry_id: "first",
      start_minute_of_shoot_day: 1020,
      end_minute_of_shoot_day: 1050,
    })
    expect(changePlan.laterShotChanges).toEqual([
      { timeline_entry_id: "second", start_minute_of_shoot_day: 1060, end_minute_of_shoot_day: 1090 },
      { timeline_entry_id: "third", start_minute_of_shoot_day: 1100, end_minute_of_shoot_day: 1120 },
    ])
    expect(changePlan.blockedReasons).toEqual([])
  })

  it("leaves shots in other rows where they are", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "same-row", start: 1040, end: 1070 }),
      buildEntry({ id: "other-row", row: "row-b", start: 1040, end: 1070 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.laterShotChanges.map((change) => change.timeline_entry_id)).toEqual(["same-row"])
  })

  it("ripples by the end-time change when the end edge is stretched longer", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1030, end: 1060 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1000, end: 1045 })

    expect(changePlan.rippleMinutes).toBe(15)
    expect(changePlan.laterShotChanges).toEqual([
      { timeline_entry_id: "second", start_minute_of_shoot_day: 1045, end_minute_of_shoot_day: 1075 },
    ])
  })

  it("ripples earlier when the end edge is made shorter", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1040, end: 1070 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1000, end: 1015 })

    expect(changePlan.rippleMinutes).toBe(-15)
    expect(changePlan.laterShotChanges[0]).toMatchObject({
      timeline_entry_id: "second",
      start_minute_of_shoot_day: 1025,
      end_minute_of_shoot_day: 1055,
    })
    expect(changePlan.blockedReasons).toEqual([])
  })

  it("ripples earlier when a block moves earlier", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1040, end: 1070 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 980, end: 1010 })

    expect(changePlan.rippleMinutes).toBe(-20)
    expect(changePlan.laterShotChanges[0]).toMatchObject({
      timeline_entry_id: "second",
      start_minute_of_shoot_day: 1020,
      end_minute_of_shoot_day: 1050,
    })
  })

  it("does not ripple when only the start edge is dragged, because the end stays", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1040, end: 1070 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1010, end: 1030 })

    expect(changePlan.rippleMinutes).toBe(0)
    expect(changePlan.laterShotChanges).toEqual([])
    expect(changePlan.blockedReasons).toEqual([])
  })

  it("returns no later changes when no shot comes after the block, so no dialog is needed", () => {
    const entries = [
      buildEntry({ id: "earlier", start: 900, end: 930 }),
      buildEntry({ id: "first", start: 1000, end: 1030 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.laterShotChanges).toEqual([])
    expect(changePlan.blockedReasons).toEqual([])
    expect(changePlan.rippleMinutes).toBe(20)
  })

  it("ignores removed blocks", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "dropped", start: 1040, end: 1070, status: "removed" }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.laterShotChanges).toEqual([])
  })

  it("ignores a block that starts before the edited block ended", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1060 }),
      buildEntry({ id: "inside", start: 1030, end: 1050 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1080 })

    expect(changePlan.laterShotChanges).toEqual([])
  })

  it("shifts later setup blocks as well as shot blocks", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "setup", kind: "shot_setup", start: 1040, end: 1100 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1010, end: 1040 })

    expect(changePlan.laterShotChanges.map((change) => change.timeline_entry_id)).toEqual(["setup"])
  })

  it("returns only the edited change when the block is not in the list", () => {
    const changePlan = planMove({ entries: [], id: "missing", start: 1000, end: 1030 })

    expect(changePlan.laterShotChanges).toEqual([])
    expect(changePlan.blockedReasons).toEqual([])
  })
})

describe("planTimelineChange: anchors", () => {
  it("never moves a locked shot block or an activity", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "movable", start: 1040, end: 1060 }),
      buildEntry({ id: "locked-shot", start: 1200, end: 1230, isLocked: true }),
      buildEntry({ id: "travel", kind: "travel", start: 1300, end: 1330 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1010, end: 1040 })

    expect(changePlan.laterShotChanges.map((change) => change.timeline_entry_id)).toEqual(["movable"])
  })

  it("blocks the ripple when a shifted block would run into a locked block, naming both", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "movable", start: 1040, end: 1070 }),
      buildEntry({ id: "locked-shot", start: 1090, end: 1120, isLocked: true }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1030, end: 1060 })

    expect(changePlan.blockedReasons).toEqual(["movable would run into the locked block locked-shot."])
  })

  it("blocks the ripple when a shifted block would run into an activity, naming both", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "movable", start: 1040, end: 1070 }),
      buildEntry({ id: "travel", kind: "travel", start: 1080, end: 1110 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.blockedReasons).toEqual(["movable would run into the fixed activity travel."])
  })

  it("does not block when the shifted block stops short of the anchor", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "movable", start: 1040, end: 1070 }),
      buildEntry({ id: "travel", kind: "travel", start: 1100, end: 1130 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })

    expect(changePlan.blockedReasons).toEqual([])
  })

  it("does not block on an overlap with an anchor that existed before the shift", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "movable", start: 1040, end: 1070 }),
      buildEntry({ id: "travel", kind: "travel", start: 1050, end: 1080 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1010, end: 1040 })

    expect(changePlan.blockedReasons).toEqual([])
  })

  it("blocks when pulling a block earlier would run it into an anchor before it", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1060 }),
      buildEntry({ id: "movable", start: 1070, end: 1100 }),
      buildEntry({ id: "locked-between", start: 1060, end: 1065, isLocked: true }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1000, end: 1030 })

    expect(changePlan.blockedReasons).toEqual(["movable would run into the locked block locked-between."])
  })
})

describe("planTimelineChange: schedule bounds", () => {
  it("blocks a ripple that would push a block past the end of the schedule", () => {
    const entries = [
      buildEntry({ id: "first", start: 2700, end: 2730 }),
      buildEntry({ id: "last", start: 2780, end: 2870 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 2730, end: 2760 })

    expect(changePlan.blockedReasons).toEqual(["last would move past the end of the schedule."])
  })
})

describe("applyTimeChanges", () => {
  it("updates the times of changed blocks and keeps the other entries as the same objects", () => {
    const first = buildEntry({ id: "first", start: 1000, end: 1030 })
    const untouched = buildEntry({ id: "untouched", start: 1100, end: 1130 })
    const changedEntries = applyTimeChanges(
      [first, untouched],
      [
        {
          timeline_entry_id: "first",
          start_minute_of_shoot_day: 1010,
          end_minute_of_shoot_day: 1050,
        },
      ],
    )

    expect(changedEntries[0]).toMatchObject({
      timeline_entry_id: "first",
      start_minute_of_shoot_day: 1010,
      end_minute_of_shoot_day: 1050,
    })
    expect(changedEntries[1]).toBe(untouched)
    expect(first.start_minute_of_shoot_day).toBe(1000)
  })
})

describe("buildUndoChanges", () => {
  it("restores the old times of every changed block, ripple included", () => {
    const entries = [
      buildEntry({ id: "first", start: 1000, end: 1030 }),
      buildEntry({ id: "second", start: 1040, end: 1070 }),
      buildEntry({ id: "third", start: 1080, end: 1100 }),
    ]
    const changePlan = planMove({ entries, id: "first", start: 1020, end: 1050 })
    const timeChanges = [changePlan.editedChange, ...changePlan.laterShotChanges]

    const changedEntries = applyTimeChanges(entries, timeChanges)
    const undoChanges = buildUndoChanges(entries, timeChanges)
    const restoredEntries = applyTimeChanges(changedEntries, undoChanges)

    expect(restoredEntries).toEqual(entries)
    expect(undoChanges.map((change) => change.timeline_entry_id)).toEqual(["first", "second", "third"])
  })

  it("skips a block that is no longer in the schedule", () => {
    const entries = [buildEntry({ id: "first", start: 1000, end: 1030 })]
    const undoChanges = buildUndoChanges(entries, [
      {
        timeline_entry_id: "gone",
        start_minute_of_shoot_day: 0,
        end_minute_of_shoot_day: 5,
      },
    ])

    expect(undoChanges).toEqual([])
  })
})
