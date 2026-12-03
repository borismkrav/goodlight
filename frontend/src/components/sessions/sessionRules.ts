import type { Session, Plan } from "../../api/types.ts"
import { isPlanGreyedOut } from "../plans/planStatusLabels.ts"

// A plan takes no new message when it is greyed out (archived, or its shoot is
// over), when its stage is `failed` (the plan stopped), or while its location
// search runs. The server rejects a message in each of these cases, so the
// reply box is hidden instead of letting the user type a message that fails.
// The search flag blocks every session of the plan, because the cards being built
// must not change under the user.
export function isPlanReadOnly(plan: Plan): boolean {
  return isPlanGreyedOut(plan) || plan.plan_status === "failed" || plan.location_search_in_progress
}

// Every session of a plan is the same kind of session, so one rule covers them all. A
// session takes a reply at every plan stage, because a message never changes the
// plan: Claude only proposes a schedule change and the user approves it. A session
// is read-only when its plan is read-only or the session itself is archived. A
// read-only session is shown greyed, like an archived plan, and has no reply box.
export function isSessionReadOnly(plan: Plan, session: Session): boolean {
  return isPlanReadOnly(plan) || session.is_archived
}
