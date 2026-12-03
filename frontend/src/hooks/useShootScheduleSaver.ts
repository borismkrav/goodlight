import { editShootSchedule } from "../api/planClient.ts"
import type { ShootScheduleEdit } from "../api/types.ts"
import { useSessionPanel } from "../contexts/sessionPanelContext.ts"
import { CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE, notifyPlanContentChanged } from "../planContentChanges.ts"
import { useSaveRequest } from "./useSaveRequest.ts"

// Saves a change of the shoot date or time from the Overview tab. The server
// adds a new schedule version and returns the plan, and the session panel is told
// about it, so the page, the session rail, and the sidebar all show the new
// schedule at once, the same way a plan rename does. While a save is running a
// second one is refused, so a double click cannot send the same change twice. A
// failed save keeps the reason in `saveErrorMessage`, such as "That date and
// time are already over", for the panel to show, and the panel stays open so the
// person can correct it.
export function useShootScheduleSaver(planId: string) {
  const { showUpdatedPlan } = useSessionPanel()
  const { isSaving, saveErrorMessage, save, clearSaveErrorMessage } = useSaveRequest({
    failureMessage: "The shoot schedule could not be saved.",
  })

  // Resolves true when the change was saved, so the panel can close.
  function saveShootScheduleEdit(shootScheduleEdit: ShootScheduleEdit): Promise<boolean> {
    return save(async () => {
      const updatedPlan = await editShootSchedule(planId, shootScheduleEdit)
      showUpdatedPlan(updatedPlan)
      // A new time window clears the time of every shot that is now outside it,
      // and moves the schedule's blocks, so the shots and the schedule load again.
      notifyPlanContentChanged({ planId, changedContentKinds: CONTENT_KINDS_CHANGED_BY_SHOOT_SCHEDULE })
    })
  }

  return { isSaving, saveErrorMessage, saveShootScheduleEdit, clearSaveErrorMessage }
}
