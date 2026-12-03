import {
  type ChangeEvent,
  type FocusEvent,
  type KeyboardEvent,
  type MouseEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react"
import { Link, useNavigate } from "react-router-dom"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { listPeople } from "../api/personClient.ts"
import type { Person } from "../api/types.ts"
import { ErrorMessage } from "../components/ErrorMessage.tsx"
import { HoverTooltip } from "../components/HoverTooltip.tsx"
import { MaterialIcon } from "../components/MaterialIcon.tsx"
import { NoProfilesCard } from "../components/profiles/NoProfilesCard.tsx"
import { ProfilePickerCard } from "../components/profiles/ProfilePickerCard.tsx"
import { useAppliedFontPreference } from "../hooks/useAppliedFontPreference.ts"
import { useAppliedThemeColors } from "../hooks/useAppliedThemeColors.ts"
import { useAppliedThemePreference } from "../hooks/useAppliedThemePreference.ts"
import { useCloseOnOutsidePointerDown } from "../hooks/useCloseOnOutsidePointerDown.ts"
import { readPrefersReducedMotion, subscribeToReducedMotionPreference } from "../prefersReducedMotion.ts"
import { NO_CUSTOM_THEME_COLORS } from "../theme/themeColors.ts"
import { storeSelectedPersonId } from "../selectedPerson.ts"
import { FloatingScoutCards } from "./FloatingScoutCards.tsx"
import {
  clampCardCount,
  clampParticleCount,
  initialCardCount,
  initialParticleCount,
  maximumCardCount,
  maximumParticleCount,
  startAntigravityField,
  type AntigravityField,
  type GravityMode,
  type GravityReading,
} from "./antigravityField.ts"
import { Button } from "../components/Button.tsx"

const gravityReadings: Record<GravityMode, GravityReading & { label: string; readout: string }> = {
  "zero-g": {
    mode: "zero-g",
    x: 0,
    y: 0,
    label: "NO GRAVITY",
    readout: "0.0 m/s²",
  },
  down: {
    mode: "down",
    x: 0,
    y: 0.28,
    label: "GRAVITY: DOWN",
    readout: "+9.8 m/s²",
  },
  up: {
    mode: "up",
    x: 0,
    y: -0.28,
    label: "GRAVITY: UP",
    readout: "-9.8 m/s²",
  },
}

function nextGravityMode(gravityMode: GravityMode): GravityMode {
  if (gravityMode === "zero-g") {
    return "down"
  }
  if (gravityMode === "down") {
    return "up"
  }
  return "zero-g"
}

const particleCountStep = 100
const cardCountStep = 1

type CountReadoutProps = {
  count: number
  label: string
  maximumCount: number
  onCommit: (requestedCount: number) => void
  step: number
}

function CountReadout({ count, label, maximumCount, onCommit, step }: CountReadoutProps) {
  const readoutRef = useRef<HTMLDivElement>(null)
  const ignoreNextBlurRef = useRef(false)
  const pointerDownInsideReadoutRef = useRef(false)
  const [isAdjustingCount, setIsAdjustingCount] = useState(false)
  const [countDraft, setCountDraft] = useState(String(count))
  const countDraftRef = useRef(countDraft)
  countDraftRef.current = countDraft
  const enteredCount = Number(countDraft)
  const draftIsBlank = countDraft.trim() === ""
  const draftIsNumber = !draftIsBlank && Number.isFinite(enteredCount)
  const countForStep = draftIsNumber ? enteredCount : count
  const canIncreaseCount = countForStep < maximumCount
  const canDecreaseCount = countForStep > 0

  function commitCountDraft() {
    const draftText = countDraftRef.current
    const parsedCount = Number(draftText)
    const draftTextIsBlank = draftText.trim() === ""
    if (draftTextIsBlank || !Number.isFinite(parsedCount)) {
      return
    }
    onCommit(parsedCount)
  }

  function openCountControl() {
    setCountDraft(String(count))
    setIsAdjustingCount(true)
  }

  function closeCountControl() {
    commitCountDraft()
    setIsAdjustingCount(false)
  }

  useEffect(() => {
    if (!isAdjustingCount) {
      return
    }
    setCountDraft(String(count))
  }, [count, isAdjustingCount])

  useEffect(() => {
    if (!isAdjustingCount) {
      return
    }
    function clearPointerDownInsideReadout() {
      pointerDownInsideReadoutRef.current = false
    }
    document.addEventListener("pointerup", clearPointerDownInsideReadout)
    document.addEventListener("pointercancel", clearPointerDownInsideReadout)
    return () => {
      document.removeEventListener("pointerup", clearPointerDownInsideReadout)
      document.removeEventListener("pointercancel", clearPointerDownInsideReadout)
    }
  }, [isAdjustingCount])

  useCloseOnOutsidePointerDown({
    isActive: isAdjustingCount,
    containerRefs: [readoutRef],
    onPointerDownOutside: closeCountControl,
  })

  function handleCountDraftChange(event: ChangeEvent<HTMLInputElement>) {
    setCountDraft(event.currentTarget.value.replace(/[^\d]/g, ""))
  }

  function handleCountBlur(event: FocusEvent<HTMLInputElement>) {
    if (ignoreNextBlurRef.current) {
      ignoreNextBlurRef.current = false
      return
    }
    if (pointerDownInsideReadoutRef.current) {
      return
    }
    const nextFocusedElement = event.relatedTarget
    const focusStaysInsideReadout =
      nextFocusedElement instanceof Node && (readoutRef.current?.contains(nextFocusedElement) ?? false)
    if (focusStaysInsideReadout) {
      return
    }
    closeCountControl()
  }

  function handleCountKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.currentTarget.blur()
    }
    if (event.key === "Escape") {
      ignoreNextBlurRef.current = true
      setIsAdjustingCount(false)
    }
  }

  function keepCountFieldFocused(event: MouseEvent<HTMLButtonElement>) {
    event.preventDefault()
  }

  function markPointerDownInsideReadout() {
    pointerDownInsideReadoutRef.current = true
  }

  function stepCount(direction: 1 | -1) {
    const requestedCount = countForStep + step * direction
    onCommit(requestedCount)
    const wholeCount = Math.floor(requestedCount)
    const countBelowZero = !Number.isFinite(wholeCount) || wholeCount < 0
    const boundedCount = countBelowZero ? 0 : Math.min(wholeCount, maximumCount)
    setCountDraft(String(boundedCount))
  }

  return (
    <div ref={readoutRef} className="flex items-center gap-1">
      {isAdjustingCount ? (
        <label className="flex items-center gap-1">
          <span>{label}:</span>
          <input
            autoFocus
            inputMode="numeric"
            aria-label={`${label} count`}
            value={countDraft}
            onChange={handleCountDraftChange}
            onBlur={handleCountBlur}
            onKeyDown={handleCountKeyDown}
            className="w-12 bg-transparent font-semibold text-primary-container outline-none select-text"
          />
        </label>
      ) : (
        <HoverTooltip label={`Change the ${label.toLowerCase()} count`}>
          <Button type="button" onClick={openCountControl} className="cursor-pointer hover:text-on-surface">
            {label}: <strong className="text-primary-container">{count}</strong>
          </Button>
        </HoverTooltip>
      )}
      {isAdjustingCount ? (
        <span className="flex flex-col leading-none">
          <HoverTooltip label={`Increase ${label} by ${step}`}>
            <Button
              type="button"
              aria-label={`Increase ${label} by ${step}`}
              disabled={!canIncreaseCount}
              onPointerDown={markPointerDownInsideReadout}
              onMouseDown={keepCountFieldFocused}
              onClick={() => stepCount(1)}
              className="cursor-pointer text-primary-container hover:text-on-surface disabled:cursor-not-allowed disabled:text-outline"
            >
              <MaterialIcon size="xs" name="keyboard_arrow_up" />
            </Button>
          </HoverTooltip>
          <HoverTooltip label={`Decrease ${label} by ${step}`}>
            <Button
              type="button"
              aria-label={`Decrease ${label} by ${step}`}
              disabled={!canDecreaseCount}
              onPointerDown={markPointerDownInsideReadout}
              onMouseDown={keepCountFieldFocused}
              onClick={() => stepCount(-1)}
              className="cursor-pointer text-primary-container hover:text-on-surface disabled:cursor-not-allowed disabled:text-outline"
            >
              <MaterialIcon size="xs" name="keyboard_arrow_down" />
            </Button>
          </HoverTooltip>
        </span>
      ) : null}
    </div>
  )
}

