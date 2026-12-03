import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { getShootDay } from "../api/timelineClient.ts"
import type { ShootDay } from "../api/timelineTypes.ts"

type ShootDayResult = {
  shootDay: ShootDay | null
  // Why there is no day to draw, such as "Approve a location first", or null.
  unavailableMessage: string | null
  isLoading: boolean
}

type FinishedRead = {
  // Which request this result answers, so a result for an older plan or an
  // older schedule is never taken for the current one.
  requestKey: string
  shootDay: ShootDay | null
  unavailableMessage: string | null
}

// Reads every sun event of the plan's shoot date, for the Day tab's strip. The
// day depends on the approved place, the date, and the time window, so the
// caller passes `refreshKey`, a value that changes whenever one of those can
// have changed, and the day is read again each time it changes. A plan with no
// approved location, date, or window gets the server's reason in
// `unavailableMessage`, so the tab can say why it has no strip.
export function useShootDay(planId: string, refreshKey: string): ShootDayResult {
  const requestKey = `${planId}:${refreshKey}`
  const [finishedRead, setFinishedRead] = useState<FinishedRead | null>(null)

  useEffect(() => {
    const abortController = new AbortController()
    getShootDay(planId, abortController.signal)
      .then((shootDay) => {
        setFinishedRead({ requestKey, shootDay, unavailableMessage: null })
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setFinishedRead({
          requestKey,
          shootDay: null,
          unavailableMessage: errorText(error, "The shoot day could not be loaded."),
        })
      })
    return () => {
      abortController.abort()
    }
  }, [planId, requestKey])

  if (finishedRead === null || finishedRead.requestKey !== requestKey) {
    return { shootDay: null, unavailableMessage: null, isLoading: true }
  }
  return {
    shootDay: finishedRead.shootDay,
    unavailableMessage: finishedRead.unavailableMessage,
    isLoading: false,
  }
}
