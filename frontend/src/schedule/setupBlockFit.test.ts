import { describe, expect, it } from "vitest"
import type { TimelineEntry, TimelineEntryKind, TimelineStatus } from "../api/timelineTypes.ts"
import { applyTimeChanges } from "./timelineRipple.ts"
import {
  completeSetupChanges,
  findShotBlocksOfSetupBlock,
  isSetupBlockWithShots,
  isShotBlockOfScheduledSetup,
  limitSetupResizeToShots,
} from "./setupBlockFit.ts"

function buildEntry({
  id,
  start,
  end,
  kind,
  status = "accepted",
}: {
  id: string
  start: number
  end: number
  kind: TimelineEntryKind
  status?: TimelineStatus
}): TimelineEntry {
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: start,
    end_minute_of_shoot_day: end,
    title: kind === "shot" || kind === "shot_setup" ? null : id,
    entry_kind: kind,
    shot_id: kind === "shot" ? `shot-${id}` : null,
    shot_setup_id: kind === "shot_setup" ? `setup-${id}` : null,
    is_locked: false,
    timeline_status: status,
    created_at: "2026-10-21T00:00:00Z",
  }
}

// Setup "s" holds shots "a", "b", "c" back to back from 600 (a 5 minutes, b 7, c 5),
// so the setup block runs 600 to 617. Shot "loose" is in no setup.
const shotSetupIdByShotId = new Map<string, string | null>([
  ["shot-a", "setup-s"],
  ["shot-b", "setup-s"],
  ["shot-c", "setup-s"],
  ["shot-loose", null],
])

function buildSchedule(): TimelineEntry[] {
  return [
    buildEntry({ id: "s", start: 600, end: 617, kind: "shot_setup" }),
    buildEntry({ id: "a", start: 600, end: 605, kind: "shot" }),
    buildEntry({ id: "b", start: 605, end: 612, kind: "shot" }),
    buildEntry({ id: "c", start: 612, end: 617, kind: "shot" }),
    buildEntry({ id: "loose", start: 700, end: 705, kind: "shot" }),
  ]
}

function entryAfter(entries: TimelineEntry[], changes: ReturnType<typeof completeSetupChanges>, id: string) {
  const changedEntry = applyTimeChanges(entries, changes).find((entry) => entry.timeline_entry_id === id)
  if (changedEntry === undefined) {
    throw new Error(`no entry ${id}`)
  }
  return changedEntry
}

describe("findShotBlocksOfSetupBlock", () => {
  it("returns the shot blocks whose shot belongs to the setup", () => {
    const entries = buildSchedule()
    const memberIds = findShotBlocksOfSetupBlock(entries[0], entries, shotSetupIdByShotId).map(
      (entry) => entry.timeline_entry_id,
    )
    expect(memberIds.sort()).toEqual(["a", "b", "c"])
  })

  it("ignores removed shot blocks and a setup block that is only suggested", () => {
    const entries = buildSchedule()
    entries[2] = { ...entries[2], timeline_status: "removed" }
    expect(findShotBlocksOfSetupBlock(entries[0], entries, shotSetupIdByShotId)).toHaveLength(2)
    const suggestedSetup = { ...entries[0], timeline_status: "suggested" as const }
    expect(findShotBlocksOfSetupBlock(suggestedSetup, entries, shotSetupIdByShotId)).toEqual([])
  })
})

describe("isSetupBlockWithShots and isShotBlockOfScheduledSetup", () => {
  it("say which blocks the setup rule applies to", () => {
    const entries = buildSchedule()
    expect(isSetupBlockWithShots(entries[0], entries, shotSetupIdByShotId)).toBe(true)
    expect(isSetupBlockWithShots(entries[1], entries, shotSetupIdByShotId)).toBe(false)
    expect(isShotBlockOfScheduledSetup(entries[1], entries, shotSetupIdByShotId)).toBe(true)
    expect(isShotBlockOfScheduledSetup(entries[4], entries, shotSetupIdByShotId)).toBe(false)
  })
})

