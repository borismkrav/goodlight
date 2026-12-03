import type { Plan } from "../../api/types.ts"
import { useSessionPanel } from "../../contexts/sessionPanelContext.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { planNextStepOf, type PlanNextStepAction } from "./planNextStep.ts"

const ACTION_LABELS: Record<Exclude<PlanNextStepAction, null>, string> = {
  open_session: "Open the session",
  start_plan_from_request: "Start a new plan from this request",
}

const ACTION_ICON_NAMES: Record<Exclude<PlanNextStepAction, null>, string> = {
  open_session: "chat",
  start_plan_from_request: "restart_alt",
}

const STOPPED_CALLOUT_CLASS_NAME = "border-error/20 bg-error-container/20 text-error"
const WAITING_CALLOUT_CLASS_NAME = "border-primary/20 bg-primary-container/10 text-on-surface"
const STOPPED_BUTTON_CLASS_NAME = "border-error/30 text-error hover:border-error/50 hover:bg-error/10"
const WAITING_BUTTON_CLASS_NAME = "border-primary/30 text-primary hover:bg-primary-container/30"

type PlanNextStepCalloutProps = {
  plan: Plan
}

// The line above a plan's tabs (and above a plan session's reply box) that says
// what happens next, from `planNextStepOf`, with a button when the next step is
// somewhere else: the session, or a new plan for a failed one. It draws nothing for
// an approved, past or archived plan. A failed plan's sentence is drawn like
// `ErrorMessage`; a waiting plan's in the primary color, so it reads as a hint
// and not as a problem.
export function PlanNextStepCallout({ plan }: PlanNextStepCalloutProps) {
  const { showSessionsTab, startPlanFromRequest } = useSessionPanel()
  const nextStep = planNextStepOf(plan)
  if (nextStep === null) {
    return null
  }
  const isStopped = nextStep.tone === "stopped"
  const action = nextStep.action

  function runAction() {
    if (action === "open_session") {
      showSessionsTab()
    } else if (action === "start_plan_from_request") {
      startPlanFromRequest(plan.user_request)
    }
  }

  return (
    <div
      role={isStopped ? "alert" : "status"}
      className={`flex flex-col gap-3 rounded-shape-sm border px-4 py-3 shadow-raised backdrop-blur-sm page-medium:flex-row page-medium:items-center page-medium:justify-between ${
        isStopped ? STOPPED_CALLOUT_CLASS_NAME : WAITING_CALLOUT_CLASS_NAME
      }`}
    >
      <div className="flex min-w-0 items-center gap-3">
        <MaterialIcon
          size="md"
          name={isStopped ? "error" : "info"}
          className={`shrink-0 ${isStopped ? "text-error" : "text-primary"}`}
        />
        <span className="text-body-md font-medium">{nextStep.sentence}</span>
      </div>
      {action === null ? null : (
        <Button
          type="button"
          onClick={runAction}
          className={`inline-flex h-control-sm shrink-0 cursor-pointer items-center gap-1 self-start rounded-shape-sm border bg-transparent px-3 text-label-md transition-colors page-medium:self-auto ${
            isStopped ? STOPPED_BUTTON_CLASS_NAME : WAITING_BUTTON_CLASS_NAME
          }`}
        >
          <MaterialIcon size="xs" name={ACTION_ICON_NAMES[action]} />
          <span>{ACTION_LABELS[action]}</span>
        </Button>
      )}
    </div>
  )
}
