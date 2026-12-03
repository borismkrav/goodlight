import { describe, expect, it } from "vitest"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import { mirrorEdgeAroundCenter, shortestSetupDurationMinutes, spreadSetupResizeOverShots } from "./setupResize.ts"

function buildBlock(id: string, kind: "shot" | "shot_setup", start: number, end: number): TimelineEntry {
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

// Shots back to back from 600, one per length in `shotDurationsMinutes`, and the
// setup block that spans them.
function buildSetupWithShots(shotDurationsMinutes: number[]) {
  let nextStartMinute = 600
  const shotBlocks = shotDurationsMinutes.map((durationMinutes, shotIndex) => {
    const shotBlock = buildBlock(`shot${shotIndex}`, "shot", nextStartMinute, nextStartMinute + durationMinutes)
    nextStartMinute += durationMinutes
    return shotBlock
  })
  const setupBlock = buildBlock("setup", "shot_setup", 600, nextStartMinute)
  return { setupBlock, shotBlocks }
}

// The length of each shot after a resize that moves the setup's end by `endChangeMinutes`.
function shotDurationsAfterEndResize(shotDurationsMinutes: number[], endChangeMinutes: number): number[] {
  const { setupBlock, shotBlocks } = buildSetupWithShots(shotDurationsMinutes)
  return spreadSetupResizeOverShots({
    storedSetupBlock: setupBlock,
    shotBlocks,
    newStartMinute: setupBlock.start_minute_of_shoot_day,
    newEndMinute: setupBlock.end_minute_of_shoot_day + endChangeMinutes,
  }).map((change) => change.end_minute_of_shoot_day - change.start_minute_of_shoot_day)
}

describe("spreadSetupResizeOverShots", () => {
  it("gives every shot an equal share when the setup gets longer", () => {
    expect(shotDurationsAfterEndResize([5, 7, 5], 6)).toEqual([7, 9, 7])
  })

  it("takes an equal share from every shot when the setup gets shorter", () => {
    expect(shotDurationsAfterEndResize([5, 7, 5], -3)).toEqual([4, 6, 4])
  })

  it("gives leftover minutes to the first shots, one each", () => {
    expect(shotDurationsAfterEndResize([5, 5, 5], 4)).toEqual([7, 6, 6])
    expect(shotDurationsAfterEndResize([5, 5, 5], -5)).toEqual([3, 3, 4])
  })

  it("leaves a shot that is already the shortest alone and shares its part among the others", () => {
    expect(shotDurationsAfterEndResize([1, 5, 5], -4)).toEqual([1, 3, 3])
    expect(shotDurationsAfterEndResize([1, 2, 9], -6)).toEqual([1, 1, 4])
  })

  it("never takes a shot under the shortest length, even when asked for more", () => {
    expect(shotDurationsAfterEndResize([2, 2, 2], -30)).toEqual([1, 1, 1])
  })

  it("lays the shots out back to back from the setup's start and keeps the gaps", () => {
    const setupBlock = buildBlock("setup", "shot_setup", 600, 620)
    const shotBlocks = [buildBlock("first", "shot", 600, 608), buildBlock("second", "shot", 612, 620)]
    const changes = spreadSetupResizeOverShots({
      storedSetupBlock: setupBlock,
      shotBlocks,
      newStartMinute: 596,
      newEndMinute: 620,
    })
    expect(changes.map((change) => [change.start_minute_of_shoot_day, change.end_minute_of_shoot_day])).toEqual([
      [596, 606],
      [610, 620],
    ])
  })

  it("orders the shots by start time whatever order they are given in", () => {
    const { setupBlock, shotBlocks } = buildSetupWithShots([5, 5])
    const changes = spreadSetupResizeOverShots({
      storedSetupBlock: setupBlock,
      shotBlocks: [...shotBlocks].reverse(),
      newStartMinute: 600,
      newEndMinute: 614,
    })
    expect(changes).toEqual([
      { timeline_entry_id: "shot0", start_minute_of_shoot_day: 600, end_minute_of_shoot_day: 607 },
      { timeline_entry_id: "shot1", start_minute_of_shoot_day: 607, end_minute_of_shoot_day: 614 },
    ])
  })
})

describe("shortestSetupDurationMinutes", () => {
  it("is the setup's length minus every minute its shots can give up", () => {
    const { setupBlock, shotBlocks } = buildSetupWithShots([5, 7, 5])
    expect(shortestSetupDurationMinutes(setupBlock, shotBlocks)).toBe(3)
  })

  it("counts a shot that is already the shortest as giving nothing", () => {
    const { setupBlock, shotBlocks } = buildSetupWithShots([1, 5])
    expect(shortestSetupDurationMinutes(setupBlock, shotBlocks)).toBe(2)
  })
})

describe("mirrorEdgeAroundCenter", () => {
  const stored = { storedStartMinute: 600, storedEndMinute: 620, shortestDurationMinutes: 5 }

  it("moves the other edge the opposite way when the end is dragged out", () => {
    expect(mirrorEdgeAroundCenter({ ...stored, edge: "end", draggedMinute: 630 })).toEqual({
      startMinute: 590,
      endMinute: 630,
    })
  })

  it("moves the other edge the opposite way when the start is dragged in", () => {
    expect(mirrorEdgeAroundCenter({ ...stored, edge: "start", draggedMinute: 604 })).toEqual({
      startMinute: 604,
      endMinute: 616,
    })
  })

  it("stops shrinking at the shortest length, one minute above it when the room is odd", () => {
    // 20 minutes long, shortest 5: room for 7 minutes off each edge, leaving 6 minutes.
    expect(mirrorEdgeAroundCenter({ ...stored, edge: "end", draggedMinute: 601 })).toEqual({
      startMinute: 607,
      endMinute: 613,
    })
  })

  it("stops growing where either side reaches the end of the schedule", () => {
    expect(
      mirrorEdgeAroundCenter({
        storedStartMinute: 4,
        storedEndMinute: 20,
        edge: "end",
        draggedMinute: 100,
        shortestDurationMinutes: 5,
      }),
    ).toEqual({ startMinute: 0, endMinute: 24 })
  })
})