describe("completeSetupChanges", () => {
  it("moves every shot with the setup, keeping the setup's length", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "s", start_minute_of_shoot_day: 660, end_minute_of_shoot_day: 677 }],
      shotSetupIdByShotId,
    )
    expect(changes).toHaveLength(4)
    const setupAfter = entryAfter(entries, changes, "s")
    expect([setupAfter.start_minute_of_shoot_day, setupAfter.end_minute_of_shoot_day]).toEqual([660, 677])
    const lastShotAfter = entryAfter(entries, changes, "c")
    expect([lastShotAfter.start_minute_of_shoot_day, lastShotAfter.end_minute_of_shoot_day]).toEqual([672, 677])
  })

  it("stretches the setup when the last shot is made longer", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "c", start_minute_of_shoot_day: 612, end_minute_of_shoot_day: 627 }],
      shotSetupIdByShotId,
    )
    const setupAfter = entryAfter(entries, changes, "s")
    expect([setupAfter.start_minute_of_shoot_day, setupAfter.end_minute_of_shoot_day]).toEqual([600, 627])
  })

  it("shrinks the setup when the last shot is made shorter", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "c", start_minute_of_shoot_day: 612, end_minute_of_shoot_day: 614 }],
      shotSetupIdByShotId,
    )
    expect(entryAfter(entries, changes, "s").end_minute_of_shoot_day).toBe(614)
  })

  it("starts the setup earlier when a shot is dragged before it", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "a", start_minute_of_shoot_day: 590, end_minute_of_shoot_day: 595 }],
      shotSetupIdByShotId,
    )
    expect(entryAfter(entries, changes, "s").start_minute_of_shoot_day).toBe(590)
  })

  it("leaves a shot that belongs to no setup alone", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "loose", start_minute_of_shoot_day: 710, end_minute_of_shoot_day: 720 }],
      shotSetupIdByShotId,
    )
    expect(changes.map((change) => change.timeline_entry_id)).toEqual(["loose"])
  })

  it("does not move a shot twice when a ripple already moved it with its setup", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [
        { timeline_entry_id: "s", start_minute_of_shoot_day: 620, end_minute_of_shoot_day: 637 },
        { timeline_entry_id: "a", start_minute_of_shoot_day: 620, end_minute_of_shoot_day: 625 },
      ],
      shotSetupIdByShotId,
    )
    expect(entryAfter(entries, changes, "a").start_minute_of_shoot_day).toBe(620)
    expect(entryAfter(entries, changes, "b").start_minute_of_shoot_day).toBe(625)
    expect(new Set(changes.map((change) => change.timeline_entry_id)).size).toBe(changes.length)
  })
})

