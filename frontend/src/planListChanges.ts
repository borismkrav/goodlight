// The plans page and the sidebar share one copy of the plan list, kept in
// `planListStore.ts`. A delete on the page calls `notifyPlanListChanged`, and
// the store loads the list again, so the removed plan does not stay in the
// rail. The session panel and the same-day warning subscribe here as well.

import { createChangeNotifier } from "./changeNotifier.ts"

const planListChangeNotifier = createChangeNotifier()

export const subscribeToPlanListChanges = planListChangeNotifier.subscribe

export function notifyPlanListChanged() {
  planListChangeNotifier.notify()
}
