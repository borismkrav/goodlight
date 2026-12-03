import { useShowSnackbar } from "../contexts/snackbarContext.ts"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import { deleteReference } from "../api/planReferenceClient.ts"
import { errorText } from "../api/apiClient.ts"
import { notifyPlanContentChanged } from "../planContentChanges.ts"
import { savePinToMoodboard } from "../moodboard/pinterestPinSaves.ts"

type PinSaveRequest = {
  planId: string
  pin: PinterestPin
  // The folder to file the picture in, or null for the unsorted pictures.
  planReferenceFolderId: string | null
  // Where the picture goes, in words, such as "Light" or "the mood board", for the notice.
  destinationName: string
}

// Returns the function that saves a Pinterest pin to a plan's mood board and
// tells the person how it went: a notice that it was saved, with an Undo button
// that deletes the new picture again, or the reason it was not saved, with a
// Retry button. The panel's right-click menu and a drop on the
// Moodboard tab both use it, so the two paths speak the same way. The work
// itself is in `savePinToMoodboard`, which also tracks the save in progress.
export function useSavePinterestPin() {
  const showSnackbar = useShowSnackbar()

  // Deletes the picture the save just made and reloads the plan's rows so the
  // board drops it. If the delete fails the picture is still on the board, so
  // the notice says so and offers Undo again.
  async function undoSave(planId: string, planReferenceId: string): Promise<void> {
    try {
      await deleteReference(planId, planReferenceId)
    } catch (error: unknown) {
      showSnackbar({
        tone: "error",
        message: errorText(error, "The picture could not be removed."),
        action: { label: "Retry", onClick: () => void undoSave(planId, planReferenceId) },
      })
      return
    } finally {
      notifyPlanContentChanged({ planId, changedContentKinds: ["references"] })
    }
    showSnackbar({ tone: "success", message: "Save undone." })
  }

  async function saveToMoodboard(request: PinSaveRequest): Promise<void> {
    const outcome = await savePinToMoodboard({
      planId: request.planId,
      pin: request.pin,
      planReferenceFolderId: request.planReferenceFolderId,
    })
    if (outcome.kind === "already-saving") {
      return
    }
    if (outcome.kind === "saved") {
      showSnackbar({
        tone: "success",
        message: `Saved to ${request.destinationName}.`,
        action: {
          label: "Undo",
          onClick: () => void undoSave(request.planId, outcome.savedReference.plan_reference_id),
        },
      })
      return
    }
    showSnackbar({
      tone: "error",
      message: outcome.failureMessage,
      action: { label: "Retry", onClick: () => void saveToMoodboard(request) },
    })
  }

  return saveToMoodboard
}
