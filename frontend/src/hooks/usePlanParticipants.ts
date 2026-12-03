import { addPlanParticipants, changePlanParticipantRole, listPlanParticipants, removePlanParticipant } from "../api/planParticipantClient.ts"
import type { AddPlanParticipantRequest } from "../api/participantTypes.ts"
import { notifyParticipantsChanged } from "../participantChanges.ts"
import { useLoadedPlanContent, usePlanContentChange } from "../planContentChanges.ts"

const LOAD_FAILURE_MESSAGE = "The people on this plan could not be loaded."

// The people on one plan, in the order they were added, archived contacts
// included. Null while the list loads. `loadErrorMessage` is set when the list
// could not be read, and `actionErrorMessage` when an add, a role change, or a
// removal failed. It keeps the API's own sentence, such as "This person is
// already on the plan.", because the person can act on it.
//
// Each change tells the contact list too (`notifyParticipantsChanged`), because
// the picker must stop offering someone who was just added, and the Contacts
// page shows how many plans each contact is on.
export function usePlanParticipants(planId: string) {
  const { content: planParticipants, loadErrorMessage } = useLoadedPlanContent(
    planId,
    "participants",
    listPlanParticipants,
    LOAD_FAILURE_MESSAGE,
  )
  const { actionErrorMessage, runChange } = usePlanContentChange(planId, "participants")

  // Adds everyone in one request. Resolves true when all of them were added,
  // and false when none were, because the API adds the whole group or nobody.
  async function addParticipants(participants: AddPlanParticipantRequest[]): Promise<boolean> {
    const wereAdded = await runChange(
      () => addPlanParticipants(planId, { participants }),
      "The people could not be added.",
    )
    notifyParticipantsChanged()
    return wereAdded
  }

  function changeRole(planParticipantId: string, planRole: string): Promise<boolean> {
    return runChange(
      () => changePlanParticipantRole(planId, planParticipantId, planRole),
      "The role could not be changed.",
    )
  }

  async function removeParticipant(planParticipantId: string): Promise<boolean> {
    const wasRemoved = await runChange(
      () => removePlanParticipant(planId, planParticipantId),
      "The person could not be removed.",
    )
    notifyParticipantsChanged()
    return wasRemoved
  }

  return { planParticipants, loadErrorMessage, actionErrorMessage, addParticipants, changeRole, removeParticipant }
}

// The number the People tab's chip shows: everyone on the plan. Null while it
// loads, so the chip is not drawn with a wrong number.
export function usePlanParticipantCount(planId: string): number | null {
  const { content: planParticipants } = useLoadedPlanContent(planId, "participants", listPlanParticipants, LOAD_FAILURE_MESSAGE)
  return planParticipants === null ? null : planParticipants.length
}
