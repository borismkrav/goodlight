import { describe, expect, it } from "vitest"
import type { Shot, ShotList } from "../api/shotTypes.ts"
import { shotListWithCaptureStatus, shotListWithFailedCaptureStatusUndone } from "./shotCaptureChange.ts"

function shotWithStatus(shotId: string, captureStatus: Shot["capture_status"]): Shot {
  return { shot_id: shotId, capture_status: captureStatus } as unknown as Shot
}

function shotListOf(...shots: Shot[]): ShotList {
  return { locations: [], setups: [], shots }
}

function captureStatusesOf(shotList: ShotList | null): string[] {
  return (shotList?.shots ?? []).map((shot) => shot.capture_status)
}

describe("shotListWithCaptureStatus", () => {
  it("changes only the named shot", () => {
    const shotList = shotListOf(shotWithStatus("a", "planned"), shotWithStatus("b", "planned"))
    const changed = shotListWithCaptureStatus({ shotList, shotId: "b", captureStatus: "captured" })
    expect(captureStatusesOf(changed)).toEqual(["planned", "captured"])
  })

  it("leaves a list that has not loaded as it is", () => {
    expect(shotListWithCaptureStatus({ shotList: null, shotId: "a", captureStatus: "captured" })).toBeNull()
  })
})

describe("shotListWithFailedCaptureStatusUndone", () => {
  it("puts the shot back to its earlier status, so the screen matches the server again", () => {
    const serverList = shotListOf(shotWithStatus("a", "planned"), shotWithStatus("b", "planned"))
    // The person ticks shot b while offline: the screen shows it as captured.
    const screenList = shotListWithCaptureStatus({ shotList: serverList, shotId: "b", captureStatus: "captured" })
    expect(captureStatusesOf(screenList)).not.toEqual(captureStatusesOf(serverList))
    // The request failed, so the tick is undone and the screen agrees with the server.
    const undone = shotListWithFailedCaptureStatusUndone({
      shotList: screenList,
      shotId: "b",
      attemptedStatus: "captured",
      previousStatus: "planned",
    })
    expect(captureStatusesOf(undone)).toEqual(captureStatusesOf(serverList))
  })

  it("undoes six failed ticks in a row, so the progress count returns to the server's", () => {
    const shotIds = ["s1", "s2", "s3", "s4", "s5", "s6"]
    const serverList = shotListOf(...shotIds.map((shotId) => shotWithStatus(shotId, "planned")))
    let screenList: ShotList | null = serverList
    for (const shotId of shotIds) {
      screenList = shotListWithCaptureStatus({ shotList: screenList, shotId, captureStatus: "captured" })
    }
    expect(captureStatusesOf(screenList).filter((status) => status === "captured")).toHaveLength(6)
    for (const shotId of shotIds) {
      screenList = shotListWithFailedCaptureStatusUndone({
        shotList: screenList,
        shotId,
        attemptedStatus: "captured",
        previousStatus: "planned",
      })
    }
    expect(captureStatusesOf(screenList).filter((status) => status === "captured")).toHaveLength(0)
  })

  it("keeps a newer pick the person made while the failed request was running", () => {
    const shotList = shotListOf(shotWithStatus("a", "skipped"))
    const undone = shotListWithFailedCaptureStatusUndone({
      shotList,
      shotId: "a",
      attemptedStatus: "captured",
      previousStatus: "planned",
    })
    expect(captureStatusesOf(undone)).toEqual(["skipped"])
  })

  it("ignores a shot that is no longer in the list", () => {
    const shotList = shotListOf(shotWithStatus("a", "captured"))
    const undone = shotListWithFailedCaptureStatusUndone({
      shotList,
      shotId: "gone",
      attemptedStatus: "captured",
      previousStatus: "planned",
    })
    expect(undone).toBe(shotList)
  })
})
