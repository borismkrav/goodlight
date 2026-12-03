import { describe, expect, it } from "vitest"
import type { Shot } from "../api/shotTypes.ts"
import type { TimelineEntry, TimelineStatus } from "../api/timelineTypes.ts"
import { findBlockOfSetup, findOwnBlockOfShot, summarizeShotSchedule } from "./shotScheduleSummary.ts"

function buildShot(shotId: string, shotSetupId: string | null): Shot {
  return {
    shot_id: shotId,
    plan_id: "plan-1",
    shot_setup_id: shotSetupId,
    sequence: 1,
    title: shotId,
    description: null,
    shot_type: null,
    pose: null,
    lighting: null,
    plan_gear_ids: [],
    capture_status: "planned",
    captured_at: null,
    shot_status: "accepted",
    reference_image_updated_at: null,
    created_at: "2026-10-21T00:00:00Z",
    reference_image_url: null,
  }
}

function buildShotBlock(id: string, shotId: string, start: number, end: number, status: TimelineStatus = "accepted"): TimelineEntry {
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: start,
    end_minute_of_shoot_day: end,
    title: null,
    entry_kind: "shot",
    shot_id: shotId,
    shot_setup_id: null,
    is_locked: false,
    timeline_status: status,
    created_at: "2026-10-21T00:00:00Z",
  }
}

function buildSetupBlock(id: string, shotSetupId: string, start: number, end: number, status: TimelineStatus = "accepted"): TimelineEntry {
  return {
    ...buildShotBlock(id, "unused", start, end, status),
    entry_kind: "shot_setup",
    shot_id: null,
    shot_setup_id: shotSetupId,
  }
}

describe("summarizeShotSchedule", () => {
  it("shows the shot's own block, which wins over the block of its setup", () => {
    const shot = buildShot("shot-1", "setup-1")
    const entries = [buildSetupBlock("setup-block", "setup-1", 1000, 1120), buildShotBlock("own-block", "shot-1", 1010, 1040)]

    expect(summarizeShotSchedule(shot, entries)).toEqual({
      summaryKind: "own_block",
      timelineEntryId: "own-block",
      timeRangeText: "16:50–17:20",
    })
  })

  it("shows the block of the shot's setup when the shot has none of its own", () => {
    const shot = buildShot("shot-1", "setup-1")
    const entries = [buildSetupBlock("setup-block", "setup-1", 1000, 1120)]

    expect(summarizeShotSchedule(shot, entries)).toEqual({
      summaryKind: "in_scheduled_setup",
      timelineEntryId: "setup-block",
      timeRangeText: "16:40–18:40",
    })
  })

  it("says unscheduled when neither the shot nor its setup is on the schedule", () => {
    const shot = buildShot("shot-1", "setup-1")
    const entries = [buildSetupBlock("other-setup", "setup-2", 1000, 1120), buildShotBlock("other-shot", "shot-2", 1000, 1030)]

    expect(summarizeShotSchedule(shot, entries)).toEqual({ summaryKind: "unscheduled" })
  })

  it("does not look for a setup block when the shot has no setup", () => {
    const shot = buildShot("shot-1", null)
    const entries = [buildSetupBlock("setup-block", "setup-1", 1000, 1120)]

    expect(summarizeShotSchedule(shot, entries)).toEqual({ summaryKind: "unscheduled" })
  })

  it("ignores removed blocks", () => {
    const shot = buildShot("shot-1", "setup-1")
    const entries = [
      buildShotBlock("dropped-own", "shot-1", 1010, 1040, "removed"),
      buildSetupBlock("dropped-setup", "setup-1", 1000, 1120, "removed"),
    ]

    expect(summarizeShotSchedule(shot, entries)).toEqual({ summaryKind: "unscheduled" })
  })
})

describe("findOwnBlockOfShot", () => {
  it("finds the active block of the shot, and nothing for a removed or missing one", () => {
    const shot = buildShot("shot-1", null)
    const activeBlock = buildShotBlock("own-block", "shot-1", 1010, 1040)

    expect(findOwnBlockOfShot(shot, [activeBlock])).toBe(activeBlock)
    expect(findOwnBlockOfShot(shot, [buildShotBlock("dropped", "shot-1", 1010, 1040, "removed")])).toBeNull()
    expect(findOwnBlockOfShot(shot, [])).toBeNull()
  })
})

describe("findBlockOfSetup", () => {
  it("finds the active block of the setup, and nothing for a removed or missing one", () => {
    const setupBlock = buildSetupBlock("setup-block", "setup-1", 1000, 1120)

    expect(findBlockOfSetup("setup-1", [setupBlock])).toBe(setupBlock)
    expect(findBlockOfSetup("setup-1", [buildSetupBlock("dropped", "setup-1", 1000, 1120, "removed")])).toBeNull()
    expect(findBlockOfSetup("setup-2", [setupBlock])).toBeNull()
  })
})
