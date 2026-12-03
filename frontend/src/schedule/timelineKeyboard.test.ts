import { describe, expect, it } from "vitest"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { keyboardEditOf } from "./timelineKeyboard.ts"

// A travel block, which moves in 5-minute steps like every block that is not a shot.
function buildActivityEntry(overrides: Partial<TimelineEntry>): TimelineEntry {
  return {
    timeline_entry_id: "entry-1",
    plan_id: "plan-1",
    start_minute_of_shoot_day: 1020,
    end_minute_of_shoot_day: 1050,
    title: "Travel",
    entry_kind: "travel",
    shot_id: null,
    shot_setup_id: null,
    is_locked: false,
    timeline_status: "accepted",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

function buildShotEntry(overrides: Partial<TimelineEntry>): TimelineEntry {
  return buildActivityEntry({ title: null, entry_kind: "shot", shot_id: "shot-1", ...overrides })
}

function pressKey(key: string, shiftKey: boolean, entry: TimelineEntry, isEndSetByShots = false) {
  return keyboardEditOf({ key, shiftKey, entry, isEndSetByShots })
}

describe("keyboardEditOf", () => {
  it("moves the block 5 minutes with the arrow keys and keeps its length", () => {
    const entry = buildActivityEntry({})

    expect(pressKey("ArrowRight", false, entry)).toEqual({
      timelineEntryId: "entry-1",
      startMinute: 1025,
      endMinute: 1055,
    })
    expect(pressKey("ArrowLeft", false, entry)).toMatchObject({ startMinute: 1015, endMinute: 1045 })
  })

  it("moves only the end when Shift is held", () => {
    const entry = buildActivityEntry({})

    expect(pressKey("ArrowRight", true, entry)).toMatchObject({ startMinute: 1020, endMinute: 1055 })
    expect(pressKey("ArrowLeft", true, entry)).toMatchObject({ startMinute: 1020, endMinute: 1045 })
  })

  it("never shortens a block below one 5-minute step", () => {
    const entry = buildActivityEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1025 })

    expect(pressKey("ArrowLeft", true, entry)).toBeNull()
  })

  it("keeps a block inside the schedule", () => {
    const blockAtStart = buildActivityEntry({ start_minute_of_shoot_day: 0, end_minute_of_shoot_day: 30 })
    const blockAtEnd = buildActivityEntry({ start_minute_of_shoot_day: 2850, end_minute_of_shoot_day: 2880 })

    expect(pressKey("ArrowLeft", false, blockAtStart)).toBeNull()
    expect(pressKey("ArrowRight", false, blockAtEnd)).toBeNull()
    expect(pressKey("ArrowRight", true, blockAtEnd)).toBeNull()
  })

  it("ignores every key that is not Left or Right", () => {
    expect(pressKey("Enter", false, buildActivityEntry({}))).toBeNull()
    expect(pressKey("ArrowUp", false, buildActivityEntry({}))).toBeNull()
  })

  it("moves a shot one minute at a time", () => {
    const entry = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1025 })

    expect(pressKey("ArrowRight", false, entry)).toMatchObject({ startMinute: 1021, endMinute: 1026 })
    expect(pressKey("ArrowLeft", false, entry)).toMatchObject({ startMinute: 1019, endMinute: 1024 })
  })

  it("lengthens a shot one minute up to 10 minutes, then 5 minutes at a time", () => {
    const fiveMinuteShot = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1025 })
    const tenMinuteShot = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1030 })

    expect(pressKey("ArrowRight", true, fiveMinuteShot)).toMatchObject({ endMinute: 1026 })
    expect(pressKey("ArrowRight", true, tenMinuteShot)).toMatchObject({ endMinute: 1035 })
  })

  it("shortens a shot down one minute at a time and never below one minute", () => {
    const fifteenMinuteShot = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1035 })
    const tenMinuteShot = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1030 })
    const oneMinuteShot = buildShotEntry({ start_minute_of_shoot_day: 1020, end_minute_of_shoot_day: 1021 })

    expect(pressKey("ArrowLeft", true, fifteenMinuteShot)).toMatchObject({ endMinute: 1030 })
    expect(pressKey("ArrowLeft", true, tenMinuteShot)).toMatchObject({ endMinute: 1029 })
    expect(pressKey("ArrowLeft", true, oneMinuteShot)).toBeNull()
  })

  it("does not resize a setup block whose end is set by its shots, but still moves it", () => {
    const setupEntry = buildActivityEntry({ title: null, entry_kind: "shot_setup", shot_setup_id: "setup-1" })

    expect(pressKey("ArrowRight", true, setupEntry, true)).toBeNull()
    expect(pressKey("ArrowRight", false, setupEntry, true)).toMatchObject({ startMinute: 1025, endMinute: 1055 })
  })
})
