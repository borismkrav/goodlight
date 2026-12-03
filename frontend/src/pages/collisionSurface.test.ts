import { describe, expect, it } from "vitest"
import { bounceOffSurface, findBoundsOfRotatedBox, findPushOutOfSurface } from "./collisionSurface.ts"

const surface = { left: 100, top: 100, right: 300, bottom: 200 }

describe("findBoundsOfRotatedBox", () => {
  it("returns the box itself when it is not rotated", () => {
    const bounds = findBoundsOfRotatedBox({ leftPx: 10, topPx: 20, widthPx: 100, heightPx: 40, rotationDegrees: 0 })
    expect(bounds).toEqual({ left: 10, top: 20, right: 110, bottom: 60 })
  })

  it("swaps width and height at a quarter turn, around the same center", () => {
    const bounds = findBoundsOfRotatedBox({ leftPx: 10, topPx: 20, widthPx: 100, heightPx: 40, rotationDegrees: 90 })
    expect(bounds.left).toBeCloseTo(40)
    expect(bounds.right).toBeCloseTo(80)
    expect(bounds.top).toBeCloseTo(-10)
    expect(bounds.bottom).toBeCloseTo(90)
  })

  it("is the same for a turn to the left and a turn to the right", () => {
    const options = { leftPx: 0, topPx: 0, widthPx: 100, heightPx: 40 }
    const turnedRight = findBoundsOfRotatedBox({ ...options, rotationDegrees: 30 })
    const turnedLeft = findBoundsOfRotatedBox({ ...options, rotationDegrees: -30 })
    expect(turnedLeft).toEqual(turnedRight)
  })
})

describe("findPushOutOfSurface", () => {
  it("returns null when the box is beside the surface", () => {
    const box = { left: 0, top: 120, right: 90, bottom: 140 }
    expect(findPushOutOfSurface({ box, surface })).toBeNull()
  })

  it("returns null when the box only touches an edge", () => {
    const box = { left: 0, top: 120, right: 100, bottom: 140 }
    expect(findPushOutOfSurface({ box, surface })).toBeNull()
  })

  it("pushes a box that sank into the left side back to the left", () => {
    const box = { left: 80, top: 120, right: 110, bottom: 140 }
    expect(findPushOutOfSurface({ box, surface })).toEqual({ pushX: -10, pushY: 0 })
  })

  it("pushes a box that sank into the right side back to the right", () => {
    const box = { left: 290, top: 120, right: 320, bottom: 140 }
    expect(findPushOutOfSurface({ box, surface })).toEqual({ pushX: 10, pushY: 0 })
  })

  it("pushes a box that sank into the top side back up", () => {
    const box = { left: 150, top: 90, right: 180, bottom: 104 }
    expect(findPushOutOfSurface({ box, surface })).toEqual({ pushX: 0, pushY: -4 })
  })

  it("pushes a box that sank into the bottom side back down", () => {
    const box = { left: 150, top: 195, right: 180, bottom: 220 }
    expect(findPushOutOfSurface({ box, surface })).toEqual({ pushX: 0, pushY: 5 })
  })
})

describe("bounceOffSurface", () => {
  it("reverses and weakens the velocity that points into the surface", () => {
    const body = { velocityX: 4, velocityY: 2 }
    bounceOffSurface({ body, push: { pushX: -3, pushY: 0 }, bounciness: 0.5 })
    expect(body).toEqual({ velocityX: -2, velocityY: 2 })
  })

  it("keeps the velocity of a body that is already moving away", () => {
    const body = { velocityX: -4, velocityY: 2 }
    bounceOffSurface({ body, push: { pushX: -3, pushY: 0 }, bounciness: 0.5 })
    expect(body).toEqual({ velocityX: -4, velocityY: 2 })
  })

  it("bounces along y when the push is vertical", () => {
    const body = { velocityX: 1, velocityY: -6 }
    bounceOffSurface({ body, push: { pushX: 0, pushY: 2 }, bounciness: 0.5 })
    expect(body).toEqual({ velocityX: 1, velocityY: 3 })
  })
})
