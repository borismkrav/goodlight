import { describe, expect, it } from "vitest"
import type { Shot, ShotSetup } from "../api/shotTypes.ts"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { buildEntryNamer, buildShotSetupIdByShotId } from "./entryNames.ts"

function buildShot(overrides: Partial<Shot>): Shot {
  return {
    shot_id: "shot-1",
    plan_id: "plan-1",
    shot_setup_id: null,
    sequence: 1,
    title: "Skyline",
    description: null,
    shot_type: null,
    pose: null,
    lighting: null,
    plan_gear_ids: [],
    capture_status: "planned",
    captured_at: null,
    shot_status: "accepted",
    reference_image_updated_at: null,
    created_at: "2026-10-20T00:00:00Z",
    reference_image_url: null,
    ...overrides,
  }
}

function buildSetup(overrides: Partial<ShotSetup>): ShotSetup {
  return {
    shot_setup_id: "setup-1",
    plan_id: "plan-1",
    shot_location_id: null,
    sequence: 1,
    setup_name: "Natural light",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

function buildEntry(overrides: Partial<TimelineEntry>): TimelineEntry {
  return {
    timeline_entry_id: "entry-1",
    plan_id: "plan-1",
    start_minute_of_shoot_day: 1020,
    end_minute_of_shoot_day: 1050,
    title: null,
    entry_kind: "other",
    shot_id: null,
    shot_setup_id: null,
    is_locked: false,
    timeline_status: "accepted",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

describe("buildEntryNamer", () => {
  const nameOfEntry = buildEntryNamer([buildShot({})], [buildSetup({})])

  it("names a shot block by the shot's current title", () => {
    expect(nameOfEntry(buildEntry({ entry_kind: "shot", shot_id: "shot-1" }))).toBe("Skyline")
  })

  it("names a setup block by the setup's name", () => {
    expect(nameOfEntry(buildEntry({ entry_kind: "shot_setup", shot_setup_id: "setup-1" }))).toBe("Natural light")
  })

  it("names an activity by its own title", () => {
    expect(nameOfEntry(buildEntry({ entry_kind: "travel", title: "Drive to the pier" }))).toBe("Drive to the pier")
  })

  it("words a block whose shot or setup left the list plainly instead of leaving it blank", () => {
    expect(nameOfEntry(buildEntry({ entry_kind: "shot", shot_id: "gone" }))).toBe(
      "a shot that is no longer on the list",
    )
    expect(nameOfEntry(buildEntry({ entry_kind: "shot_setup", shot_setup_id: "gone" }))).toBe(
      "a setup that no longer exists",
    )
  })
})

describe("buildShotSetupIdByShotId", () => {
  it("maps each shot to its creative setup, or null when it has none", () => {
    const setupIdByShotId = buildShotSetupIdByShotId([
      buildShot({ shot_id: "shot-1", shot_setup_id: "setup-1" }),
      buildShot({ shot_id: "shot-2", shot_setup_id: null }),
    ])

    expect(setupIdByShotId.get("shot-1")).toBe("setup-1")
    expect(setupIdByShotId.get("shot-2")).toBeNull()
  })
})
