import { useEffect, useRef } from "react"
import { formatRgba, readThemeColor, type RgbColor } from "../../components/themeColor.ts"

type Particle = {
  x: number
  y: number
  velocityX: number
  velocityY: number
  radius: number
  color: string
}

const PARTICLE_COUNT = 90
const LINK_DISTANCE_PX = 80
// The theme colors the drawing uses. A canvas cannot use theme classes, so
// they are read from the theme once, when the canvas starts.
type ConstellationColors = {
  particleColors: string[]
  amberColor: RgbColor
  surfaceColor: RgbColor
  pageColor: RgbColor
}

// The dots are amber, light amber, text white and muted text, each at its own
// strength, so the field reads as warm dust rather than one flat color.
function readConstellationColors(): ConstellationColors {
  const amberColor = readThemeColor("primary-container")
  return {
    particleColors: [
      formatRgba({ color: amberColor, alpha: 0.6 }),
      formatRgba({ color: readThemeColor("primary-fixed-dim"), alpha: 0.45 }),
      formatRgba({ color: readThemeColor("on-surface"), alpha: 0.35 }),
      formatRgba({ color: readThemeColor("on-surface-variant"), alpha: 0.25 }),
    ],
    amberColor,
    surfaceColor: readThemeColor("surface"),
    pageColor: readThemeColor("surface-container-lowest"),
  }
}

function createParticles(width: number, height: number, particleColors: string[]): Particle[] {
  return Array.from({ length: PARTICLE_COUNT }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    velocityX: (Math.random() - 0.5) * 0.45,
    velocityY: (Math.random() - 0.5) * 0.45,
    radius: Math.random() * 1.8 + 0.6,
    color: particleColors[Math.floor(Math.random() * particleColors.length)],
  }))
}

function drawFrame(
  context: CanvasRenderingContext2D,
  particles: Particle[],
  width: number,
  height: number,
  colors: ConstellationColors,
) {
  context.clearRect(0, 0, width, height)
  const glow = context.createRadialGradient(width * 0.5, height * 0.45, 40, width * 0.5, height * 0.45, width * 0.65)
  glow.addColorStop(0, formatRgba({ color: colors.amberColor, alpha: 0.05 }))
  glow.addColorStop(0.5, formatRgba({ color: colors.surfaceColor, alpha: 0.02 }))
  glow.addColorStop(1, formatRgba({ color: colors.pageColor, alpha: 0 }))
  context.fillStyle = glow
  context.fillRect(0, 0, width, height)

  particles.forEach((particle, particleIndex) => {
    particle.x = (particle.x + particle.velocityX + width) % width
    particle.y = (particle.y + particle.velocityY + height) % height
    context.beginPath()
    context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2)
    context.fillStyle = particle.color
    context.fill()

    for (const otherParticle of particles.slice(particleIndex + 1)) {
      const distance = Math.hypot(particle.x - otherParticle.x, particle.y - otherParticle.y)
      if (distance < LINK_DISTANCE_PX) {
        context.beginPath()
        context.moveTo(particle.x, particle.y)
        context.lineTo(otherParticle.x, otherParticle.y)
        context.strokeStyle = formatRgba({ color: colors.amberColor, alpha: 0.1 * (1 - distance / LINK_DISTANCE_PX) })
        context.lineWidth = 0.5
        context.stroke()
      }
    }
  })
}

// The slow drifting dots behind every onboarding step. It is decoration, so
// it ignores the pointer and the screen reader.
export function ConstellationCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext("2d")
    if (canvas === null || canvas === undefined || context === null || context === undefined) {
      return
    }
    let width = window.innerWidth
    let height = window.innerHeight
    canvas.width = width
    canvas.height = height
    const colors = readConstellationColors()
    const particles = createParticles(width, height, colors.particleColors)

    function resizeCanvas() {
      width = window.innerWidth
      height = window.innerHeight
      canvas!.width = width
      canvas!.height = height
    }
    window.addEventListener("resize", resizeCanvas)

    let animationFrameId = 0
    function renderNextFrame() {
      drawFrame(context!, particles, width, height, colors)
      animationFrameId = window.requestAnimationFrame(renderNextFrame)
    }
    animationFrameId = window.requestAnimationFrame(renderNextFrame)

    return () => {
      window.cancelAnimationFrame(animationFrameId)
      window.removeEventListener("resize", resizeCanvas)
    }
  }, [])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none fixed inset-0 layer-base h-full w-full" />
}
