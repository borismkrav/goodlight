import { listPlans } from "./api/planClient.ts"
import type { PlanListItem } from "./api/types.ts"
import { subscribeToPlanListChanges } from "./planListChanges.ts"
import { readSelectedPersonId } from "./selectedPerson.ts"
import { createSharedResourceStore } from "./sharedResourceStore.ts"

// The one copy of the person's plan list. The left nav and the plans page both
// read it with `useSharedResource(planListStore)`, so a page change does not
// download the list again. It loads again only when a plan was added, renamed,
// archived, or deleted, which calls `notifyPlanListChanged`.
export const planListStore = createSharedResourceStore<PlanListItem[]>({
  loadResource: listPlans,
  readCurrentPersonId: readSelectedPersonId,
})

subscribeToPlanListChanges(() => {
  planListStore.invalidate()
})
