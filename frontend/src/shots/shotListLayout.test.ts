import { describe, expect, it } from "vitest"
import type { Shot, ShotList, ShotLocation, ShotSetup } from "../api/shotTypes.ts"
import {
  buildShotArrangement,
  buildShotListLayout,
  isArrangementDifferent,
  moveLocationToPosition,
  moveSetupToPosition,
} from "./shotListLayout.ts"

function buildLocation(shotLocationId: string, locationName: string, sequence: number): ShotLocation {
  return {
    shot_location_id: shotLocationId,
    plan_id: "plan-1",
    sequence,
    location_name: locationName,
    created_at: "2026-10-20T00:00:00Z",
  }
}

function buildSetup(shotSetupId: string, shotLocationId: string | null, sequence: number): ShotSetup {
  return {
    shot_setup_id: shotSetupId,
    plan_id: "plan-1",
    shot_location_id: shotLocationId,
    sequence,
    setup_name: `Setup ${shotSetupId}`,
    created_at: "2026-10-20T00:00:00Z",
  }
}

function buildShot(shotId: string, shotSetupId: string | null, sequence: number): Shot {
  return {
    shot_id: shotId,
    plan_id: "plan-1",
    shot_setup_id: shotSetupId,
    sequence,
    title: `Shot ${shotId}`,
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
  }
}

// Two locations: Rooftop holds setups "edge" and "deck", Harbor holds "pier". Each
// setup holds one shot, and one more shot is in no setup.
function buildTwoLocationShotList(): ShotList {
  return {
    locations: [buildLocation("rooftop", "Rooftop", 1), buildLocation("harbor", "Harbor", 2)],
    setups: [buildSetup("edge", "rooftop", 1), buildSetup("deck", "rooftop", 2), buildSetup("pier", "harbor", 1)],
    shots: [
      buildShot("edge-shot", "edge", 1),
      buildShot("deck-shot", "deck", 1),
      buildShot("pier-shot", "pier", 1),
      buildShot("loose-shot", null, 1),
    ],
  }
}

describe("buildShotListLayout", () => {
  it("draws a location with no setup as an empty run", () => {
    const shotList: ShotList = {
      locations: [buildLocation("rooftop", "Rooftop", 1)],
      setups: [],
      shots: [],
    }

    const shotListLayout = buildShotListLayout(shotList)

    expect(shotListLayout.showsLocationHeadings).toBe(true)
    expect(shotListLayout.locationRuns).toEqual([
      { shotLocationId: "rooftop", locationName: "Rooftop", locationNumber: 1, setupGroups: [] },
    ])
  })

  it("numbers the locations in list order and puts setups under their own location", () => {
    const shotList: ShotList = {
      locations: [buildLocation("rooftop", "Rooftop", 1), buildLocation("harbor", "Harbor", 2)],
      setups: [buildSetup("edge", "rooftop", 1), buildSetup("pier", "harbor", 1), buildSetup("deck", "harbor", 2)],
      shots: [],
    }

    const shotListLayout = buildShotListLayout(shotList)

    expect(shotListLayout.locationRuns.map((locationRun) => locationRun.locationNumber)).toEqual([1, 2])
    expect(
      shotListLayout.locationRuns.map((locationRun) =>
        locationRun.setupGroups.map((setupGroup) => setupGroup.setup?.shot_setup_id),
      ),
    ).toEqual([["edge"], ["pier", "deck"]])
  })

  it("letters the setups by their place in the list the API sent", () => {
    const shotList: ShotList = {
      locations: [buildLocation("rooftop", "Rooftop", 1)],
      setups: [buildSetup("edge", "rooftop", 1), buildSetup("anywhere", null, 2)],
      shots: [],
    }

    const shotListLayout = buildShotListLayout(shotList)

    const setupLetters = shotListLayout.locationRuns.flatMap((locationRun) =>
      locationRun.setupGroups.map((setupGroup) => setupGroup.setupLetter),
    )
    expect(setupLetters).toEqual(["A", "B"])
  })

  it("groups the setups with no location in a last run that has no number", () => {
    const shotList: ShotList = {
      locations: [buildLocation("rooftop", "Rooftop", 1)],
      setups: [buildSetup("edge", "rooftop", 1), buildSetup("anywhere", null, 2)],
      shots: [],
    }

    const shotListLayout = buildShotListLayout(shotList)

    const lastRun = shotListLayout.locationRuns[shotListLayout.locationRuns.length - 1]
    expect(lastRun.shotLocationId).toBeNull()
    expect(lastRun.locationNumber).toBeNull()
    expect(lastRun.setupGroups.map((setupGroup) => setupGroup.setup?.shot_setup_id)).toEqual(["anywhere"])
  })

  it("shows no location headings when the plan has no location", () => {
    const shotList: ShotList = {
      locations: [],
      setups: [buildSetup("anywhere", null, 1)],
      shots: [],
    }

    const shotListLayout = buildShotListLayout(shotList)

    expect(shotListLayout.showsLocationHeadings).toBe(false)
    expect(shotListLayout.locationRuns).toHaveLength(1)
  })
})

