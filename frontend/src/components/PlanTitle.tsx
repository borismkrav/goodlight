import type { ReactNode } from "react"
import { updatePlanName } from "../api/planClient.ts"
import type { Plan, PlanListItem } from "../api/types.ts"
import { useInlineNameEditor } from "../hooks/useInlineNameEditor.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { ErrorMessage } from "./ErrorMessage.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"
import { TruncatedText } from "./TruncatedText.tsx"
import { stopRowKeyDown } from "./stopRowClick.ts"

type InlineNameInputProps = {
  ariaLabel: string
  className: string
  maxLength: number
  draftName: string
  onDraftNameChange: (draftName: string) => void
  onSave: () => void
  onCancel: () => void
}

// The text field shown while a name is being edited. Enter or leaving the field
// saves, Escape cancels, and key presses and clicks stay inside it so the row
// or card around it does not react. Plan titles and session names share it.
export function InlineNameInput({
  ariaLabel,
  className,
  maxLength,
  draftName,
  onDraftNameChange,
  onSave,
  onCancel,
}: InlineNameInputProps) {
  return (
    <input
      aria-label={ariaLabel}
      autoFocus
      className={`w-full min-w-0 rounded-shape-sm border border-primary bg-surface-container-lowest px-2 py-1 text-on-surface outline-none ${className}`}
      maxLength={maxLength}
      value={draftName}
      onChange={(changeEvent) => onDraftNameChange(changeEvent.target.value)}
      onClick={(clickEvent) => clickEvent.stopPropagation()}
      onKeyDown={(keyEvent) => {
        keyEvent.stopPropagation()
        if (keyEvent.key === "Enter") {
          keyEvent.preventDefault()
          onSave()
        }
        if (keyEvent.key === "Escape") {
          keyEvent.preventDefault()
          onCancel()
        }
      }}
      onBlur={onSave}
    />
  )
}

export type PlanTitleEditor = {
  editingPlanId: string | null
  draftPlanName: string
  nameSaveError: string | null
  setDraftPlanName: (draftPlanName: string) => void
  startEditingPlanName: (plan: PlanListItem) => void
  saveEditingPlanName: () => void
  cancelEditingPlanName: () => void
}

type PlanTitleEditorOptions = {
  planNameForId: (planId: string) => string | null
  onPlanRenamed: (updatedPlan: Plan) => void
}

// Renames a plan in place. The session panel is told about the new name too, so
// the plan on screen and the session rail show it at once, wherever the rename
// happened.
export function usePlanTitleEditor({
  planNameForId,
  onPlanRenamed,
}: PlanTitleEditorOptions): PlanTitleEditor {
  const { showUpdatedPlan } = useSessionPanel()
  const nameEditor = useInlineNameEditor<Plan>({
    nameForId: planNameForId,
    saveName: (planId, planName) => updatePlanName(planId, planName),
    onSaved: (renamedPlan) => {
      showUpdatedPlan(renamedPlan)
      onPlanRenamed(renamedPlan)
    },
    saveFailureMessage: "The plan name could not be saved.",
  })
  return {
    editingPlanId: nameEditor.editingId,
    draftPlanName: nameEditor.draftName,
    nameSaveError: nameEditor.nameSaveError,
    setDraftPlanName: nameEditor.setDraftName,
    startEditingPlanName: (plan) => nameEditor.startEditing(plan.plan_id, plan.plan_name),
    saveEditingPlanName: () => void nameEditor.save(),
    cancelEditingPlanName: nameEditor.cancel,
  }
}

type PlanTitleProps = {
  plan: PlanListItem
  titleEditor: PlanTitleEditor
  titleClassName?: string
  // How many lines the name may use on a narrow page before it is cut off. See
  // `TruncatedText`. Left out, the name stays on one line.
  maxLinesOnNarrowPage?: 2 | 3 | "all"
  asHeading?: boolean
  showNameSaveError?: boolean
  // Buttons shown on hover in place of the pencil, such as `PlanHoverActions`.
  hoverActions?: ReactNode
}

export function PlanTitle({
  plan,
  titleEditor,
  titleClassName = "text-body-lg font-medium text-on-surface",
  maxLinesOnNarrowPage,
  asHeading = false,
  showNameSaveError = true,
  hoverActions,
}: PlanTitleProps) {
  const isEditing = titleEditor.editingPlanId === plan.plan_id
  const FrameTag = asHeading ? "div" : "span"
  const TitleTag = asHeading ? "h1" : "span"
  if (isEditing) {
    return (
      <span className="block min-w-0">
        <InlineNameInput
          ariaLabel="Plan name"
          className={titleClassName}
          maxLength={200}
          draftName={titleEditor.draftPlanName}
          onDraftNameChange={titleEditor.setDraftPlanName}
          onSave={titleEditor.saveEditingPlanName}
          onCancel={titleEditor.cancelEditingPlanName}
        />
        {showNameSaveError && titleEditor.nameSaveError ? (
          <span className="mt-2 block" onClick={(clickEvent) => clickEvent.stopPropagation()}>
            <ErrorMessage
              message={titleEditor.nameSaveError}
              onRetry={() => titleEditor.saveEditingPlanName()}
            />
          </span>
        ) : null}
      </span>
    )
  }

  return (
    <FrameTag className="group/title flex min-w-0 items-center gap-1">
      <TruncatedText
        as={TitleTag}
        text={plan.plan_name}
        maxLinesOnNarrowPage={maxLinesOnNarrowPage}
        className={`min-w-0 ${titleClassName}`}
      />
      {hoverActions ?? (
        <HoverTooltip label="Rename this plan">
          <Button
            type="button"
            aria-label={`Edit ${plan.plan_name}`}
            className="shrink-0 rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover/title:opacity-100 focus-visible:opacity-100 hover:text-on-surface"
            onClick={(clickEvent) => {
              clickEvent.preventDefault()
              clickEvent.stopPropagation()
              titleEditor.startEditingPlanName(plan)
            }}
            onKeyDown={stopRowKeyDown}
          >
            <MaterialIcon size="sm" name="edit" />
          </Button>
        </HoverTooltip>
      )}
    </FrameTag>
  )
}
