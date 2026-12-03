import { useState } from "react"
import { errorText, isChangedElsewhereError } from "../api/apiClient.ts"
import { getPlan, setPlanDescription } from "../api/planClient.ts"
import type { Plan, PlanDescriptionUpdate } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { useSaveRequest } from "./useSaveRequest.ts"

// Saves a plan's description when the person presses Save. The editor stays open
// until the server accepts the text, so a failed save keeps the person's words.
// The plan the server returns goes to `showUpdatedPlan`, which puts it where the
// page and the session panel share it. While a save is running a second one is
// refused, so a double click cannot send the same text twice.
//
// Each save names the description revision the editor opened. When another tab
// or window saved the description in between, the server answers 409 and
// `isChangedElsewhere` turns true, so the editor can offer to load the newer
// version or keep the person's own instead of silently replacing either.
export function usePlanDescriptionSave(planId: string) {
  const { showUpdatedPlan } = useSessionPanel()
  const { isSaving, saveErrorMessage, save, clearSaveErrorMessage } = useSaveRequest({
    failureMessage: "The description could not be saved.",
  })
  const [isChangedElsewhere, setIsChangedElsewhere] = useState(false)
  const [isLoadingLatestPlan, setIsLoadingLatestPlan] = useState(false)
  const [loadLatestErrorMessage, setLoadLatestErrorMessage] = useState<string | null>(null)

  // Resolves to true when the description was stored, so the caller knows when
  // to leave edit mode.
  function saveDescription(planDescriptionUpdate: PlanDescriptionUpdate): Promise<boolean> {
    setIsChangedElsewhere(false)
    return save(async () => {
      try {
        showUpdatedPlan(await setPlanDescription(planId, planDescriptionUpdate))
      } catch (error: unknown) {
        setIsChangedElsewhere(isChangedElsewhereError(error))
        throw error
      }
    })
  }

  // Reads the plan as it is stored now and shares it with the page, so the
  // editor can start again from the other tab's description or save over it.
  // Resolves to null when the plan could not be read; the reason is then in
  // `loadLatestErrorMessage`.
  async function loadLatestPlan(): Promise<Plan | null> {
    setIsLoadingLatestPlan(true)
    setLoadLatestErrorMessage(null)
    try {
      const latestPlan = await getPlan(planId)
      showUpdatedPlan(latestPlan)
      setIsChangedElsewhere(false)
      clearSaveErrorMessage()
      return latestPlan
    } catch (error: unknown) {
      setLoadLatestErrorMessage(errorText(error, "The plan could not be loaded."))
      return null
    } finally {
      setIsLoadingLatestPlan(false)
    }
  }

  return {
    isSaving: isSaving || isLoadingLatestPlan,
    saveErrorMessage: loadLatestErrorMessage ?? saveErrorMessage,
    isChangedElsewhere,
    saveDescription,
    loadLatestPlan,
  }
}
