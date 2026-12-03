import { useEffect, useState } from "react"
import { isRequestCancelled } from "../api/apiClient.ts"
import { listSameDayPlans } from "../api/planClient.ts"
import type { Plan, SameDayPlan } from "../api/types.ts"
import { subscribeToPlanListChanges } from "../planListChanges.ts"

// The person's other confirmed shoots on the day this plan is set for, loaded
// again when the plan's day changes, when the plan becomes confirmed, and when
// any plan is archived or deleted, because that can free the day. The list is
// only a warning, so a failed request leaves it empty instead of showing an
// error beside a schedule that is otherwise fine.
export function useSameDayPlans(plan: Plan): SameDayPlan[] {
  const [sameDayPlans, setSameDayPlans] = useState<SameDayPlan[]>([])
  const [planListGeneration, setPlanListGeneration] = useState(0)
  const planId = plan.plan_id
  const shootDate = plan.shoot_schedule?.shoot_date ?? null
  const scheduleStatus = plan.shoot_schedule_status

  useEffect(() => {
    return subscribeToPlanListChanges(() => {
      setPlanListGeneration((generation) => generation + 1)
    })
  }, [])

  useEffect(() => {
    if (shootDate === null) {
      setSameDayPlans([])
      return
    }
    const abortController = new AbortController()
    listSameDayPlans(planId, abortController.signal)
      .then(setSameDayPlans)
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setSameDayPlans([])
        }
      })
    return () => {
      abortController.abort()
    }
  }, [planId, shootDate, scheduleStatus, planListGeneration])

  return sameDayPlans
}
