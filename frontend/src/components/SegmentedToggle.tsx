import { motion } from "motion/react"
import { useId } from "react"
import { Button } from "./Button.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

export type SegmentedToggleChoice<Value extends string> = {
  value: Value
  label: string
  // Left out for a choice whose label says it all, such as "°C".
  iconName?: string
}

type SegmentedToggleProps<Value extends string> = {
  // Read by screen readers as the name of the whole switch, such as "Theme".
  ariaLabel: string
  choices: SegmentedToggleChoice<Value>[]
  selectedValue: Value
  onSelect: (value: Value) => void
  isDisabled?: boolean
  // True for a toggle in a crowded row: while the page is under 1200px wide each
  // button shows only its icon, and the label is in a tooltip and is read by a
  // screen reader. Every choice must have an icon.
  areLabelsHiddenOnNarrowPage?: boolean
}

// How long the highlight takes to slide from one button to the next.
const HIGHLIGHT_SLIDE_SECONDS = MOTION_DURATION_MEDIUM_SECONDS

// A row of buttons where exactly one is picked, such as list / cards / calendar
// on the Plans page or system / light / dark in settings. Each button picks its
// own value. The picked value is marked by one highlight that slides to the
// clicked button instead of jumping there: the highlight is drawn only inside
// the selected button, and because every copy shares the same `layoutId`,
// `motion` animates it from the old button's position and width to the new
// one's. The `layoutId` comes from `useId`, so two toggles on one page never
// slide a highlight between each other. With reduced motion asked for by the
// operating system, the highlight moves at once.
//
// With `areLabelsHiddenOnNarrowPage`, the labels are drawn only from 1200px of
// page width (the width of the nearest `@container/page`). The Moodboard tab
// uses it: its header holds two toggles and several buttons, and with the
// labels drawn they did not fit on one line next to a pinned session panel.
export function SegmentedToggle<Value extends string>({
  ariaLabel,
  choices,
  selectedValue,
  onSelect,
  isDisabled = false,
  areLabelsHiddenOnNarrowPage = false,
}: SegmentedToggleProps<Value>) {
  const highlightLayoutId = useId()
  const highlightSlideSeconds = useDurationSecondsUnlessReducedMotion(HIGHLIGHT_SLIDE_SECONDS)
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className="flex h-control-md items-center rounded-shape-sm border border-surface-container-high/60 bg-surface-container-low p-1 shadow-raised"
    >
      {choices.map((choice) => {
        const isSelected = selectedValue === choice.value
        const choiceButton = (
          <Button
            key={choice.value}
            type="button"
            aria-pressed={isSelected}
            aria-label={areLabelsHiddenOnNarrowPage ? choice.label : undefined}
            disabled={isDisabled}
            className={`relative flex h-full cursor-pointer items-center gap-2 rounded-shape-xs px-3 text-label-md transition-colors disabled:cursor-default ${
              isSelected ? "text-primary" : "text-outline enabled:hover:text-on-surface"
            }`}
            onClick={() => onSelect(choice.value)}
          >
            {isSelected ? (
              <motion.span
                layoutId={highlightLayoutId}
                aria-hidden="true"
                className="absolute inset-0 rounded-shape-xs bg-primary-container/15 ring-1 ring-primary-container/25"
                transition={{ duration: highlightSlideSeconds, ease: MOTION_EASE_STANDARD }}
              />
            ) : null}
            {choice.iconName === undefined ? null : (
              <MaterialIcon size="sm" name={choice.iconName} className="relative" />
            )}
            <span className={areLabelsHiddenOnNarrowPage ? "relative hidden page-large:inline" : "relative"}>
              {choice.label}
            </span>
          </Button>
        )
        if (!areLabelsHiddenOnNarrowPage) {
          return choiceButton
        }
        return (
          <HoverTooltip key={choice.value} label={choice.label} className="flex h-full">
            {choiceButton}
          </HoverTooltip>
        )
      })}
    </div>
  )
}
