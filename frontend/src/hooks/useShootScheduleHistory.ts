import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { listShootScheduleLocations } from "../api/planClient.ts"
import type { ShootScheduleLocationEntry } from "../api/types.ts"

type ShootScheduleHistoryResult = {
  entries: ShootScheduleLocationEntry[]
  errorMessage: string | null
}

// Reads the plan's history of confirmed schedules and their locations. The
// history changes whenever the plan moves to another version, so the caller
// passes `refreshKey`, a value that changes with the current pairing and the
// plan's stage, and the list is read again each time it changes. A failed read
// leaves the last list in place and reports the error. With no plan on screen
// (`planId` is null) nothing is read and the list is empty.
export function useShootScheduleHistory(planId: string | null, refreshKey: string): ShootScheduleHistoryResult {
  const [result, setResult] = useState<ShootScheduleHistoryResult>({ entries: [], errorMessage: null })
  const [resultPlanId, setResultPlanId] = useState(planId)
  if (resultPlanId !== planId) {
    setResultPlanId(planId)
    setResult({ entries: [], errorMessage: null })
  }

  useEffect(() => {
    if (planId === null) {
      return
    }
    const abortController = new AbortController()
    listShootScheduleLocations(planId, abortController.signal)
      .then((entries) => {
        setResult({ entries, errorMessage: null })
      })
      .catch((error: unknown) => {
        if (isRequestCancelled(error)) {
          return
        }
        setResult((previousResult) => ({
          entries: previousResult.entries,
          errorMessage: errorText(error, "The version history could not be loaded."),
        }))
      })
    return () => {
      abortController.abort()
    }
  }, [planId, refreshKey])

  return result
}
