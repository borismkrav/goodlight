import { useState } from "react"
import { formatShootDate } from "../api/shootScheduleLabel.ts"
import type { PlanStep } from "../api/types.ts"
import { planListFiltersAreChanged, type PlanListFilters } from "../planListFilters.ts"
import { Button } from "./Button.tsx"
import { CalendarPopover } from "./CalendarPopover.tsx"
import { FilterMenuFrame } from "./FilterMenuFrame.tsx"
import { FilterMenuSectionTitle } from "./FilterMenuSectionTitle.tsx"
import { FilterOptionRow } from "./FilterOptionRow.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { statusChipClassByPlanListStatus } from "./plans/planListParts.tsx"
import { filterablePlanSteps, statusLabelFor } from "./plans/planStatusLabels.ts"
import { TruncatedText } from "./TruncatedText.tsx"

type PlanFilterMenuProps = {
  planListFilters: PlanListFilters
  planCountByStep: Record<PlanStep, number>
  archivedPlanCount: number
  pastPlanCount: number
  onSelectedPlanStepsChange: (selectedPlanSteps: PlanStep[]) => void
  onShowArchivedPlansChange: (showArchivedPlans: boolean) => void
  onShowPastPlansChange: (showPastPlans: boolean) => void
  onShootDateRangeChange: (shootDateFrom: string | null, shootDateTo: string | null) => void
}

const SHOOT_DATE_BUTTON_CLASS_NAME =
  "flex h-control-md min-w-0 flex-1 cursor-pointer items-center justify-between gap-2 rounded-shape-sm border border-surface-container-high bg-surface-container-low px-3 text-left text-body-md hover:border-primary/50"

// One labelled date field of the shoot date range. The button shows the picked
// day, or "Any day" when the field is empty, and opens the same calendar popover
// as the plan's Date fact. An empty field means no limit on that side, so the
// small clear button inside a filled field is how a limit is removed.
function ShootDateField({
  label,
  shootDateIso,
  onShootDateChange,
}: {
  label: string
  shootDateIso: string | null
  onShootDateChange: (shootDateIso: string | null) => void
}) {
  const [isCalendarOpen, setIsCalendarOpen] = useState(false)

  return (
    <div className="relative flex items-center gap-2 px-4 py-1 text-label-md text-on-surface-variant">
      <span className="w-10 shrink-0">{label}</span>
      <Button
        type="button"
        aria-haspopup="dialog"
        aria-expanded={isCalendarOpen}
        aria-label={`Shoot date ${label.toLowerCase()}`}
        className={SHOOT_DATE_BUTTON_CLASS_NAME}
        onClick={() => setIsCalendarOpen(!isCalendarOpen)}
      >
        <TruncatedText
          text={shootDateIso === null ? "Any day" : formatShootDate(shootDateIso)}
          className={shootDateIso === null ? "text-outline" : "text-on-surface"}
        />
        <MaterialIcon size="sm" name="calendar_today" className="shrink-0 text-outline" />
      </Button>
      {shootDateIso === null ? null : (
        <Button
          type="button"
          aria-label={`Clear shoot date ${label.toLowerCase()}`}
          className="flex size-control-sm shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-outline hover:bg-surface-container-high hover:text-on-surface"
          onClick={() => onShootDateChange(null)}
        >
          <MaterialIcon size="sm" name="close" />
        </Button>
      )}
      {isCalendarOpen ? (
        <CalendarPopover
          ariaLabel={`Pick the ${label.toLowerCase()} day`}
          selectedDateIso={shootDateIso}
          alignment="end"
          onPickDate={(pickedDateIso) => {
            onShootDateChange(pickedDateIso)
            setIsCalendarOpen(false)
          }}
          onClose={() => setIsCalendarOpen(false)}
        />
      ) : null}
    </div>
  )
}

// The Filters menu on the plans page. The first section picks which stages are
// listed; any number can be selected. Below it, "Show archived" and "Show past"
// add those plans to the list, and the last section limits the list to shoots
// between two days.
export function PlanFilterMenu({
  planListFilters,
  planCountByStep,
  archivedPlanCount,
  pastPlanCount,
  onSelectedPlanStepsChange,
  onShowArchivedPlansChange,
  onShowPastPlansChange,
  onShootDateRangeChange,
}: PlanFilterMenuProps) {
  const selectedPlanSteps = planListFilters.selectedPlanSteps
  const everyStepIsSelected = selectedPlanSteps.length === filterablePlanSteps.length
  const hasShootDateRange = planListFilters.shootDateFrom !== null || planListFilters.shootDateTo !== null

  function togglePlanStep(planStep: PlanStep) {
    const planStepIsSelected = selectedPlanSteps.includes(planStep)
    if (planStepIsSelected) {
      onSelectedPlanStepsChange(selectedPlanSteps.filter((selectedPlanStep) => selectedPlanStep !== planStep))
      return
    }
    onSelectedPlanStepsChange([...selectedPlanSteps, planStep])
  }

  function toggleEveryPlanStep() {
    onSelectedPlanStepsChange(everyStepIsSelected ? [] : filterablePlanSteps)
  }

  return (
    <FilterMenuFrame tooltipLabel="Filter plans" isChanged={planListFiltersAreChanged(planListFilters)}>
      <FilterMenuSectionTitle
        title="Status"
        action={
          <Button
            type="button"
            className="cursor-pointer text-label-md text-primary hover:underline"
            onClick={toggleEveryPlanStep}
          >
            {everyStepIsSelected ? "Clear" : "Select all"}
          </Button>
        }
      />
      {filterablePlanSteps.map((planStep) => (
        <FilterOptionRow
          key={planStep}
          isChecked={selectedPlanSteps.includes(planStep)}
          count={planCountByStep[planStep]}
          onToggle={() => togglePlanStep(planStep)}
        >
          <TruncatedText
            text={statusLabelFor(planStep)}
            className={`rounded-full px-2 py-1 ${statusChipClassByPlanListStatus[planStep]}`}
          />
        </FilterOptionRow>
      ))}
      <div className="my-1 border-t border-surface-container-high" />
      <FilterOptionRow
        isChecked={planListFilters.showArchivedPlans}
        count={archivedPlanCount}
        onToggle={() => onShowArchivedPlansChange(!planListFilters.showArchivedPlans)}
      >
        <MaterialIcon size="sm" name="archive" className="text-outline" />
        <span>Show archived</span>
      </FilterOptionRow>
      <FilterOptionRow
        isChecked={planListFilters.showPastPlans}
        count={pastPlanCount}
        onToggle={() => onShowPastPlansChange(!planListFilters.showPastPlans)}
      >
        <MaterialIcon size="sm" name="history" className="text-outline" />
        <span>Show past</span>
      </FilterOptionRow>
      <div className="my-1 border-t border-surface-container-high" />
      <FilterMenuSectionTitle
        title="Shoot date"
        action={
          hasShootDateRange ? (
            <Button
              type="button"
              className="cursor-pointer text-label-md text-primary hover:underline"
              onClick={() => onShootDateRangeChange(null, null)}
            >
              Clear
            </Button>
          ) : null
        }
      />
      <ShootDateField
        label="From"
        shootDateIso={planListFilters.shootDateFrom}
        onShootDateChange={(shootDateFrom) => onShootDateRangeChange(shootDateFrom, planListFilters.shootDateTo)}
      />
      <ShootDateField
        label="To"
        shootDateIso={planListFilters.shootDateTo}
        onShootDateChange={(shootDateTo) => onShootDateRangeChange(planListFilters.shootDateFrom, shootDateTo)}
      />
    </FilterMenuFrame>
  )
}
