import { describe, expect, it } from "vitest"
import type { Shot, ShotLocation, ShotSetup } from "../api/shotTypes.ts"
import type { TimelineEntry, TimelineEntryKind, TimelineStatus } from "../api/timelineTypes.ts"
import {
  NO_LOCATION_ROW_KEY,
  PRODUCTION_ROW_KEY,
  buildRowKeyOfBlock,
  buildScheduleRows,
} from "./scheduleRows.ts"

function buildLocation(shotLocationId: string, sequence: number): ShotLocation {
  return {
    shot_location_id: shotLocationId,
    plan_id: "plan-1",
    sequence,
    location_name: `Name of ${shotLocationId}`,
    created_at: "2026-11-11T00:00:00Z",
  }
}

function buildSetup(shotSetupId: string, shotLocationId: string | null): ShotSetup {
  return {
    shot_setup_id: shotSetupId,
    plan_id: "plan-1",
    shot_location_id: shotLocationId,
    sequence: 1,
    setup_name: shotSetupId,
    created_at: "2026-11-11T00:00:00Z",
  }
}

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
    created_at: "2026-11-11T00:00:00Z",
    reference_image_url: null,
  }
}

function buildEntry({
  id,
  kind,
  shotId = null,
  shotSetupId = null,
  status = "accepted",
}: {
  id: string
  kind: TimelineEntryKind
  shotId?: string | null
  shotSetupId?: string | null
  status?: TimelineStatus
}): TimelineEntry {
  return {
    timeline_entry_id: id,
    plan_id: "plan-1",
    start_minute_of_shoot_day: 600,
    end_minute_of_shoot_day: 660,
    title: kind === "shot" || kind === "shot_setup" ? null : id,
    entry_kind: kind,
    shot_id: shotId,
    shot_setup_id: shotSetupId,
    is_locked: false,
    timeline_status: status,
    created_at: "2026-11-11T00:00:00Z",
  }
}

// Two locations, one setup in each, one setup with no location, and a shot in
// each of them. "shot-loose" is in no setup.
const rooftop = buildLocation("location-rooftop", 1)
const studio = buildLocation("location-studio", 2)
const locations = [rooftop, studio]
const setups = [
  buildSetup("setup-roof", "location-rooftop"),
  buildSetup("setup-studio", "location-studio"),
  buildSetup("setup-nowhere", null),
  buildSetup("setup-stale", "location-deleted"),
]
const shots = [
  buildShot("shot-roof", "setup-roof"),
  buildShot("shot-studio", "setup-studio"),
  buildShot("shot-nowhere", "setup-nowhere"),
  buildShot("shot-loose", null),
]
const rowKeyOfBlock = buildRowKeyOfBlock({ locations, setups, shots })

describe("buildRowKeyOfBlock", () => {
  it("puts a setup block in the row of its setup's location", () => {
    expect(rowKeyOfBlock({ entry_kind: "shot_setup", shot_setup_id: "setup-roof" })).toBe("location-rooftop")
    expect(rowKeyOfBlock({ entry_kind: "shot_setup", shot_setup_id: "setup-studio" })).toBe("location-studio")
  })

  it("puts a shot block in the row of the location of its shot's setup", () => {
    expect(rowKeyOfBlock({ entry_kind: "shot", shot_id: "shot-roof" })).toBe("location-rooftop")
    expect(rowKeyOfBlock({ entry_kind: "shot", shot_id: "shot-studio" })).toBe("location-studio")
  })

  it("puts a setup with no location, and its shots, in the No location row", () => {
    expect(rowKeyOfBlock({ entry_kind: "shot_setup", shot_setup_id: "setup-nowhere" })).toBe(NO_LOCATION_ROW_KEY)
    expect(rowKeyOfBlock({ entry_kind: "shot", shot_id: "shot-nowhere" })).toBe(NO_LOCATION_ROW_KEY)
  })

  it("puts a shot that is in no setup in the No location row", () => {
    expect(rowKeyOfBlock({ entry_kind: "shot", shot_id: "shot-loose" })).toBe(NO_LOCATION_ROW_KEY)
  })

  it("puts a shot, a setup, or a location that is not on the shot list in the No location row", () => {
    expect(rowKeyOfBlock({ entry_kind: "shot", shot_id: "shot-removed" })).toBe(NO_LOCATION_ROW_KEY)
    expect(rowKeyOfBlock({ entry_kind: "shot_setup", shot_setup_id: "setup-removed" })).toBe(NO_LOCATION_ROW_KEY)
    expect(rowKeyOfBlock({ entry_kind: "shot_setup", shot_setup_id: "setup-stale" })).toBe(NO_LOCATION_ROW_KEY)
  })

  it("puts every activity in the Production row", () => {
    for (const activityKind of ["arrive", "lighting_setup", "travel", "break", "packup", "other"] as const) {
      expect(rowKeyOfBlock({ entry_kind: activityKind })).toBe(PRODUCTION_ROW_KEY)
    }
  })

  it("moves a block to another row when its setup is moved to another location", () => {
    const movedSetups = [buildSetup("setup-roof", "location-studio")]
    const rowKeyAfterMove = buildRowKeyOfBlock({ locations, setups: movedSetups, shots })

    expect(rowKeyAfterMove({ entry_kind: "shot_setup", shot_setup_id: "setup-roof" })).toBe("location-studio")
    expect(rowKeyAfterMove({ entry_kind: "shot", shot_id: "shot-roof" })).toBe("location-studio")
  })
})