describe("moveSetupToPosition", () => {
  it("moves a setup into another location with its shots and renumbers both locations", () => {
    const movedList = moveSetupToPosition(buildTwoLocationShotList(), "edge", "harbor", 0)

    expect(movedList.setups.map((setup) => [setup.shot_setup_id, setup.shot_location_id, setup.sequence])).toEqual([
      ["deck", "rooftop", 1],
      ["edge", "harbor", 1],
      ["pier", "harbor", 2],
    ])
    expect(movedList.shots.map((shot) => shot.shot_id)).toEqual(["deck-shot", "edge-shot", "pier-shot", "loose-shot"])
    expect(movedList.shots.find((shot) => shot.shot_id === "edge-shot")?.shot_setup_id).toBe("edge")
  })

  it("puts a setup at the end of a location that has none yet", () => {
    const shotList = buildTwoLocationShotList()
    const emptyLocationList: ShotList = {
      ...shotList,
      locations: [...shotList.locations, buildLocation("garden", "Garden", 3)],
    }

    const movedList = moveSetupToPosition(emptyLocationList, "pier", "garden", Number.MAX_SAFE_INTEGER)

    expect(movedList.setups.find((setup) => setup.shot_setup_id === "pier")?.shot_location_id).toBe("garden")
  })

  it("reorders the setups inside one location", () => {
    const movedList = moveSetupToPosition(buildTwoLocationShotList(), "deck", "rooftop", 0)

    expect(movedList.setups.map((setup) => setup.shot_setup_id)).toEqual(["deck", "edge", "pier"])
  })

  it("takes a setup out of every location when the target location is null", () => {
    const movedList = moveSetupToPosition(buildTwoLocationShotList(), "pier", null, 0)

    expect(movedList.setups.map((setup) => [setup.shot_setup_id, setup.shot_location_id])).toEqual([
      ["edge", "rooftop"],
      ["deck", "rooftop"],
      ["pier", null],
    ])
  })
})

describe("moveLocationToPosition", () => {
  it("puts a location above another, and its setups and shots follow it", () => {
    const movedList = moveLocationToPosition(buildTwoLocationShotList(), "harbor", 0)

    expect(movedList.locations.map((location) => [location.shot_location_id, location.sequence])).toEqual([
      ["harbor", 1],
      ["rooftop", 2],
    ])
    expect(movedList.setups.map((setup) => setup.shot_setup_id)).toEqual(["pier", "edge", "deck"])
    expect(movedList.shots.map((shot) => shot.shot_id)).toEqual(["pier-shot", "edge-shot", "deck-shot", "loose-shot"])
  })
})

describe("buildShotArrangement", () => {
  it("names every location in order, then the setups with no location, with the setups under each", () => {
    const shotList = buildTwoLocationShotList()
    const listWithLooseSetup: ShotList = { ...shotList, setups: [...shotList.setups, buildSetup("anywhere", null, 1)] }

    const shotArrangement = buildShotArrangement(listWithLooseSetup)

    expect(shotArrangement.location_groups).toEqual([
      { shot_location_id: "rooftop", setup_ids: ["edge", "deck"] },
      { shot_location_id: "harbor", setup_ids: ["pier"] },
      { shot_location_id: null, setup_ids: ["anywhere"] },
    ])
  })
})

describe("isArrangementDifferent", () => {
  it("sees a setup under another location, and ignores a list that is unchanged", () => {
    const shotList = buildTwoLocationShotList()

    expect(isArrangementDifferent(shotList, buildTwoLocationShotList())).toBe(false)
    expect(isArrangementDifferent(shotList, moveSetupToPosition(shotList, "edge", "harbor", 0))).toBe(true)
    expect(isArrangementDifferent(shotList, moveLocationToPosition(shotList, "harbor", 0))).toBe(true)
  })
})
