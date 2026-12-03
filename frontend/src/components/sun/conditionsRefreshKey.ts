import type { Plan } from "../../api/types.ts"

// A value that changes whenever the approved place or the schedule can have
// changed, because the plan then carries a new pairing id. The sun chart and
// the weather chart both read again when it changes, and the scrubber time
// resets with them.
export function conditionsRefreshKeyOf(plan: Plan): string {
  return `${plan.shoot_schedule_location_id}:${plan.shoot_schedule_id}:${plan.location_approved_at ?? ""}`
}
