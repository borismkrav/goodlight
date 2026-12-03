import { describe, expect, it } from "vitest"
import type { TimelineEntry, TimelineEntryKind } from "../api/timelineTypes.ts"
import { planLinkedResize } from "./linkedResize.ts"
import type { RowKeyOfEntry } from "./scheduleRows.ts"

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
  status?: TimelineEntry["timeline_status"]
}): TimelineEntry {
  rowKeyByEntryId.set(id, row)
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: start,
    end_minute_of_shoot_day: end,
    title: kind === "shot" || kind === "shot_setup" ? null : id,
    entry_kind: kind,
    shot_id: kind === "shot" ? `shot-${id}` : null,
    shot_setup_id: kind === "shot_setup" ? `setup-${id}` : null,
    is_locked: isLocked,
    timeline_status: status,
    created_at: "2026-10-21T00:00:00Z",
  }
}

function planEnd(entries: TimelineEntry[], id: string, endMinute: number) {
  const storedEntry = entries.find((entry) => entry.timeline_entry_id === id)!
  return planLinkedResize({
    entries,
    editedBlock: {
      timelineEntryId: id,
      startMinute: storedEntry.start_minute_of_shoot_day,
      endMinute,
    },
    linkedEdge: "end",
    rowKeyOfEntry,
  })
}

function planStart(entries: TimelineEntry[], id: string, startMinute: number) {
  const storedEntry = entries.find((entry) => entry.timeline_entry_id === id)!
  return planLinkedResize({
    entries,
    editedBlock: {
      timelineEntryId: id,
      startMinute,
      endMinute: storedEntry.end_minute_of_shoot_day,
    },
    linkedEdge: "start",
    rowKeyOfEntry,
  })
}

describe("planLinkedResize: the end edge", () => {
  const entries = [
    buildEntry({ id: "left", start: 1000, end: 1010 }),
    buildEntry({ id: "right", start: 1010, end: 1030 }),
    buildEntry({ id: "farther", start: 1030, end: 1040 }),
  ]

  it("makes the shot on the right start later when the end edge is stretched", () => {
    const plan = planEnd(entries, "left", 1015)

    expect(plan?.editedChange).toMatchObject({ timeline_entry_id: "left", start_minute_of_shoot_day: 1000, end_minute_of_shoot_day: 1015 })
    expect(plan?.neighborChange).toMatchObject({ timeline_entry_id: "right", start_minute_of_shoot_day: 1015, end_minute_of_shoot_day: 1030 })
  })

  it("makes the shot on the right start earlier when the end edge is shortened", () => {
    const plan = planEnd(entries, "left", 1005)

    expect(plan?.editedChange).toMatchObject({ start_minute_of_shoot_day: 1000, end_minute_of_shoot_day: 1005 })
    expect(plan?.neighborChange).toMatchObject({ start_minute_of_shoot_day: 1005, end_minute_of_shoot_day: 1030 })
  })

  it("stops the border when the neighbor is down to one minute", () => {
    const plan = planEnd(entries, "left", 1100)

    expect(plan?.editedChange.end_minute_of_shoot_day).toBe(1029)
    expect(plan?.neighborChange).toMatchObject({ start_minute_of_shoot_day: 1029, end_minute_of_shoot_day: 1030 })
  })
})

describe("planLinkedResize: the start edge", () => {
  const entries = [
    buildEntry({ id: "left", start: 1000, end: 1020 }),
    buildEntry({ id: "right", start: 1020, end: 1030 }),
  ]

  it("makes the shot on the left end earlier when the start edge moves earlier", () => {
    const plan = planStart(entries, "right", 1015)

    expect(plan?.editedChange).toMatchObject({ timeline_entry_id: "right", start_minute_of_shoot_day: 1015, end_minute_of_shoot_day: 1030 })
    expect(plan?.neighborChange).toMatchObject({ timeline_entry_id: "left", start_minute_of_shoot_day: 1000, end_minute_of_shoot_day: 1015 })
  })

  it("makes the shot on the left end later when the start edge moves later", () => {
    const plan = planStart(entries, "right", 1025)

    expect(plan?.neighborChange).toMatchObject({ start_minute_of_shoot_day: 1000, end_minute_of_shoot_day: 1025 })
  })

  it("stops the border when the neighbor is down to one minute", () => {
    const plan = planStart(entries, "right", 900)

    expect(plan?.editedChange.start_minute_of_shoot_day).toBe(1001)
    expect(plan?.neighborChange).toMatchObject({ start_minute_of_shoot_day: 1000, end_minute_of_shoot_day: 1001 })
  })
})

describe("planLinkedResize: when there is nothing to link", () => {
  it("returns null when the shots do not touch", () => {
    const entries = [
      buildEntry({ id: "left", start: 1000, end: 1010 }),
      buildEntry({ id: "right", start: 1015, end: 1030 }),
    ]

    expect(planEnd(entries, "left", 1012)).toBeNull()
  })

  it("returns null when the touching shot is locked", () => {
    const entries = [
      buildEntry({ id: "left", start: 1000, end: 1010 }),
      buildEntry({ id: "right", start: 1010, end: 1030, isLocked: true }),
    ]

    expect(planEnd(entries, "left", 1015)).toBeNull()
  })

  it("returns null when the touching block is an activity", () => {
    const entries = [
      buildEntry({ id: "left", start: 1000, end: 1010 }),
      buildEntry({ id: "break", start: 1010, end: 1030, kind: "break" }),
    ]

    expect(planEnd(entries, "left", 1015)).toBeNull()
  })

  it("returns null when the touching shot is in another row or off the schedule", () => {
    const entries = [
      buildEntry({ id: "left", start: 1000, end: 1010 }),
      buildEntry({ id: "other-row", row: "row-b", start: 1010, end: 1030 }),
      buildEntry({ id: "removed", start: 1010, end: 1030, status: "removed" }),
    ]

    expect(planEnd(entries, "left", 1015)).toBeNull()
  })

  it("returns null for a block that is not a shot", () => {
    const entries = [
      buildEntry({ id: "setup", start: 1000, end: 1010, kind: "shot_setup" }),
      buildEntry({ id: "right", start: 1010, end: 1030 }),
    ]

    expect(planEnd(entries, "setup", 1015)).toBeNull()
  })
})