type LandingTelemetryProps = {
  cardCount: number
  gravityReadout: string
  isEngineRunning: boolean
  onCardCountCommit: (requestedCount: number) => void
  onParticleCountCommit: (requestedCount: number) => void
  onToggleEngine: () => void
  particleCount: number
}

function LandingTelemetry({
  cardCount,
  gravityReadout,
  isEngineRunning,
  onCardCountCommit,
  onParticleCountCommit,
  onToggleEngine,
  particleCount,
}: LandingTelemetryProps) {
  const engineLabel = isEngineRunning ? "Engine Active" : "Engine Off"
  const engineDotClassName = isEngineRunning ? "bg-tertiary" : "bg-outline"

  return (
    <div className="pointer-events-auto flex items-center gap-4 rounded-shape-md border border-surface-container-high bg-surface/80 px-4 py-2 font-mono text-body-sm text-on-surface-variant backdrop-blur-md">
      <HoverTooltip label={isEngineRunning ? "Pause the field" : "Start the field"}>
        <Button
          type="button"
          aria-pressed={isEngineRunning}
          onClick={onToggleEngine}
          className="flex cursor-pointer items-center gap-2 transition-colors hover:text-on-surface"
        >
          <span className={`h-1.5 w-1.5 rounded-full ${engineDotClassName}`} />
          <span>{engineLabel}</span>
        </Button>
      </HoverTooltip>
      <span className="text-outline">|</span>
      <CountReadout
        count={particleCount}
        label="Particles"
        maximumCount={maximumParticleCount}
        onCommit={onParticleCountCommit}
        step={particleCountStep}
      />
      <span className="text-outline">|</span>
      <CountReadout
        count={cardCount}
        label="Cards"
        maximumCount={maximumCardCount}
        onCommit={onCardCountCommit}
        step={cardCountStep}
      />
      <span className="text-outline">|</span>
      <span>
        G: <strong className="text-on-surface">{gravityReadout}</strong>
      </span>
    </div>
  )
}

