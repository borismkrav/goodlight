import { formatRgba, readThemeColor } from "../components/themeColor.ts"
import {
  bounceOffSurface,
  findBoundsOfRotatedBox,
  findPushOutOfSurface,
  type SurfacePush,
  type SurfaceRect,
} from "./collisionSurface.ts"

export type GravityMode = "zero-g" | "down" | "up"

export type GravityReading = {
  mode: GravityMode
  x: number
  y: number
}

type FloatingCardLayout = {
  cardId: string
  canRepeat: boolean
  xRatio: number
  xOffsetPx: number
  yRatio: number
  rotationDegrees: number
}

type FloatingCard = {
  element: HTMLElement
  x: number
  y: number
  initialX: number
  initialY: number
  velocityX: number
  velocityY: number
  rotationDegrees: number
  rotationVelocity: number
  widthPx: number
  heightPx: number
  isDragging: boolean
  dragOffsetX: number
  dragOffsetY: number
  isShown: boolean
  canRepeat: boolean
}

type DustParticle = {
  x: number
  y: number
  initialX: number
  initialY: number
  velocityX: number
  velocityY: number
  initialVelocityX: number
  initialVelocityY: number
  radiusPx: number
  color: string
}

type AntigravityFieldOptions = {
  canvas: HTMLCanvasElement
  stage: HTMLElement
  readGravity: () => GravityReading
  // The solid rectangle that dust and cards bounce off, in viewport pixels, or
  // null while there is none. It is read once per frame because the profile
  // card in the middle of the page changes size as the people load.
  readCollisionSurface: () => SurfaceRect | null
  // False draws one still frame and waits for `setEngineRunning(true)`, for a
  // person who asked for reduced motion.
  startsRunning: boolean
}

const floatingCardLayouts: FloatingCardLayout[] = [
  { cardId: "scout-light", canRepeat: false, xRatio: 0.5, xOffsetPx: -140, yRatio: 0.16, rotationDegrees: 0 },
  { cardId: "capture-perfection", canRepeat: false, xRatio: 0.5, xOffsetPx: -220, yRatio: 0.28, rotationDegrees: 0 },
  { cardId: "perez", canRepeat: true, xRatio: 0.15, xOffsetPx: 0, yRatio: 0.38, rotationDegrees: -2.5 },
  { cardId: "sun", canRepeat: true, xRatio: 0.18, xOffsetPx: 0, yRatio: 0.68, rotationDegrees: 3 },
  { cardId: "brickell", canRepeat: true, xRatio: 0.72, xOffsetPx: 0, yRatio: 0.36, rotationDegrees: 2.8 },
  { cardId: "window", canRepeat: true, xRatio: 0.74, xOffsetPx: 0, yRatio: 0.62, rotationDegrees: -1.8 },
  { cardId: "camera", canRepeat: true, xRatio: 0.25, xOffsetPx: 0, yRatio: 0.82, rotationDegrees: 1.5 },
  { cardId: "blue-hour", canRepeat: true, xRatio: 0.68, xOffsetPx: 0, yRatio: 0.8, rotationDegrees: -3 },
]

export const initialParticleCount = 900
export const maximumParticleCount = 3000
export const initialCardCount = floatingCardLayouts.length
export const maximumCardCount = initialCardCount * 2
const motionFriction = 0.985
const wallBounce = 0.68
const mouseDustRadiusPx = 140
const mouseCardRadiusPx = 180
const dustLinkRadiusPx = 72
const cardEdgePaddingPx = 12
const cardTopClearancePx = 60
const cardBottomClearancePx = 50

// The dust colors: amber, light amber, text white and muted text, each at its
// own strength. They are read from the theme when the field starts, because a
// canvas cannot use theme classes.
function readDustColors(): string[] {
  const amberColor = readThemeColor("primary-container")
  return [
    formatRgba({ color: amberColor, alpha: 0.75 }),
    formatRgba({ color: readThemeColor("primary-fixed-dim"), alpha: 0.8 }),
    formatRgba({ color: readThemeColor("on-surface"), alpha: 0.65 }),
    formatRgba({ color: readThemeColor("on-surface-variant"), alpha: 0.4 }),
    formatRgba({ color: amberColor, alpha: 0.35 }),
  ]
}

