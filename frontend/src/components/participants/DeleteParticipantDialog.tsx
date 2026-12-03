import { deleteParticipant } from "../../api/participantClient.ts"
import type { Participant } from "../../api/participantTypes.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"
import { useSaveRequest } from "../../hooks/useSaveRequest.ts"
import { notifyParticipantsChanged } from "../../participantChanges.ts"
import { participantNameOf } from "../../participants/participantNames.ts"
import { ConfirmDialog } from "../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "../plans/planListParts.tsx"

type DeleteParticipantDialogProps = {
  participant: Participant
  // Called when the person cancels, and after the delete worked.
  onClose: () => void
}

// The sentence that says which plans the person will be removed from. Deleting a
// contact also removes them from every plan they are on, so the person is told
// before it happens, with the number.
function describePlanRemoval(planCount: number): string {
  if (planCount === 0) {
    return "They are not on any plans."
  }
  const planText = planCount === 1 ? "1 plan" : `${planCount} plans`
  return `They are on ${planText} and will be removed from all of them.`
}

// Asks the person to confirm deleting a contact. Archiving keeps the person on
// their plans, but a delete removes them from every plan, which cannot be undone,
// so the dialog says so and how many plans it affects. A failed delete shows the
// API's sentence in the dialog and leaves it open.
export function DeleteParticipantDialog({ participant, onClose }: DeleteParticipantDialogProps) {
  const showSnackbar = useShowSnackbar()
  const {
    isSaving: isDeleting,
    saveErrorMessage: deleteErrorMessage,
    save: submitDelete,
  } = useSaveRequest({ failureMessage: "The contact could not be deleted.", shouldStayDisabledAfterSuccess: true })
  const participantName = participantNameOf(participant)

  async function confirmDelete() {
    await submitDelete(async () => {
      await deleteParticipant(participant.participant_id)
      notifyParticipantsChanged()
      showSnackbar({ tone: "success", message: `${participantName} was deleted.` })
      onClose()
    })
  }

  return (
    <ConfirmDialog
      iconName="delete"
      iconWellClassName="bg-error/15 text-error"
      heading={`Delete ${participantName}?`}
      body={`${participantName} and their contact details will be deleted from your contacts and from all plans. ${describePlanRemoval(participant.plan_count)} This cannot be undone. To keep them on their plans, archive them instead.`}
      confirmLabel="Delete"
      confirmIconName="delete"
      confirmClassName={deleteConfirmButtonClassName}
      isConfirmPending={isDeleting}
      errorMessage={deleteErrorMessage}
      onCancel={onClose}
      onConfirm={() => void confirmDelete()}
    />
  )
}
