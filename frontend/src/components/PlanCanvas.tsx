import type { ReactNode } from "react"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "./pageWidth.ts"
import type { Plan } from "../api/types.ts"
import { isPlanGreyedOut } from "./plans/planStatusLabels.ts"
import { PlanNextStepCallout } from "./plans/PlanNextStepCallout.tsx"
import { PlanSectionBar } from "./plans/PlanSectionBar.tsx"
import { PlanTitle, type PlanTitleEditor } from "./PlanTitle.tsx"

// An archived or past plan stays on screen, photo included, but greyed and
// dimmed over the whole page, so it reads as put away. The transition lets the
// page fade in and out of that look when the user archives or restores it.
const GREYED_OUT_PLAN_DIM_CLASS_NAME = "grayscale-70 opacity-60"
const PLAN_DIM_TRANSITION_CLASS_NAME = "transition-[filter,opacity] duration-long ease-standard"

type PlanCanvasProps = {
  plan: Plan
  titleEditor: PlanTitleEditor
  // The rename, archive, and options buttons shown when the title is hovered.
  titleHoverActions: ReactNode
  // The open tab's content.
  children: ReactNode
}

// The frame of a plan at every stage: the plan title, the tab bar directly
// under it, and the open tab under that. The tab bar splits the plan into
// Overview, Light & Weather, Shot List, Timeline, Kit, Moodboard, and Notes. The
// hero photo and the button that scouts a different location are part of the
// Overview tab, not of this frame, so they only show where the plan's facts
// are. The session lives in the panel beside it. An archived or past plan keeps all
// of this on screen, dimmed. The title's restore button still works. Between the
// title and the tab bar, `PlanNextStepCallout` says what the plan is waiting
// for, so every tab, the locked ones included, shows what unlocks it.
export function PlanCanvas({
  plan,
  titleEditor,
  titleHoverActions,
  children,
}: PlanCanvasProps) {
  const planIsGreyedOut = isPlanGreyedOut(plan)
  const planDimClassName = planIsGreyedOut ? GREYED_OUT_PLAN_DIM_CLASS_NAME : ""

  return (
    <div
      className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col gap-6 pb-12 ${PLAN_DIM_TRANSITION_CLASS_NAME} ${planDimClassName}`}
    >
      <div className="min-w-0">
        <PlanTitle
          plan={plan}
          titleEditor={titleEditor}
          asHeading
          showNameSaveError={false}
          hoverActions={titleHoverActions}
          maxLinesOnNarrowPage="all"
          titleClassName="text-display-sm font-semibold tracking-tight text-on-surface"
        />
      </div>
      <PlanNextStepCallout plan={plan} />
      <PlanSectionBar plan={plan} />
      {children}
    </div>
  )
}