export type AntigravityField = {
  disperse: () => void
  restore: () => void
  setEngineRunning: (isRunning: boolean) => void
  setParticleCount: (requestedCount: number) => number
  setCardCount: (requestedCount: number) => number
  stop: () => void
}

function clampCount(requestedCount: number, maximumCount: number): number {
  const wholeCount = Math.floor(requestedCount)
  if (!Number.isFinite(wholeCount) || wholeCount < 0) {
    return 0
  }
  if (wholeCount > maximumCount) {
    return maximumCount
  }
  return wholeCount
}

export function clampParticleCount(requestedCount: number): number {
  return clampCount(requestedCount, maximumParticleCount)
}

export function clampCardCount(requestedCount: number): number {
  return clampCount(requestedCount, maximumCardCount)
}

function randomScatterVelocity(speeds: { minimumSpeed: number; speedRange: number }): { velocityX: number; velocityY: number } {
  const angleRadians = Math.random() * Math.PI * 2
  const speed = speeds.minimumSpeed + Math.random() * speeds.speedRange
  return {
    velocityX: Math.cos(angleRadians) * speed,
    velocityY: Math.sin(angleRadians) * speed,
  }
}

function paintCard(card: FloatingCard) {
  card.element.style.transform = `translate3d(${card.x}px, ${card.y}px, 0px) rotate(${card.rotationDegrees}deg)`
}

function createDust(widthPx: number, heightPx: number, count: number, dustColors: string[]): DustParticle[] {
  const dustParticles: DustParticle[] = []
  for (let particleIndex = 0; particleIndex < count; particleIndex += 1) {
    const x = Math.random() * widthPx
    const y = Math.random() * heightPx
    const velocityX = (Math.random() - 0.5) * 1.2
    const velocityY = (Math.random() - 0.5) * 1.2
    dustParticles.push({
      x,
      y,
      initialX: x,
      initialY: y,
      velocityX,
      velocityY,
      initialVelocityX: velocityX,
      initialVelocityY: velocityY,
      radiusPx: Math.random() * 2.2 + 0.8,
      color: dustColors[Math.floor(Math.random() * dustColors.length)] ?? dustColors[0],
    })
  }
  return dustParticles
}

function createCards(stage: HTMLElement, widthPx: number, heightPx: number): FloatingCard[] {
  stage.querySelectorAll("[data-card-clone]").forEach((clonedCard) => clonedCard.remove())
  const cards: FloatingCard[] = []
  for (const layout of floatingCardLayouts) {
    const element = stage.querySelector<HTMLElement>(`[data-card-id="${layout.cardId}"]`)
    if (element === null) {
      continue
    }
    const card: FloatingCard = {
      element,
      x: widthPx * layout.xRatio + layout.xOffsetPx,
      y: heightPx * layout.yRatio,
      initialX: widthPx * layout.xRatio + layout.xOffsetPx,
      initialY: heightPx * layout.yRatio,
      velocityX: (Math.random() - 0.5) * 0.6,
      velocityY: (Math.random() - 0.5) * 0.6,
      rotationDegrees: layout.rotationDegrees,
      rotationVelocity: (Math.random() - 0.5) * 0.08,
      widthPx: element.offsetWidth,
      heightPx: element.offsetHeight,
      isDragging: false,
      dragOffsetX: 0,
      dragOffsetY: 0,
      isShown: true,
      canRepeat: layout.canRepeat,
    }
    paintCard(card)
    cards.push(card)
  }
  return cards
}

