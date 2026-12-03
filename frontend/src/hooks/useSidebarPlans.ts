import type { PlanListItem } from "../api/types.ts"
import { planListStore } from "../planListStore.ts"
import { useSharedResource } from "./useSharedResource.ts"

// One shared empty list, so the sidebar gets the same array on every render
// while the plans load or when they could not be loaded.
const NO_SIDEBAR_PLANS: PlanListItem[] = []

// The plans the sidebar lists. They come from the shared plan list, which loads
// once and again only when a plan changes, so moving between pages does not
// download it. The sidebar shows no plans while they load or when loading fails.
export function useSidebarPlans(): PlanListItem[] {
  const { data: planList } = useSharedResource(planListStore)
  return planList ?? NO_SIDEBAR_PLANS
}
