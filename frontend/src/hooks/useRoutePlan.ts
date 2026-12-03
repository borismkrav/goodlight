import { useEffect, useState } from "react"
import { ApiError, errorText, isRequestCancelled } from "../api/apiClient.ts"
import { getPlan } from "../api/planClient.ts"
import type { Plan } from "../api/types.ts"

const LOCATION_SEARCH_POLL_INTERVAL_MS = 2000

type RoutePlanState = {
  // The plan id this state was loaded for, so a plan from the last screen is
  // never shown on the next one.
  planId: string | null
  plan: Plan | null
  loadErrorMessage: string | null
  // True when the server answered 404: the plan was deleted, or the link names
  // a plan that never existed. Trying again cannot help, so the page offers the
  // way back to the plans list instead of Retry.
  isPlanMissing: boolean
}

type RoutePlanOptions = {
  // False while the open session belongs to this plan: that session's own polling
  // already brings the newest plan, so a second poll would only repeat it.
  shouldPollDuringLocationSearch: boolean
}

// The plan whose page is on screen (`/plans/:planId`), or null on any other
// screen. The plan canvas draws it and the session panel scopes its "This Plan"
// filter and its History tab to it. Every change the panel makes to this plan
// comes back through `showPlan`, so the canvas and the panel always show the
// same plan. While a location search runs, the plan is read again every few
// seconds so the canvas sees the search finish.
export function useRoutePlan(routePlanId: string | null, { shouldPollDuringLocationSearch }: RoutePlanOptions) {
  const [routePlanState, setRoutePlanState] = useState<RoutePlanState>({
    planId: routePlanId,
    plan: null,
    loadErrorMessage: null,
    isPlanMissing: false,
  })
  const [loadAttempt, setLoadAttempt] = useState(0)
  if (routePlanState.planId !== routePlanId) {
    setRoutePlanState({ planId: routePlanId, plan: null, loadErrorMessage: null, isPlanMissing: false })
  }
  const plan = routePlanState.planId === routePlanId ? routePlanState.plan : null
  const isLocationSearchRunning = plan?.location_search_in_progress === true

  useEffect(() => {
    if (routePlanId === null) {
      return
    }
    const abortController = new AbortController()
    getPlan(routePlanId, abortController.signal)
      .then((loadedPlan) => {
        setRoutePlanState({ planId: routePlanId, plan: loadedPlan, loadErrorMessage: null, isPlanMissing: false })
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        const isPlanMissing = error instanceof ApiError && error.statusCode === 404
        setRoutePlanState({
          planId: routePlanId,
          plan: null,
          loadErrorMessage: isPlanMissing
            ? "This plan was deleted, or the link points to a plan that does not exist."
            : errorText(error, "The plan could not be loaded."),
          isPlanMissing,
        })
      })
    return () => {
      abortController.abort()
    }
  }, [routePlanId, loadAttempt])

  useEffect(() => {
    if (routePlanId === null || !isLocationSearchRunning || !shouldPollDuringLocationSearch) {
      return
    }
    const polledPlanId: string = routePlanId
    const abortController = new AbortController()
    const pollTimer = window.setTimeout(() => {
      getPlan(polledPlanId, abortController.signal)
        .then((polledPlan) => {
          setRoutePlanState({ planId: polledPlanId, plan: polledPlan, loadErrorMessage: null, isPlanMissing: false })
        })
        .catch(() => {
          // A failed poll is not shown. The next state change polls again.
        })
    }, LOCATION_SEARCH_POLL_INTERVAL_MS)
    return () => {
      abortController.abort()
      window.clearTimeout(pollTimer)
    }
  }, [routePlanId, isLocationSearchRunning, shouldPollDuringLocationSearch, plan])

  // Shows a newer copy of the plan on screen. A plan of another page is ignored.
  function showPlan(updatedPlan: Plan) {
    setRoutePlanState((currentState) =>
      currentState.planId === updatedPlan.plan_id
        ? { planId: currentState.planId, plan: updatedPlan, loadErrorMessage: null, isPlanMissing: false }
        : currentState,
    )
  }

  function retryLoadPlan() {
    setRoutePlanState({ planId: routePlanId, plan: null, loadErrorMessage: null, isPlanMissing: false })
    setLoadAttempt((attempt) => attempt + 1)
  }

  return {
    plan,
    loadErrorMessage: routePlanState.planId === routePlanId ? routePlanState.loadErrorMessage : null,
    isPlanMissing: routePlanState.planId === routePlanId && routePlanState.isPlanMissing,
    showPlan,
    retryLoadPlan,
  }
}

export type RoutePlan = ReturnType<typeof useRoutePlan>