export function startAntigravityField({
  canvas,
  stage,
  readGravity,
  readCollisionSurface,
  startsRunning,
}: AntigravityFieldOptions): AntigravityField {
  const canvasContext = canvas.getContext("2d")
  if (canvasContext === null) {
    return {
      disperse: () => undefined,
      restore: () => undefined,
      setEngineRunning: () => undefined,
      setParticleCount: (requestedCount) => clampParticleCount(requestedCount),
      setCardCount: (requestedCount) => clampCardCount(requestedCount),
      stop: () => undefined,
    }
  }
  const drawingContext: CanvasRenderingContext2D = canvasContext
  const dustColors = readDustColors()
  const amberColor = readThemeColor("primary-container")
  const surfaceColor = readThemeColor("surface")
  const pageColor = readThemeColor("surface-container-lowest")

  let viewportWidthPx = window.innerWidth
  let viewportHeightPx = window.innerHeight
  canvas.width = viewportWidthPx
  canvas.height = viewportHeightPx

  const dustParticles = createDust(viewportWidthPx, viewportHeightPx, initialParticleCount, dustColors)
  let isEngineRunning = startsRunning
  const cards = createCards(stage, viewportWidthPx, viewportHeightPx)

  const pointer = {
    x: viewportWidthPx * 0.5,
    y: viewportHeightPx * 0.5,
    velocityX: 0,
    velocityY: 0,
    activeCard: null as FloatingCard | null,
  }

  function spreadDustAcrossViewport(previousWidthPx: number, previousHeightPx: number) {
    const widthScale = previousWidthPx === 0 ? 1 : viewportWidthPx / previousWidthPx
    const heightScale = previousHeightPx === 0 ? 1 : viewportHeightPx / previousHeightPx
    dustParticles.forEach((particle) => {
      particle.x *= widthScale
      particle.y *= heightScale
      particle.initialX *= widthScale
      particle.initialY *= heightScale
    })
  }

  function handleResize() {
    const previousWidthPx = viewportWidthPx
    const previousHeightPx = viewportHeightPx
    viewportWidthPx = window.innerWidth
    viewportHeightPx = window.innerHeight
    canvas.width = viewportWidthPx
    canvas.height = viewportHeightPx
    spreadDustAcrossViewport(previousWidthPx, previousHeightPx)
    if (!isEngineRunning) {
      drawingContext.clearRect(0, 0, viewportWidthPx, viewportHeightPx)
      paintDust()
    }
  }

  function handlePointerMove(event: MouseEvent) {
    if (!isEngineRunning) {
      return
    }
    pointer.velocityX = event.clientX - pointer.x
    pointer.velocityY = event.clientY - pointer.y
    pointer.x = event.clientX
    pointer.y = event.clientY

    const draggedCard = pointer.activeCard
    if (draggedCard === null) {
      return
    }
    draggedCard.x = pointer.x - draggedCard.dragOffsetX
    draggedCard.y = pointer.y - draggedCard.dragOffsetY
    draggedCard.velocityX = pointer.velocityX * 0.6
    draggedCard.velocityY = pointer.velocityY * 0.6
    draggedCard.rotationVelocity = pointer.velocityX * 0.03
  }

  function releaseDraggedCard() {
    if (pointer.activeCard !== null) {
      pointer.activeCard.isDragging = false
      pointer.activeCard.element.style.zIndex = "var(--layer-raised)"
      pointer.activeCard = null
    }
  }

  function handleCardPointerDown(card: FloatingCard, event: MouseEvent) {
    if (!isEngineRunning) {
      return
    }
    card.isDragging = true
    pointer.activeCard = card
    card.dragOffsetX = event.clientX - card.x
    card.dragOffsetY = event.clientY - card.y
    card.velocityX = 0
    card.velocityY = 0
    card.element.style.zIndex = "var(--layer-menu)"
  }

  const cardListeners: Array<{ card: FloatingCard; onPointerDown: (event: MouseEvent) => void }> = []

  function bindCardPointer(card: FloatingCard) {
    const onPointerDown = (event: MouseEvent) => {
      if (!card.isShown) {
        return
      }
      handleCardPointerDown(card, event)
    }
    card.element.addEventListener("mousedown", onPointerDown)
    cardListeners.push({ card, onPointerDown })
  }

  cards.forEach(bindCardPointer)

  function shownCards(): FloatingCard[] {
    return cards.filter((card) => card.isShown)
  }

  function addClonedCard(sourceCard: FloatingCard, cloneSlot: number): FloatingCard {
    const element = sourceCard.element.cloneNode(true) as HTMLElement
    element.dataset.cardClone = "true"
    element.style.display = ""
    stage.appendChild(element)
    const column = cloneSlot % 4
    const row = Math.floor(cloneSlot / 4)
    const card: FloatingCard = {
      element,
      x: cardEdgePaddingPx + column * (viewportWidthPx / 5),
      y: cardTopClearancePx + row * (viewportHeightPx / 4),
      initialX: sourceCard.initialX,
      initialY: sourceCard.initialY,
      velocityX: (Math.random() - 0.5) * 0.6,
      velocityY: (Math.random() - 0.5) * 0.6,
      rotationDegrees: (Math.random() - 0.5) * 6,
      rotationVelocity: (Math.random() - 0.5) * 0.08,
      widthPx: sourceCard.widthPx || element.offsetWidth,
      heightPx: sourceCard.heightPx || element.offsetHeight,
      isDragging: false,
      dragOffsetX: 0,
      dragOffsetY: 0,
      isShown: true,
      canRepeat: false,
    }
    paintCard(card)
    cards.push(card)
    bindCardPointer(card)
    return card
  }

  function pushDustAwayFromPointer(particle: DustParticle) {
    const offsetX = particle.x - pointer.x
    const offsetY = particle.y - pointer.y
    const distancePx = Math.hypot(offsetX, offsetY)
    const pointerIsNearDust = distancePx > 0 && distancePx < mouseDustRadiusPx
    if (!pointerIsNearDust) {
      return
    }
    const pushStrength = (1 - distancePx / mouseDustRadiusPx) * 1.2
    particle.velocityX += (offsetX / distancePx) * pushStrength
    particle.velocityY += (offsetY / distancePx) * pushStrength
  }

  function keepDustInsideViewport(particle: DustParticle) {
    if (particle.x < 0) {
      particle.x = viewportWidthPx
    } else if (particle.x > viewportWidthPx) {
      particle.x = 0
    }
    if (particle.y < 0) {
      particle.y = 0
      particle.velocityY *= -wallBounce
    } else if (particle.y > viewportHeightPx) {
      particle.y = viewportHeightPx
      particle.velocityY *= -wallBounce
    }
  }

  function keepDustOutOfSurface(particle: DustParticle, surface: SurfaceRect) {
    const particleBox = {
      left: particle.x - particle.radiusPx,
      top: particle.y - particle.radiusPx,
      right: particle.x + particle.radiusPx,
      bottom: particle.y + particle.radiusPx,
    }
    const push = findPushOutOfSurface({ box: particleBox, surface })
    if (push === null) {
      return
    }
    particle.x += push.pushX
    particle.y += push.pushY
    bounceOffSurface({ body: particle, push, bounciness: wallBounce })
  }

  function drawDustLinks(particle: DustParticle, particleIndex: number) {
    for (let otherIndex = particleIndex + 1; otherIndex < dustParticles.length; otherIndex += 1) {
      const otherParticle = dustParticles[otherIndex]
      if (otherParticle === undefined) {
        continue
      }
      const offsetX = particle.x - otherParticle.x
      const offsetY = particle.y - otherParticle.y
      const distancePx = Math.hypot(offsetX, offsetY)
      if (distancePx >= dustLinkRadiusPx) {
        continue
      }
      drawingContext.beginPath()
      drawingContext.moveTo(particle.x, particle.y)
      drawingContext.lineTo(otherParticle.x, otherParticle.y)
      drawingContext.strokeStyle = formatRgba({ color: amberColor, alpha: 0.12 * (1 - distancePx / dustLinkRadiusPx) })
      drawingContext.lineWidth = 0.6
      drawingContext.stroke()
    }
  }

  function paintDust() {
    const glow = drawingContext.createRadialGradient(
      viewportWidthPx * 0.5,
      viewportHeightPx * 0.45,
      50,
      viewportWidthPx * 0.5,
      viewportHeightPx * 0.45,
      viewportWidthPx * 0.7,
    )
    glow.addColorStop(0, formatRgba({ color: amberColor, alpha: 0.045 }))
    glow.addColorStop(0.5, formatRgba({ color: surfaceColor, alpha: 0.02 }))
    glow.addColorStop(1, formatRgba({ color: pageColor, alpha: 0 }))
    drawingContext.fillStyle = glow
    drawingContext.fillRect(0, 0, viewportWidthPx, viewportHeightPx)

    dustParticles.forEach((particle, particleIndex) => {
      drawingContext.beginPath()
      drawingContext.arc(particle.x, particle.y, particle.radiusPx, 0, Math.PI * 2)
      drawingContext.fillStyle = particle.color
      drawingContext.fill()
      drawDustLinks(particle, particleIndex)
    })
  }

  function stepDust(surface: SurfaceRect | null) {
    const gravity = readGravity()
    dustParticles.forEach((particle) => {
      particle.velocityX += gravity.x * 0.4
      particle.velocityY += gravity.y * 0.4
      pushDustAwayFromPointer(particle)
      particle.x += particle.velocityX
      particle.y += particle.velocityY
      particle.velocityX *= motionFriction
      particle.velocityY *= motionFriction
      keepDustInsideViewport(particle)
      if (surface !== null) {
        keepDustOutOfSurface(particle, surface)
      }
    })
  }

  function pushCardAwayFromPointer(card: FloatingCard) {
    const centerX = card.x + card.widthPx / 2
    const centerY = card.y + card.heightPx / 2
    const offsetX = centerX - pointer.x
    const offsetY = centerY - pointer.y
    const distancePx = Math.hypot(offsetX, offsetY)
    const pointerIsNearCard = pointer.activeCard === null && distancePx > 0 && distancePx < mouseCardRadiusPx
    if (!pointerIsNearCard) {
      return
    }
    const pushStrength = (1 - distancePx / mouseCardRadiusPx) * 0.45
    card.velocityX += (offsetX / distancePx) * pushStrength
    card.velocityY += (offsetY / distancePx) * pushStrength
    card.rotationVelocity += (offsetX / distancePx) * 0.04
  }

  function keepCardInsideViewport(card: FloatingCard) {
    const leftLimitPx = cardEdgePaddingPx
    const rightLimitPx = viewportWidthPx - cardEdgePaddingPx - card.widthPx
    const topLimitPx = cardEdgePaddingPx + cardTopClearancePx
    const bottomLimitPx = viewportHeightPx - cardEdgePaddingPx - cardBottomClearancePx - card.heightPx

    if (card.x < leftLimitPx) {
      card.x = leftLimitPx
      card.velocityX *= -wallBounce
      card.rotationVelocity *= -0.7
    } else if (card.x > rightLimitPx) {
      card.x = rightLimitPx
      card.velocityX *= -wallBounce
      card.rotationVelocity *= -0.7
    }

    if (card.y < topLimitPx) {
      card.y = topLimitPx
      card.velocityY *= -wallBounce
      card.rotationVelocity *= -0.7
    } else if (card.y > bottomLimitPx) {
      card.y = bottomLimitPx
      card.velocityY *= -wallBounce
      card.rotationVelocity *= -0.7
    }
  }

  // The check uses the upright box around the card's current tilt. The push
  // moves the card by the same amount, because the box and the card share a
  // center.
  function keepCardOutOfSurface(card: FloatingCard, surface: SurfaceRect): SurfacePush | null {
    const cardBox = findBoundsOfRotatedBox({
      leftPx: card.x,
      topPx: card.y,
      widthPx: card.widthPx,
      heightPx: card.heightPx,
      rotationDegrees: card.rotationDegrees,
    })
    const push = findPushOutOfSurface({ box: cardBox, surface })
    if (push === null) {
      return null
    }
    card.x += push.pushX
    card.y += push.pushY
    return push
  }

  function stepCard(card: FloatingCard, surface: SurfaceRect | null) {
    if (card.isDragging) {
      // A dragged card stops at the surface's edge and slides along it while
      // the pointer keeps moving. Without this, releasing it over the surface
      // would make it jump to the nearest edge.
      if (surface !== null) {
        keepCardOutOfSurface(card, surface)
      }
      paintCard(card)
      return
    }

    const gravity = readGravity()
    card.velocityX += gravity.x
    card.velocityY += gravity.y
    if (gravity.mode === "zero-g") {
      card.velocityX += (Math.random() - 0.5) * 0.04
      card.velocityY += (Math.random() - 0.5) * 0.04
    }
    pushCardAwayFromPointer(card)
    card.x += card.velocityX
    card.y += card.velocityY
    card.rotationDegrees += card.rotationVelocity
    card.velocityX *= motionFriction
    card.velocityY *= motionFriction
    card.rotationVelocity *= 0.96
    if (surface !== null) {
      const push = keepCardOutOfSurface(card, surface)
      if (push !== null) {
        bounceOffSurface({ body: card, push, bounciness: wallBounce })
        card.rotationVelocity *= -0.7
      }
    }
    keepCardInsideViewport(card)
    paintCard(card)
  }

  let animationFrameId = 0
  let isStopped = false

  function drawFrame() {
    if (isStopped || !isEngineRunning) {
      return
    }
    drawingContext.clearRect(0, 0, viewportWidthPx, viewportHeightPx)
    const collisionSurface = readCollisionSurface()
    stepDust(collisionSurface)
    paintDust()
    shownCards().forEach((card) => stepCard(card, collisionSurface))
    animationFrameId = window.requestAnimationFrame(drawFrame)
  }

  function setEngineRunning(isRunning: boolean) {
    if (isEngineRunning === isRunning) {
      return
    }
    isEngineRunning = isRunning
    window.cancelAnimationFrame(animationFrameId)
    if (!isRunning) {
      releaseDraggedCard()
      return
    }
    animationFrameId = window.requestAnimationFrame(drawFrame)
  }

  function setParticleCount(requestedCount: number): number {
    const acceptedCount = clampParticleCount(requestedCount)
    const particlesToAdd = acceptedCount - dustParticles.length
    if (particlesToAdd > 0) {
      const addedParticles = createDust(viewportWidthPx, viewportHeightPx, particlesToAdd, dustColors)
      dustParticles.push(...addedParticles)
    } else if (particlesToAdd < 0) {
      dustParticles.length = acceptedCount
    }
    if (!isEngineRunning) {
      drawingContext.clearRect(0, 0, viewportWidthPx, viewportHeightPx)
      paintDust()
    }
    return acceptedCount
  }

  function setCardCount(requestedCount: number): number {
    const acceptedCount = clampCardCount(requestedCount)
    const repeatableCards = cards.filter((card) => card.canRepeat)
    while (cards.length < acceptedCount && repeatableCards.length > 0) {
      const sourceCard = repeatableCards[(cards.length - initialCardCount) % repeatableCards.length]
      if (sourceCard === undefined) {
        break
      }
      addClonedCard(sourceCard, cards.length - initialCardCount)
    }
    cards.forEach((card, cardIndex) => {
      const shouldShow = cardIndex < acceptedCount
      if (shouldShow) {
        card.isShown = true
        card.element.style.display = ""
        paintCard(card)
        return
      }
      if (pointer.activeCard === card) {
        releaseDraggedCard()
      }
      card.isShown = false
      card.isDragging = false
      card.element.style.display = "none"
    })
    return acceptedCount
  }

  function disperse() {
    shownCards().forEach((card) => {
      const scatterVelocity = randomScatterVelocity({ minimumSpeed: 18, speedRange: 12 })
      card.velocityX = scatterVelocity.velocityX
      card.velocityY = scatterVelocity.velocityY
      card.rotationVelocity = (Math.random() - 0.5) * 4
    })
    dustParticles.forEach((particle) => {
      const scatterVelocity = randomScatterVelocity({ minimumSpeed: 4, speedRange: 11 })
      particle.velocityX = scatterVelocity.velocityX
      particle.velocityY = scatterVelocity.velocityY
    })
  }

  function restore() {
    shownCards().forEach((card) => {
      card.x = card.initialX
      card.y = card.initialY
      card.velocityX = 0
      card.velocityY = 0
      card.rotationDegrees = 0
      card.rotationVelocity = 0
      paintCard(card)
    })
    dustParticles.forEach((particle) => {
      particle.x = particle.initialX
      particle.y = particle.initialY
      particle.velocityX = particle.initialVelocityX
      particle.velocityY = particle.initialVelocityY
    })
    if (!isEngineRunning) {
      drawingContext.clearRect(0, 0, viewportWidthPx, viewportHeightPx)
      paintDust()
    }
  }

  function stop() {
    isStopped = true
    window.cancelAnimationFrame(animationFrameId)
    window.removeEventListener("resize", handleResize)
    window.removeEventListener("mousemove", handlePointerMove)
    window.removeEventListener("mouseup", releaseDraggedCard)
    cardListeners.forEach(({ card, onPointerDown }) => {
      card.element.removeEventListener("mousedown", onPointerDown)
    })
  }

  window.addEventListener("resize", handleResize)
  window.addEventListener("mousemove", handlePointerMove)
  window.addEventListener("mouseup", releaseDraggedCard)
  if (isEngineRunning) {
    animationFrameId = window.requestAnimationFrame(drawFrame)
  } else {
    paintDust()
  }

  return { disperse, restore, setEngineRunning, setParticleCount, setCardCount, stop }
}
