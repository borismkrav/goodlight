import { useEffect, useRef, useState } from "react"

type SpeechLevelMeterProps = {
  isListening: boolean
  readLevel: () => number
}

export function SpeechLevelMeter({ isListening, readLevel }: SpeechLevelMeterProps) {
  const readLevelRef = useRef(readLevel)
  const [level, setLevel] = useState(0)

  useEffect(() => {
    readLevelRef.current = readLevel
  }, [readLevel])

  useEffect(() => {
    if (!isListening) {
      return
    }
    let frameId = 0
    let smoothedLevel = 0
    const tick = () => {
      const nextLevel = readLevelRef.current()
      smoothedLevel = smoothedLevel * 0.55 + nextLevel * 0.45
      setLevel(smoothedLevel)
      frameId = window.requestAnimationFrame(tick)
    }
    frameId = window.requestAnimationFrame(tick)
    return () => {
      window.cancelAnimationFrame(frameId)
    }
  }, [isListening])

  if (!isListening) {
    return null
  }

  const filledWidth = `${Math.round(Math.min(1, level) * 100)}%`

  return (
    <span className="flex h-5 w-10 items-center" aria-hidden="true">
      <span className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-highest">
        <span className="block h-full rounded-full bg-primary" style={{ width: filledWidth }} />
      </span>
    </span>
  )
}
