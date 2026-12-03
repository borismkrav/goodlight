import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { Button } from "../../components/Button.tsx"

const TOTAL_STEPS = 3

type OnboardingFooterProps = {
  stepNumber: 1 | 2 | 3
  backLabel: string
  onBack: () => void
  onContinue: () => void
  isContinueDisabled: boolean
  onSkip?: () => void
}

// The bar at the bottom of every step: back, the step tracker, and
// continue. The back and continue groups share the free width equally, so the
// tracker stays in the middle of the bar on every step. Without that, step 1 (no
// Skip button, a short back label) pushed the tracker sideways. Steps 2 and 3 pass `onSkip` to show "Skip this step"; step 1 does
// not, because a profile cannot exist without a name.
export function OnboardingFooter({
  stepNumber,
  backLabel,
  onBack,
  onContinue,
  isContinueDisabled,
  onSkip,
}: OnboardingFooterProps) {
  return (
    <footer className="relative layer-sticky mx-auto flex w-full max-w-page-narrow shrink-0 flex-wrap items-center justify-between gap-4 px-4 py-6 select-none window-medium:flex-nowrap window-medium:px-8">
      <div className="flex flex-1 justify-start">
        <Button
          type="button"
          onClick={onBack}
          className="flex cursor-pointer items-center gap-2 rounded-full border border-surface-container-high bg-surface-container-low/80 px-4 h-control-md whitespace-nowrap text-label-lg text-on-surface-variant backdrop-blur-md transition-all hover:border-on-surface-variant hover:text-on-surface active:scale-[0.98]"
        >
          <MaterialIcon size="sm" name="arrow_back" />
          <span>{backLabel}</span>
        </Button>
      </div>
      <div className="order-first flex w-full justify-center window-medium:order-none window-medium:w-auto">
        <div className="flex items-center gap-3 rounded-full border border-surface-container-high bg-surface-container-low/90 px-4 py-2 shadow-raised backdrop-blur-md">
          <div className="flex items-center gap-2">
            {[1, 2, 3].map((segmentNumber) => {
              const isActive = segmentNumber === stepNumber
              const isDone = segmentNumber < stepNumber
              const segmentClassName = isActive
                ? "w-6 bg-primary-container shadow-glow-sm"
                : isDone
                  ? "w-4 bg-primary-container/40"
                  : "w-4 bg-surface-container-high"
              return (
                <span
                  key={segmentNumber}
                  className={`h-1.5 rounded-full transition-all ${segmentClassName}`}
                />
              )
            })}
          </div>
          <span className="h-3 w-px bg-surface-container-high" />
          <span className="font-mono text-label-md tracking-tight text-primary-container">
            Step {stepNumber} of {TOTAL_STEPS}
          </span>
        </div>
      </div>
      <div className="flex flex-1 items-center justify-end gap-3">
        {onSkip === undefined ? null : (
          <Button
            type="button"
            onClick={onSkip}
            className="cursor-pointer px-3 h-control-md text-label-lg text-on-surface-variant transition-colors hover:text-on-surface"
          >
            Skip this step
          </Button>
        )}
        <Button
          type="button"
          onClick={onContinue}
          disabled={isContinueDisabled}
          className="flex cursor-pointer items-center gap-2 rounded-full bg-primary-container px-6 h-control-md text-label-lg font-semibold tracking-tight text-on-primary-container shadow-raised transition-all hover:bg-primary-fixed-dim active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span>Continue</span>
          <MaterialIcon size="sm" name="arrow_forward" />
        </Button>
      </div>
    </footer>
  )
}
