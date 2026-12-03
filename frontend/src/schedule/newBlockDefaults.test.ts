import { describe, expect, it } from "vitest"
import type { Shot } from "../api/shotTypes.ts"
import { defaultDurationOfSetupBlock } from "./newBlockDefaults.ts"

function buildShot(shotId: string): Shot {
  return {
    shot_id: shotId,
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
    created_at: "2026-10-21T00:00:00Z",
    reference_image_url: null,
  }
}


describe("defaultDurationOfSetupBlock", () => {
  it("is 5 minutes for each shot of the setup", () => {
    expect(defaultDurationOfSetupBlock([buildShot("a"), buildShot("b"), buildShot("c")])).toBe(15)
  })

  it("is the 30 minute default when the setup has no shots", () => {
    expect(defaultDurationOfSetupBlock([])).toBe(30)
  })
})