describe("completeSetupChanges when the setup is resized", () => {
  function durationAfter(entries: TimelineEntry[], changes: ReturnType<typeof completeSetupChanges>, id: string) {
    const entry = entryAfter(entries, changes, id)
    return entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day
  }

  it("shares a longer end equally over the shots and keeps the setup as long as they are", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "s", start_minute_of_shoot_day: 600, end_minute_of_shoot_day: 623 }],
      shotSetupIdByShotId,
    )
    expect(["a", "b", "c"].map((id) => durationAfter(entries, changes, id))).toEqual([7, 9, 7])
    const setupAfter = entryAfter(entries, changes, "s")
    expect([setupAfter.start_minute_of_shoot_day, setupAfter.end_minute_of_shoot_day]).toEqual([600, 623])
    expect(entryAfter(entries, changes, "loose").start_minute_of_shoot_day).toBe(700)
  })

  it("shares an earlier start equally over the shots and keeps the end where it was", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "s", start_minute_of_shoot_day: 597, end_minute_of_shoot_day: 617 }],
      shotSetupIdByShotId,
    )
    expect(["a", "b", "c"].map((id) => durationAfter(entries, changes, id))).toEqual([6, 8, 6])
    const setupAfter = entryAfter(entries, changes, "s")
    expect([setupAfter.start_minute_of_shoot_day, setupAfter.end_minute_of_shoot_day]).toEqual([597, 617])
  })

  it("shares a resize from the center over the shots and moves the setup's start and end together", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "s", start_minute_of_shoot_day: 597, end_minute_of_shoot_day: 620 }],
      shotSetupIdByShotId,
    )
    expect(["a", "b", "c"].map((id) => durationAfter(entries, changes, id))).toEqual([7, 9, 7])
    const setupAfter = entryAfter(entries, changes, "s")
    expect([setupAfter.start_minute_of_shoot_day, setupAfter.end_minute_of_shoot_day]).toEqual([597, 620])
  })

  it("takes the same minutes from each shot, and none from a shot that is already one minute", () => {
    const entries = [
      buildEntry({ id: "s", start: 600, end: 611, kind: "shot_setup" }),
      buildEntry({ id: "a", start: 600, end: 601, kind: "shot" }),
      buildEntry({ id: "b", start: 601, end: 606, kind: "shot" }),
      buildEntry({ id: "c", start: 606, end: 611, kind: "shot" }),
    ]
    const changes = completeSetupChanges(
      entries,
      [{ timeline_entry_id: "s", start_minute_of_shoot_day: 600, end_minute_of_shoot_day: 607 }],
      new Map([
        ["shot-a", "setup-s"],
        ["shot-b", "setup-s"],
        ["shot-c", "setup-s"],
      ]),
    )
    expect(["a", "b", "c"].map((id) => durationAfter(entries, changes, id))).toEqual([1, 3, 3])
  })

  it("does not change a shot twice when a ripple already has a change for it", () => {
    const entries = buildSchedule()
    const changes = completeSetupChanges(
      entries,
      [
        { timeline_entry_id: "s", start_minute_of_shoot_day: 600, end_minute_of_shoot_day: 623 },
        { timeline_entry_id: "a", start_minute_of_shoot_day: 600, end_minute_of_shoot_day: 610 },
      ],
      shotSetupIdByShotId,
    )
    expect(new Set(changes.map((change) => change.timeline_entry_id)).size).toBe(changes.length)
    expect(durationAfter(entries, changes, "a")).toBe(10)
  })
})

describe("limitSetupResizeToShots", () => {
  function editedSetup(startMinute: number, endMinute: number) {
    return { timelineEntryId: "s", startMinute, endMinute }
  }

  // The fixture's shots are 5, 7 and 5 minutes, so they can give up 14 of the
  // setup's 17 minutes.
  it("stops an end edge dragged in too far at the shortest length the shots allow", () => {
    expect(limitSetupResizeToShots(buildSchedule(), editedSetup(600, 601), shotSetupIdByShotId)).toEqual(
      editedSetup(600, 603),
    )
  })

  it("stops a start edge dragged in too far, keeping the end", () => {
    expect(limitSetupResizeToShots(buildSchedule(), editedSetup(616, 617), shotSetupIdByShotId)).toEqual(
      editedSetup(614, 617),
    )
  })

  it("stops a resize from the center by pulling both edges back by the same amount", () => {
    // 17 minutes long, shortest 3: room for 7 minutes off each edge.
    expect(limitSetupResizeToShots(buildSchedule(), editedSetup(608, 609), shotSetupIdByShotId)).toEqual(
      editedSetup(607, 610),
    )
  })

  it("leaves a resize the shots can absorb, a longer setup, and a move as they are", () => {
    const entries = buildSchedule()
    expect(limitSetupResizeToShots(entries, editedSetup(600, 603), shotSetupIdByShotId)).toEqual(editedSetup(600, 603))
    expect(limitSetupResizeToShots(entries, editedSetup(600, 640), shotSetupIdByShotId)).toEqual(editedSetup(600, 640))
    expect(limitSetupResizeToShots(entries, editedSetup(640, 657), shotSetupIdByShotId)).toEqual(editedSetup(640, 657))
  })

  it("leaves a block that is not a setup with shots alone", () => {
    const entries = buildSchedule()
    const shotEdit = { timelineEntryId: "a", startMinute: 600, endMinute: 601 }
    expect(limitSetupResizeToShots(entries, shotEdit, shotSetupIdByShotId)).toEqual(shotEdit)
  })
})
