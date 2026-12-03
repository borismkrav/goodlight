import type { PlanListItem, PlanStep } from "./types.ts"

// Derive the screen step of a plan from the three things that decide it: the
// stage on the plan, the status of the current schedule version, and whether a
// location card search is running for the current pairing. The server stores
// the stage and the schedule status separately. The screens still pick a layout
// from one value, so this is the single place that turns the stored fields into it.
export function planStepOf(plan: PlanListItem): PlanStep {
  if (plan.plan_status === "shoot_schedule") {
    if (plan.shoot_schedule_status === "gathering_schedule" || plan.shoot_schedule_status === "schedule_collected") {
      return plan.shoot_schedule_status
    }
    return "started"
  }
  if (plan.plan_status === "location_scouting") {
    return plan.location_search_in_progress ? "gathering_draft" : "schedule_confirmed"
  }
  return plan.plan_status
}

// Once the user approves a location card, or confirms a schedule that names a
// landmark, the plan has an approved location on its current pairing, which the
// plan row carries as `location_approved_at`. The conditions tab swaps its
// placeholder for the sun panels at that moment, and Claude's shot suggestions
// start, so they read this one rule.
export function planHasApprovedLocation(plan: PlanListItem): boolean {
  return plan.shoot_location !== null && plan.location_approved_at !== null
}
