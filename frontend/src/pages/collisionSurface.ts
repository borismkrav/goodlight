// A rectangle in viewport pixels, the same shape as `DOMRect`, so
// `element.getBoundingClientRect()` can be passed wherever a `SurfaceRect` is
// expected.
export type SurfaceRect = {
  left: number
  top: number
  right: number
  bottom: number
}

// How far to move a box so it no longer overlaps a surface. At most one of the
// two values is not zero, because a box leaves a surface through one side. The
// sign is the direction of the move, so a negative `pushX` moves it left.
export type SurfacePush = {
  pushX: number
  pushY: number
}

type MovingBody = {
  velocityX: number
  velocityY: number
}

type FindBoundsOfRotatedBoxOptions = {
  leftPx: number
  topPx: number
  widthPx: number
  heightPx: number
  rotationDegrees: number
}

// Finds the smallest upright rectangle that contains a rectangle turned around
// its own center. A card that spins after "Disperse" can be tilted far enough
// that its corners reach past its unrotated box, so checking the unrotated box
// would let a corner cut into the surface.
export function findBoundsOfRotatedBox({
  leftPx,
  topPx,
  widthPx,
  heightPx,
  rotationDegrees,
}: FindBoundsOfRotatedBoxOptions): SurfaceRect {
  const rotationRadians = (rotationDegrees * Math.PI) / 180
  const cosine = Math.abs(Math.cos(rotationRadians))
  const sine = Math.abs(Math.sin(rotationRadians))
  const halfBoundsWidthPx = (widthPx * cosine + heightPx * sine) / 2
  const halfBoundsHeightPx = (widthPx * sine + heightPx * cosine) / 2
  const centerX = leftPx + widthPx / 2
  const centerY = topPx + heightPx / 2
  return {
    left: centerX - halfBoundsWidthPx,
    top: centerY - halfBoundsHeightPx,
    right: centerX + halfBoundsWidthPx,
    bottom: centerY + halfBoundsHeightPx,
  }
}

type FindPushOutOfSurfaceOptions = {
  box: SurfaceRect
  surface: SurfaceRect
}

// Finds the shortest move that takes `box` out of `surface`, or null when they
// do not overlap. The shortest move is the side the box has sunk into the least,
// because that is the side it most likely came in through. Without this a card
// that touches the top edge of the surface would be thrown out through the
// bottom edge.
export function findPushOutOfSurface({ box, surface }: FindPushOutOfSurfaceOptions): SurfacePush | null {
  const sinkIntoLeftSidePx = box.right - surface.left
  const sinkIntoRightSidePx = surface.right - box.left
  const sinkIntoTopSidePx = box.bottom - surface.top
  const sinkIntoBottomSidePx = surface.bottom - box.top
  const isOverlapping =
    sinkIntoLeftSidePx > 0 && sinkIntoRightSidePx > 0 && sinkIntoTopSidePx > 0 && sinkIntoBottomSidePx > 0
  if (!isOverlapping) {
    return null
  }

  const shallowestSinkPx = Math.min(
    sinkIntoLeftSidePx,
    sinkIntoRightSidePx,
    sinkIntoTopSidePx,
    sinkIntoBottomSidePx,
  )
  if (shallowestSinkPx === sinkIntoLeftSidePx) {
    return { pushX: -sinkIntoLeftSidePx, pushY: 0 }
  }
  if (shallowestSinkPx === sinkIntoRightSidePx) {
    return { pushX: sinkIntoRightSidePx, pushY: 0 }
  }
  if (shallowestSinkPx === sinkIntoTopSidePx) {
    return { pushX: 0, pushY: -sinkIntoTopSidePx }
  }
  return { pushX: 0, pushY: sinkIntoBottomSidePx }
}

type BounceOffSurfaceOptions = {
  body: MovingBody
  push: SurfacePush
  bounciness: number
}

// Reverses and weakens the part of a body's velocity that points into the
// surface. A body already moving away from the surface keeps its speed, so a
// particle that was pushed out of the surface's edge is not slowed twice.
export function bounceOffSurface({ body, push, bounciness }: BounceOffSurfaceOptions) {
  const isMovingIntoSurfaceAlongX = push.pushX * body.velocityX < 0
  const isMovingIntoSurfaceAlongY = push.pushY * body.velocityY < 0
  if (isMovingIntoSurfaceAlongX) {
    body.velocityX *= -bounciness
  }
  if (isMovingIntoSurfaceAlongY) {
    body.velocityY *= -bounciness
  }
}
