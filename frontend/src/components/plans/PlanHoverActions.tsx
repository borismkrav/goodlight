import { useState } from "react"
import type { PlanListItem } from "../../api/types.ts"
import type { PlanActions } from "../../hooks/usePlanActions.ts"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import type { PlanTitleEditor } from "../PlanTitle.tsx"
import { stopRowClick, stopRowKeyDown } from "../stopRowClick.ts"
import { PlanOptionsMenuButton } from "./PlanOptionsMenuButton.tsx"
import { Button } from "../Button.tsx"

type PlanHoverActionsProps = {
  plan: PlanListItem
  titleEditor: PlanTitleEditor
  planActions: PlanActions
  // The classes that decide when the buttons show, such as "opacity-0 group-hover/plan:opacity-100".
  // The buttons stay shown while the options menu is open, whatever these say.
  hiddenClassName: string
  className?: string
}

// The rename and "more options" buttons for one plan (archive is in the menu). The left nav
// and the plan page title both show this component, so the two never differ.
// It owns whether its options menu is open.
export function PlanHoverActions({
  plan,
  titleEditor,
  planActions,
  hiddenClassName,
  className = "",
}: PlanHoverActionsProps) {
  const [isOptionsMenuOpen, setIsOptionsMenuOpen] = useState(false)
  const visibilityClassName = isOptionsMenuOpen ? "opacity-100" : hiddenClassName
  return (
    <span
      className={`flex items-center rounded-shape-sm bg-surface-container-lowest transition-opacity ${visibilityClassName} ${className}`}
    >
      <HoverTooltip label="Rename this plan">
        <Button
          type="button"
          aria-label={`Rename ${plan.plan_name}`}
          className="flex cursor-pointer items-center justify-center rounded-shape-sm p-2 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
          onClick={(clickEvent) => {
            stopRowClick(clickEvent)
            titleEditor.startEditingPlanName(plan)
          }}
          onKeyDown={stopRowKeyDown}
        >
          <MaterialIcon size="md" name="edit" />
        </Button>
      </HoverTooltip>
      <PlanOptionsMenuButton
        isOpen={isOptionsMenuOpen}
        placement="floating"
        isArchived={plan.is_archived}
        isArchivePending={planActions.archivingPlanId === plan.plan_id}
        onToggle={() => setIsOptionsMenuOpen((wasOpen) => !wasOpen)}
        onClose={() => setIsOptionsMenuOpen(false)}
        onExportPlan={() => planActions.askToExportPlan(plan)}
        onArchivePlan={() => {
          void planActions.archivePlan(plan)
        }}
        onDeletePlan={() => planActions.askToDeletePlan(plan)}
      />
    </span>
  )
}
