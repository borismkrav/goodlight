import { planStepOf } from "../../api/planStep.ts"
import type { PlanListItem, PlanStep } from "../../api/types.ts"

// The status a plan shows in every plan view: the list, the cards, the calendar,
// and the left nav. An archived plan shows "Archived" and a past plan shows
// "Past" in place of its stage, so all views label a plan the same way. Archived
// wins over past because archiving is something the user chose.
export type PlanListStatus = PlanStep | "past" | "archived"

const statusLabelByPlanListStatus: Record<PlanListStatus, string> = {
  started: "Started",
  gathering_schedule: "Needs answer",
  schedule_collected: "Schedule collected",
  schedule_confirmed: "Schedule confirmed",
  gathering_draft: "Drafting",
  draft_submitted: "Draft",
  approved: "Approved",
  failed: "Failed",
  past: "Past",
  archived: "Archived",
}

// Every stage a plan can be in, in the order the plan moves through them. The
// status filter lists these. "Past" and "Archived" are not here because their
// own toggles show or hide those plans.
export const filterablePlanSteps: PlanStep[] = [
  "started",
  "gathering_schedule",
  "schedule_collected",
  "schedule_confirmed",
  "gathering_draft",
  "draft_submitted",
  "approved",
  "failed",
]

export function planListStatusOf(plan: PlanListItem): PlanListStatus {
  if (plan.is_archived) {
    return "archived"
  }
  if (plan.is_past) {
    return "past"
  }
  return planStepOf(plan)
}

export function statusLabelFor(planListStatus: PlanListStatus): string {
  return statusLabelByPlanListStatus[planListStatus]
}

// True when the plan is drawn greyed out: archived and past plans are kept for
// reference but are no longer being worked on. Every view that greys a plan
// reads this, the list rows and the plan page alike, and `isPlanReadOnly` reads
// it too, so a greyed-out plan never takes a new message.
export function isPlanGreyedOut(plan: PlanListItem): boolean {
  return plan.is_archived || plan.is_past
}