type ProfileCardProps = {
  people: Person[] | null
  loadErrorMessage: string | null
  onRetry: () => void
  onSelectPerson: (person: Person) => void
}

// The card in the middle of the landing page. It is empty until the people
// load, shows the picker when there are people, and shows the create-profile
// card when there are none.
function ProfileCard({ people, loadErrorMessage, onRetry, onSelectPerson }: ProfileCardProps) {
  if (loadErrorMessage !== null) {
    return (
      <div data-collision-surface className="pointer-events-auto mx-4 mt-28 w-full max-w-md">
        <ErrorMessage message={loadErrorMessage} onRetry={onRetry} />
      </div>
    )
  }
  if (people === null) {
    return null
  }
  if (people.length === 0) {
    return <NoProfilesCard />
  }
  return <ProfilePickerCard people={people} onSelectPerson={onSelectPerson} />
}

export function LandingPage() {
  // The landing page has no person yet, so it always uses the dark theme, the
  // app's built-in colors and the app's default font, Nunito.
  useAppliedThemePreference("dark")
  useAppliedFontPreference("nunito")
  useAppliedThemeColors(NO_CUSTOM_THEME_COLORS)
  const navigate = useNavigate()
  const [people, setPeople] = useState<Person[] | null>(null)
  const [loadErrorMessage, setLoadErrorMessage] = useState<string | null>(null)
  const [peopleLoadGeneration, setPeopleLoadGeneration] = useState(0)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const stageRef = useRef<HTMLDivElement>(null)
  const profileCardRegionRef = useRef<HTMLElement>(null)
  const fieldRef = useRef<AntigravityField | null>(null)
  const gravityModeRef = useRef<GravityMode>("zero-g")
  const [gravityMode, setGravityMode] = useState<GravityMode>("zero-g")
  const [isEngineRunning, setIsEngineRunning] = useState(() => !readPrefersReducedMotion())
  const [particleCount, setParticleCount] = useState(initialParticleCount)
  const [cardCount, setCardCount] = useState(initialCardCount)
  const gravity = gravityReadings[gravityMode]

  // The box of whichever card the page shows in the middle (the profile list,
  // the create-profile card or the load error). It is null while the people are
  // loading, because nothing is drawn there yet.
  function readProfileCardRect(): DOMRect | null {
    const profileCard = profileCardRegionRef.current?.querySelector("[data-collision-surface]")
    return profileCard?.getBoundingClientRect() ?? null
  }

  useLayoutEffect(() => {
    const canvas = canvasRef.current
    const stage = stageRef.current
    if (canvas === null || stage === null) {
      return
    }
    const field = startAntigravityField({
      canvas,
      stage,
      readGravity: () => gravityReadings[gravityModeRef.current],
      readCollisionSurface: readProfileCardRect,
      startsRunning: !readPrefersReducedMotion(),
    })
    fieldRef.current = field
    return () => {
      field.stop()
      fieldRef.current = null
    }
  }, [])

  // A person who turns reduced motion on or off while the page is open gets the
  // field stopped or started at once. At load the field and `isEngineRunning`
  // already start from the same preference, so this only reacts to a change.
  useEffect(() => {
    return subscribeToReducedMotionPreference((prefersReducedMotion) => {
      const shouldRun = !prefersReducedMotion
      setIsEngineRunning(shouldRun)
      fieldRef.current?.setEngineRunning(shouldRun)
    })
  }, [])

  useEffect(() => {
    const abortController = new AbortController()
    listPeople(abortController.signal)
      .then((loadedPeople) => {
        setPeople(loadedPeople)
        setLoadErrorMessage(null)
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setLoadErrorMessage(errorText(error, "The profiles could not be loaded."))
      })
    return () => {
      abortController.abort()
    }
  }, [peopleLoadGeneration])

  function selectPerson(person: Person) {
    storeSelectedPersonId(person.person_id)
    navigate("/plans")
  }

  function retryLoadingPeople() {
    setLoadErrorMessage(null)
    setPeopleLoadGeneration((currentGeneration) => currentGeneration + 1)
  }

  function cycleGravity() {
    const followingMode = nextGravityMode(gravityModeRef.current)
    gravityModeRef.current = followingMode
    setGravityMode(followingMode)
  }

  function restoreField() {
    gravityModeRef.current = "zero-g"
    setGravityMode("zero-g")
    fieldRef.current?.restore()
  }

  function toggleEngine() {
    const nextRunning = !isEngineRunning
    setIsEngineRunning(nextRunning)
    fieldRef.current?.setEngineRunning(nextRunning)
  }

  function commitParticleCount(requestedCount: number) {
    const acceptedCount = fieldRef.current?.setParticleCount(requestedCount) ?? clampParticleCount(requestedCount)
    setParticleCount(acceptedCount)
  }

  function commitCardCount(requestedCount: number) {
    const acceptedCount = fieldRef.current?.setCardCount(requestedCount) ?? clampCardCount(requestedCount)
    setCardCount(acceptedCount)
  }

  return (
    <div className="relative h-svh w-full overflow-hidden bg-surface-container-lowest font-sans text-on-surface antialiased select-none">
      <canvas ref={canvasRef} className="absolute inset-0 layer-base h-full w-full" />

      <header className="pointer-events-none fixed top-0 left-0 layer-sticky flex w-full items-center justify-between px-4 py-6 window-medium:px-8">
        <Link
          to="/"
          className="group pointer-events-auto flex items-center gap-3"
          aria-label="GoodLight home"
        >
          <span className="relative flex h-8 w-8 items-center justify-center overflow-hidden rounded-shape-sm border border-surface-container-high bg-surface p-1 shadow-raised transition-all group-hover:border-primary-container/50">
            <img alt="" className="h-full w-full object-contain" src="/app-icon-transparent.svg" />
          </span>
          <span className="text-title-sm font-semibold tracking-tight text-on-surface transition-colors group-hover:text-primary-container">
            GoodLight
          </span>
        </Link>
        <div className="pointer-events-auto flex items-center gap-3">
          <div className="hidden window-medium:block">
            <HoverTooltip label="Switch the gravity mode">
              <Button
                type="button"
                onClick={cycleGravity}
                className="flex cursor-pointer items-center gap-2 rounded-full border border-surface-container-high bg-surface/80 px-3 h-control-md font-mono text-label-lg font-normal text-on-surface-variant backdrop-blur-md transition-all hover:border-primary-container/60 hover:text-on-surface"
              >
                <span className="h-2 w-2 rounded-full bg-primary-container" />
                <span>{gravity.label}</span>
              </Button>
            </HoverTooltip>
          </div>
          <Button
            type="button"
            onClick={() => fieldRef.current?.disperse()}
            className="flex cursor-pointer items-center gap-2 rounded-full border border-surface-container-high/70 bg-surface/60 px-3 h-control-md text-label-lg font-normal text-outline backdrop-blur-md transition-all hover:border-outline hover:text-on-surface"
          >
            <MaterialIcon size="xs" name="filter_vintage" />
            <span className="hidden window-medium:inline">Disperse</span>
          </Button>
          <Button
            type="button"
            onClick={restoreField}
            className="flex cursor-pointer items-center gap-2 rounded-full border border-surface-container-high/70 bg-surface/60 px-3 h-control-md text-label-lg font-normal text-outline backdrop-blur-md transition-all hover:border-outline hover:text-on-surface"
          >
            <MaterialIcon size="xs" name="restart_alt" />
            <span className="hidden window-medium:inline">Restore</span>
          </Button>
        </div>
      </header>

      <main ref={profileCardRegionRef} className="pointer-events-none fixed inset-0 layer-dialog flex items-center justify-center">
        <ProfileCard
          people={people}
          loadErrorMessage={loadErrorMessage}
          onRetry={retryLoadingPeople}
          onSelectPerson={selectPerson}
        />
      </main>

      <div ref={stageRef} className="pointer-events-none relative h-full w-full">
        <FloatingScoutCards />
      </div>

      <footer className="pointer-events-none fixed bottom-0 left-0 layer-sticky flex w-full items-center justify-between px-4 py-5 text-body-sm text-on-surface-variant window-medium:px-8">
        <div className="pointer-events-auto flex items-center gap-2 rounded-shape-md border border-surface-container-high bg-surface/80 px-4 py-2 backdrop-blur-md">
          <span className="flex items-center gap-1 font-mono text-body-sm text-outline">
            <MaterialIcon size="xs" name="pan_tool" />
            Drag cards or toss elements
          </span>
        </div>
        <div className="hidden window-medium:block">
          <LandingTelemetry
            cardCount={cardCount}
            gravityReadout={gravity.readout}
            isEngineRunning={isEngineRunning}
            onCardCountCommit={commitCardCount}
            onParticleCountCommit={commitParticleCount}
            onToggleEngine={toggleEngine}
            particleCount={particleCount}
          />
        </div>
      </footer>
    </div>
  )
}
