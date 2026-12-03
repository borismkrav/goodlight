import { describe, expect, it } from "vitest"
import type { ShotLocation } from "../api/shotTypes.ts"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { buildRowKeyOfBlock } from "./scheduleRows.ts"
import { buildShootPlanLocationRows } from "./shootPlanLocationRows.ts"

function buildLocation(overrides: Partial<ShotLocation>): ShotLocation {
  return {
    shot_location_id: "location-1",
    plan_id: "plan-1",
    sequence: 1,
    location_name: "Rooftop",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

// An activity in the Production row unless the test says otherwise.
function buildEntry(overrides: Partial<TimelineEntry>): TimelineEntry {
  return {
    timeline_entry_id: "entry-1",
    plan_id: "plan-1",
    start_minute_of_shoot_day: 400,
    end_minute_of_shoot_day: 420,
    title: "Arrive",
    entry_kind: "arrive",
    shot_id: null,
    shot_setup_id: null,
    is_locked: false,
    timeline_status: "accepted",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

function nameOfEntry(entry: TimelineEntry): string {
  return entry.title ?? entry.timeline_entry_id
}

const rooftop = buildLocation({ shot_location_id: "location-rooftop", location_name: "Rooftop", sequence: 1 })
const studio = buildLocation({ shot_location_id: "location-studio", location_name: "Studio", sequence: 2 })

// One setup in each location. The shots are given by the test through `shotSetupIdByShotId`.
const setups = [
  {
    shot_setup_id: "setup-roof",
    plan_id: "plan-1",
    shot_location_id: "location-rooftop",
    sequence: 1,
    setup_name: "Golden hour setup",
    created_at: "2026-10-20T00:00:00Z",
  },
  {
    shot_setup_id: "setup-studio",
    plan_id: "plan-1",
    shot_location_id: "location-studio",
    sequence: 1,
    setup_name: "Studio setup",
    created_at: "2026-10-20T00:00:00Z",
  },
]

function buildRows({
  entries,
  locations = [rooftop, studio],
  shotSetupIdByShotId = new Map<string, string | null>(),
}: {
  entries: TimelineEntry[]
  locations?: ShotLocation[]
  shotSetupIdByShotId?: Map<string, string | null>
}) {
  const shots = [...shotSetupIdByShotId].map(([shotId, shotSetupId]) => ({
    shot_id: shotId,
    shot_setup_id: shotSetupId,
  }))
  return buildShootPlanLocationRows({
    locations,
    entries,
    nameOfEntry,
    shotSetupIdByShotId,
    rowKeyOfBlock: buildRowKeyOfBlock({ locations, setups, shots }),
  })
}

describe("buildShootPlanLocationRows", () => {
  it("sorts rows by the start of their earliest block and words the time as a clock", () => {
    const locationRows = buildRows({
      entries: [
        buildEntry({
          timeline_entry_id: "entry-a",
          entry_kind: "shot_setup",
          shot_setup_id: "setup-roof",
          title: null,
          start_minute_of_shoot_day: 470,
        }),
        buildEntry({ timeline_entry_id: "entry-b", start_minute_of_shoot_day: 400 }),
      ],
    })

    expect(locationRows.map((locationRow) => [locationRow.rowName, locationRow.startClockText])).toEqual([
      ["Production", "06:40"],
      ["Rooftop", "07:50"],
    ])
  })

  it("leaves out a row with no accepted block, and ignores suggested and removed blocks", () => {
    const locationRows = buildRows({
      entries: [
        buildEntry({ timeline_entry_id: "entry-1", start_minute_of_shoot_day: 600 }),
        buildEntry({ timeline_entry_id: "entry-2", start_minute_of_shoot_day: 300, timeline_status: "removed" }),
        buildEntry({
          timeline_entry_id: "entry-3",
          entry_kind: "shot_setup",
          shot_setup_id: "setup-studio",
          timeline_status: "suggested",
        }),
      ],
    })

    expect(locationRows).toHaveLength(1)
    expect(locationRows[0].rowName).toBe("Production")
    expect(locationRows[0].startMinute).toBe(600)
  })

  it("keeps the Timeline tab's row order when two rows start at the same minute", () => {
    const locationRows = buildRows({
      locations: [studio, rooftop],
      entries: [
        buildEntry({ timeline_entry_id: "entry-studio", entry_kind: "shot_setup", shot_setup_id: "setup-studio" }),
        buildEntry({ timeline_entry_id: "entry-roof", entry_kind: "shot_setup", shot_setup_id: "setup-roof" }),
      ],
    })

    expect(locationRows.map((locationRow) => locationRow.rowName)).toEqual(["Rooftop", "Studio"])
  })

  it("names a setup block and not the shots it holds", () => {
    const locationRows = buildRows({
      entries: [
        buildEntry({
          timeline_entry_id: "entry-setup",
          entry_kind: "shot_setup",
          shot_setup_id: "setup-roof",
          title: "Golden hour setup",
          start_minute_of_shoot_day: 420,
        }),
        buildEntry({
          timeline_entry_id: "entry-shot",
          entry_kind: "shot",
          shot_id: "shot-1",
          title: "Skyline",
          start_minute_of_shoot_day: 430,
        }),
        buildEntry({
          timeline_entry_id: "entry-loose-shot",
          entry_kind: "shot",
          shot_id: "shot-2",
          title: "Loose shot",
          start_minute_of_shoot_day: 450,
        }),
      ],
      shotSetupIdByShotId: new Map([
        ["shot-1", "setup-roof"],
        ["shot-2", null],
      ]),
    })

    expect(locationRows.map((locationRow) => [locationRow.rowName, locationRow.blockNames])).toEqual([
      ["Rooftop", ["Golden hour setup"]],
      ["No location", ["Loose shot"]],
    ])
  })
})