describe("buildScheduleRows", () => {
  function rowKeysOf(entries: TimelineEntry[], locationsOfPlan: ShotLocation[] = locations): string[] {
    return buildScheduleRows({ locations: locationsOfPlan, entries, rowKeyOfBlock }).map((row) => row.rowKey)
  }

  it("shows every location in sequence order, even with no block", () => {
    expect(rowKeysOf([], [studio, rooftop])).toEqual(["location-rooftop", "location-studio"])
  })

  it("names each location row after the location", () => {
    const rows = buildScheduleRows({ locations, entries: [], rowKeyOfBlock })

    expect(rows.map((row) => row.rowName)).toEqual(["Name of location-rooftop", "Name of location-studio"])
  })

  it("adds No location after the locations only when a block is in it", () => {
    const looseShot = buildEntry({ id: "loose", kind: "shot", shotId: "shot-loose" })

    expect(rowKeysOf([looseShot])).toEqual(["location-rooftop", "location-studio", NO_LOCATION_ROW_KEY])
    expect(rowKeysOf([])).not.toContain(NO_LOCATION_ROW_KEY)
  })

  it("adds Production last only when an activity is on the schedule", () => {
    const loosePicture = buildEntry({ id: "loose", kind: "shot", shotId: "shot-loose" })
    const travel = buildEntry({ id: "travel", kind: "travel" })

    expect(rowKeysOf([travel, loosePicture])).toEqual([
      "location-rooftop",
      "location-studio",
      NO_LOCATION_ROW_KEY,
      PRODUCTION_ROW_KEY,
    ])
    expect(rowKeysOf([loosePicture])).not.toContain(PRODUCTION_ROW_KEY)
  })

  it("shows Production alone when there are no locations and no blocks, so there is a row to drop on", () => {
    expect(rowKeysOf([], [])).toEqual([PRODUCTION_ROW_KEY])
  })

  it("shows No location alone, without Production, when only a loose shot is scheduled and there are no locations", () => {
    const looseShot = buildEntry({ id: "loose", kind: "shot", shotId: "shot-loose" })

    expect(rowKeysOf([looseShot], [])).toEqual([NO_LOCATION_ROW_KEY])
  })

  it("does not show a row for a removed block, but does for a suggested one", () => {
    const removedTravel = buildEntry({ id: "removed", kind: "travel", status: "removed" })
    const suggestedLooseShot = buildEntry({ id: "suggested", kind: "shot", shotId: "shot-loose", status: "suggested" })

    expect(rowKeysOf([removedTravel])).toEqual(["location-rooftop", "location-studio"])
    expect(rowKeysOf([suggestedLooseShot])).toContain(NO_LOCATION_ROW_KEY)
  })

  it("shows the row of a palette item that is being dragged, before it has a block", () => {
    const rows = buildScheduleRows({
      locations,
      entries: [],
      rowKeyOfBlock,
      draggedBlock: { entry_kind: "shot_setup", shot_setup_id: "setup-nowhere" },
    })

    expect(rows.map((row) => row.rowKey)).toEqual(["location-rooftop", "location-studio", NO_LOCATION_ROW_KEY])
  })
})
