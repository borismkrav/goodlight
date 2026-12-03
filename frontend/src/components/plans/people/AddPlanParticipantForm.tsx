import { AnimatePresence } from "motion/react"
import { useRef, useState } from "react"
import type { AddPlanParticipantRequest, Participant } from "../../../api/participantTypes.ts"
import { useParticipants } from "../../../hooks/useParticipants.ts"
import { participantNameOf, sortParticipantsByName } from "../../../participants/participantNames.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { AnimatedHeight } from "../../AnimatedHeight.tsx"
import { Button } from "../../Button.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { ParticipantFormDialog } from "../../participants/ParticipantFormDialog.tsx"
import { AddPlanParticipantRow } from "./AddPlanParticipantRow.tsx"
import {
  describeWhyNothingCanBeAdded,
  isDraftBlank,
  isDraftComplete,
  type PlanParticipantDraft,
} from "./planParticipantDrafts.ts"
import { trimmedPlanRoleOf } from "./planRoles.ts"

type AddPlanParticipantFormProps = {
  // The contacts already on this plan, which are not offered again.
  participantIdsOnPlan: string[]
  // Puts all the contacts on the plan in one request. Resolves true when every
  // one was added, and false when none were, because the API adds the whole group
  // or nobody. The form calls it only with contacts that each have a non-blank role.
  onAddParticipants: (participants: AddPlanParticipantRequest[]) => Promise<boolean>
  onClose: () => void
}

const QUIET_TEXT_BUTTON_CLASS_NAME =
  "flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm px-3 text-label-lg text-primary transition-colors hover:bg-surface-container-high disabled:cursor-not-allowed disabled:opacity-60"

