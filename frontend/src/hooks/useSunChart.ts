import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { getSunChart } from "../api/planClient.ts"
import type { SunChart } from "../api/types.ts"

type SunChartResult = {
  sunChart: SunChart | null
  errorMessage: string | null
  isLoading: boolean
}

type FinishedRead = {
  // Which request this result answers, so a result for an older plan or an
  // older schedule is never taken for the current one.
  requestKey: string
  sunChart: SunChart | null
  errorMessage: string | null
}

// Reads the sun chart for a plan. The chart depends on the approved place, the
// date, and the time window, so the caller passes `refreshKey`, a value that
// changes whenever one of those can have changed, and the chart is read again
// each time it changes. `isLoading` is true from that change until the answer
// arrives. A failed read leaves no chart and reports the error, so the screen
// never shows a chart for a place the plan no longer has.
export function useSunChart(planId: string, refreshKey: string): SunChartResult {
  const requestKey = `${planId}:${refreshKey}`
  const [finishedRead, setFinishedRead] = useState<FinishedRead | null>(null)

  useEffect(() => {
    const abortController = new AbortController()
    getSunChart(planId, abortController.signal)
      .then((sunChart) => {
        setFinishedRead({ requestKey, sunChart, errorMessage: null })
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setFinishedRead({
          requestKey,
          sunChart: null,
          errorMessage: errorText(error, "The sun chart could not be loaded."),
        })
      })
    return () => {
      abortController.abort()
    }
  }, [planId, requestKey])

  if (finishedRead === null || finishedRead.requestKey !== requestKey) {
    return { sunChart: null, errorMessage: null, isLoading: true }
  }
  return { sunChart: finishedRead.sunChart, errorMessage: finishedRead.errorMessage, isLoading: false }
}
