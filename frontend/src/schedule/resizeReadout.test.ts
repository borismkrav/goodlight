import { describe, expect, it } from "vitest"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { buildResizeReadout, formatDurationWithChange } from "./resizeReadout.ts"

function buildEntry(id: string, kind: "shot" | "shot_setup", start: number, end: number): TimelineEntry {
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: start,
    end_minute_of_shoot_day: end,
    title: null,
    entry_kind: kind,
    shot_id: kind === "shot" ? `shot-${id}` : null,
    shot_setup_id: kind === "shot_setup" ? `setup-${id}` : null,
    is_locked: false,
    timeline_status: "accepted",
    created_at: "2026-10-21T00:00:00Z",
  }
}

const shotSetupIdByShotId = new Map<string, string | null>([
  ["shot-a", "setup-s"],
  ["shot-loose", null],
])
const setupNameById = new Map([["setup-s", "Setup A"]])
const savedEntries = [
  buildEntry("s", "shot_setup", 600, 610),
  buildEntry("a", "shot", 600, 605),
  buildEntry("loose", "shot", 700, 705),
]

describe("formatDurationWithChange", () => {
  it("shows the length alone when nothing changed", () => {
    expect(formatDurationWithChange(8, 0)).toBe("8 min")
  })

  it("shows a signed change", () => {
    expect(formatDurationWithChange(8, 3)).toBe("8 min (+3 min)")
    expect(formatDurationWithChange(62, -3)).toBe("1 h 2 min (−3 min)")
  })
})

describe("buildResizeReadout", () => {
  it("reports the shot and the setup total it belongs to", () => {
    const drawnEntries = [
      buildEntry("s", "shot_setup", 600, 613),
      buildEntry("a", "shot", 600, 608),
      buildEntry("loose", "shot", 700, 705),
    ]
    expect(
      buildResizeReadout({ draggedEntryId: "a", drawnEntries, savedEntries, shotSetupIdByShotId, setupNameById }),
    ).toEqual({ draggedBlockText: "8 min (+3 min)", setupEntryId: "s", setupText: "Setup A · 13 min (+3 min)" })
  })

  it("has no setup text for a shot in no setup", () => {
    expect(
      buildResizeReadout({
        draggedEntryId: "loose",
        drawnEntries: savedEntries,
        savedEntries,
        shotSetupIdByShotId,
        setupNameById,
      }),
    ).toEqual({ draggedBlockText: "5 min", setupEntryId: null, setupText: null })
  })

  it("reports a dragged setup's own new total and no setup text", () => {
    const drawnEntries = [
      buildEntry("s", "shot_setup", 600, 607),
      buildEntry("a", "shot", 600, 603),
      buildEntry("loose", "shot", 700, 705),
    ]
    expect(
      buildResizeReadout({ draggedEntryId: "s", drawnEntries, savedEntries, shotSetupIdByShotId, setupNameById }),
    ).toEqual({ draggedBlockText: "7 min (−3 min)", setupEntryId: null, setupText: null })
  })

  it("returns null for a block that is neither a shot nor a setup", () => {
    const activity: TimelineEntry = { ...buildEntry("travel", "shot", 500, 530), entry_kind: "travel", shot_id: null }
    const entriesWithActivity = [...savedEntries, activity]
    expect(
      buildResizeReadout({
        draggedEntryId: "travel",
        drawnEntries: entriesWithActivity,
        savedEntries: entriesWithActivity,
        shotSetupIdByShotId,
        setupNameById,
      }),
    ).toBeNull()
  })
})