// The form behind the People tab's Add people button. It is a list of rows, and
// each row is one person: a contact picked from a dropdown, the role that person
// has on this shoot, and an X that removes the row. It opens with one row, and
// Add another person adds more, so a whole crew can be put on the plan at once.
// New contact creates a contact in a dialog and puts it in the first row that has
// no contact yet.
//
// Add to plan is greyed out until at least one row has both a contact and a role,
// and hovering it says what is missing (`describeWhyNothingCanBeAdded`). Pressing
// it sends every complete row to the API in one request, in the order the rows are
// on screen, so they are added together or not at all. Rows that are completely
// empty are skipped. A row that is only partly filled is not sent and stays in the
// form, and so does everything if the API refuses the request (the tab shows the
// API's reason), so nothing the person typed is lost. The rows that were added
// leave the form, and it closes once no partly filled row is left. Cancel closes
// it without adding anything. Contacts that are archived, already on this plan, or
// chosen in another row are not offered.
export function AddPlanParticipantForm({ participantIdsOnPlan, onAddParticipants, onClose }: AddPlanParticipantFormProps) {
  const { participants, loadErrorMessage } = useParticipants()
  const nextDraftNumberRef = useRef(1)
  const [drafts, setDrafts] = useState<PlanParticipantDraft[]>(() => [makeBlankDraft()])
  const [isAdding, setIsAdding] = useState(false)
  const [isCreatingContact, setIsCreatingContact] = useState(false)

  function makeBlankDraft(): PlanParticipantDraft {
    const draftNumber = nextDraftNumberRef.current
    nextDraftNumberRef.current += 1
    return { draftId: `draft-${draftNumber}`, participantId: "", role: "" }
  }

  const offeredParticipants = sortParticipantsByName(
    (participants ?? []).filter(
      (participant) => !participant.is_archived && !participantIdsOnPlan.includes(participant.participant_id),
    ),
  )

  function choosableParticipantsForRow(draft: PlanParticipantDraft): Participant[] {
    const participantIdsChosenInOtherRows = drafts
      .filter((otherDraft) => otherDraft.draftId !== draft.draftId)
      .map((otherDraft) => otherDraft.participantId)
    return offeredParticipants.filter((participant) => !participantIdsChosenInOtherRows.includes(participant.participant_id))
  }

  function nameOfParticipantById(participantId: string): string {
    const participant = (participants ?? []).find((candidate) => candidate.participant_id === participantId)
    return participant === undefined ? "this person" : participantNameOf(participant)
  }

  function changeDraft(draftId: string, change: Partial<Omit<PlanParticipantDraft, "draftId">>) {
    setDrafts((currentDrafts) =>
      currentDrafts.map((draft) => (draft.draftId === draftId ? { ...draft, ...change } : draft)),
    )
  }

  function addBlankRow() {
    setDrafts((currentDrafts) => [...currentDrafts, makeBlankDraft()])
  }

  // The form always keeps one row, so removing the only row empties it instead.
  function removeRow(draftId: string) {
    setDrafts((currentDrafts) =>
      currentDrafts.length === 1 ? [makeBlankDraft()] : currentDrafts.filter((draft) => draft.draftId !== draftId),
    )
  }

  function putCreatedContactInFirstEmptyRow(createdParticipant: Participant) {
    const firstRowWithoutContact = drafts.find((draft) => draft.participantId === "")
    if (firstRowWithoutContact === undefined) {
      setDrafts((currentDrafts) => [
        ...currentDrafts,
        { ...makeBlankDraft(), participantId: createdParticipant.participant_id },
      ])
    } else {
      changeDraft(firstRowWithoutContact.draftId, { participantId: createdParticipant.participant_id })
    }
  }

  const reasonNothingCanBeAdded = describeWhyNothingCanBeAdded(drafts, nameOfParticipantById)

  async function addCompleteRowsToPlan() {
    const completeDrafts = drafts.filter(isDraftComplete)
    if (completeDrafts.length === 0) {
      return
    }
    setIsAdding(true)
    const wereAdded = await onAddParticipants(
      completeDrafts.map((draft) => ({ participant_id: draft.participantId, plan_role: trimmedPlanRoleOf(draft.role) })),
    )
    setIsAdding(false)
    if (!wereAdded) {
      return
    }
    const draftsLeftInForm = drafts.filter((draft) => !isDraftComplete(draft))
    if (draftsLeftInForm.every(isDraftBlank)) {
      onClose()
      return
    }
    setDrafts(draftsLeftInForm)
  }

  return (
    <div className="rounded-shape-md border border-surface-container-high/60 bg-surface-container-low p-5 shadow-raised">
      <AnimatedHeight>
        <form
          className="flex flex-col"
          onSubmit={(submitEvent) => {
            submitEvent.preventDefault()
            void addCompleteRowsToPlan()
          }}
        >
          {loadErrorMessage === null ? null : (
            <div className="pb-4">
              <ErrorMessage message={loadErrorMessage} />
            </div>
          )}
          <div className="flex flex-col gap-3">
            {drafts.map((draft) => (
              <AddPlanParticipantRow
                key={draft.draftId}
                participantId={draft.participantId}
                role={draft.role}
                choosableParticipants={choosableParticipantsForRow(draft)}
                isDisabled={isAdding}
                onParticipantChange={(participantId) => changeDraft(draft.draftId, { participantId })}
                onRoleChange={(role) => changeDraft(draft.draftId, { role })}
                onRemove={() => removeRow(draft.draftId)}
              />
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 pt-4">
            <div className="flex flex-wrap items-center gap-1">
              <Button type="button" disabled={isAdding} className={QUIET_TEXT_BUTTON_CLASS_NAME} onClick={addBlankRow}>
                <MaterialIcon size="md" name="add" />
                Add another person
              </Button>
              <Button
                type="button"
                disabled={isAdding}
                className={QUIET_TEXT_BUTTON_CLASS_NAME}
                onClick={() => setIsCreatingContact(true)}
              >
                <MaterialIcon size="md" name="person_add" />
                New contact
              </Button>
            </div>
            <div className="flex items-center gap-3">
              <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onClose}>
                Cancel
              </Button>
              <HoverTooltip label={reasonNothingCanBeAdded ?? ""} isDisabled={reasonNothingCanBeAdded === null}>
                <Button
                  type="submit"
                  disabled={isAdding || reasonNothingCanBeAdded !== null}
                  className={PRIMARY_BUTTON_CLASS_NAME}
                >
                  Add to plan
                </Button>
              </HoverTooltip>
            </div>
          </div>
        </form>
      </AnimatedHeight>
      <AnimatePresence>
        {isCreatingContact ? (
          <ParticipantFormDialog
            key="creating-contact"
            participantToEdit={null}
            onClose={() => setIsCreatingContact(false)}
            onSaved={(createdParticipant) => {
              setIsCreatingContact(false)
              putCreatedContactInFirstEmptyRow(createdParticipant)
            }}
          />
        ) : null}
      </AnimatePresence>
    </div>
  )
}
