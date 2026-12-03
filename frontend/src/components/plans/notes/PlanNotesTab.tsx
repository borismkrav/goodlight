import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import type { PlanNoteSummary } from "../../../api/planNoteTypes.ts"
import { usePlanNoteNameEditor } from "../../../hooks/usePlanNoteNameEditor.ts"
import { usePlanNotes } from "../../../hooks/usePlanNotes.ts"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { AnimatedNoteIllustration } from "./AnimatedNoteIllustration.tsx"
import { PlanNoteEditor } from "./PlanNoteEditor.tsx"
import { PlanNoteRail } from "./PlanNoteRail.tsx"

// The address parameter that holds the open note, as in
// `/plans/abc/notes?note=<id>`, so a reload or a shared link opens the same note.
const OPEN_NOTE_PARAMETER = "note"

// The Notes tab: every note the person keeps on this plan, open at any time,
// before or after the shoot. The list of notes is on the left, like the session
// rail, with a New note button, and the open note's editor fills the rest.
// The open note is in the address, and when the address names no note, or one
// that was deleted, the newest note opens. A note saves itself a moment after
// the last keystroke, so there is no Save button.
export function PlanNotesTab() {
  const { plan } = usePlanSectionContext()
  const { planNotes, loadErrorMessage, isCreatingNote, createErrorMessage, createNote, removeNote, showStoredNote } =
    usePlanNotes(plan.plan_id)
  const nameEditor = usePlanNoteNameEditor({
    planId: plan.plan_id,
    planNotes: planNotes ?? [],
    onNoteRenamed: showStoredNote,
  })
  const [searchParameters, setSearchParameters] = useSearchParams()
  const [noteAskingToDelete, setNoteAskingToDelete] = useState<PlanNoteSummary | null>(null)
  const [isDeletePending, setIsDeletePending] = useState(false)
  const [deleteErrorMessage, setDeleteErrorMessage] = useState<string | null>(null)
  // The note New note just created. Its editor takes the keyboard focus, so the
  // focus does not stay on New note, where a typed space would create another note.
  const [createdNoteId, setCreatedNoteId] = useState<string | null>(null)

  const noteIdInAddress = searchParameters.get(OPEN_NOTE_PARAMETER)
  const addressNoteExists = (planNotes ?? []).some((note) => note.plan_note_id === noteIdInAddress)
  const newestNoteId = planNotes === null || planNotes.length === 0 ? null : planNotes[0].plan_note_id
  const openNoteId = addressNoteExists ? noteIdInAddress : newestNoteId

  function openNote(planNoteId: string) {
    setSearchParameters({ [OPEN_NOTE_PARAMETER]: planNoteId }, { replace: true })
  }

  async function createAndOpenNote() {
    const createdNote = await createNote()
    if (createdNote !== null) {
      setCreatedNoteId(createdNote.plan_note_id)
      openNote(createdNote.plan_note_id)
    }
  }

  function closeDeleteDialog() {
    setNoteAskingToDelete(null)
    setDeleteErrorMessage(null)
  }

  async function confirmDeleteNote() {
    if (noteAskingToDelete === null) {
      return
    }
    setIsDeletePending(true)
    const failureMessage = await removeNote(noteAskingToDelete.plan_note_id)
    setIsDeletePending(false)
    if (failureMessage === null) {
      closeDeleteDialog()
      return
    }
    setDeleteErrorMessage(failureMessage)
  }

  const planHasNoNotes = planNotes !== null && planNotes.length === 0

  return (
    <div className="flex flex-col gap-6">
      <PlanSectionHeader
        description="Ideas, plans, and what you learned, for before the shoot, on the day, and after it. Your words save themselves."
      />
      <div className="layout-grid">
        <div className="col-span-4 page-medium:col-span-3">
          <PlanNoteRail
            planNotes={planNotes}
            listErrorMessage={loadErrorMessage}
            selectedNoteId={openNoteId}
            nameEditor={nameEditor}
            creation={{ isCreating: isCreatingNote, errorMessage: createErrorMessage }}
            onSelectNote={openNote}
            onCreateNote={() => void createAndOpenNote()}
            onRequestDeleteNote={setNoteAskingToDelete}
          />
        </div>
        <div className="col-span-4 min-w-0 page-medium:col-span-5 page-expanded:col-span-9">
          {openNoteId === null ? null : (
            <PlanNoteEditor
              key={openNoteId}
              planId={plan.plan_id}
              planNoteId={openNoteId}
              onNoteStored={showStoredNote}
              shouldDiscardUnsentChange={noteAskingToDelete?.plan_note_id === openNoteId}
              isFocusedOnOpen={openNoteId === createdNoteId}
            />
          )}
          {planHasNoNotes ? (
            <div className="flex items-center justify-center rounded-shape-md border border-dashed border-surface-container-high px-6 py-10">
              <AnimatedNoteIllustration className="size-56" />
            </div>
          ) : null}
        </div>
      </div>
      {noteAskingToDelete === null ? null : (
        <ConfirmDialog
          iconName="delete_forever"
          iconWellClassName="bg-error/15 text-error"
          heading="Delete note?"
          body={
            <>
              <span className="block">This action cannot be undone.</span>
              <span className="mt-4 block">
                Are you sure you want to delete{" "}
                <strong className="font-semibold text-on-surface">
                  {noteAskingToDelete.title === "" ? "this untitled note" : noteAskingToDelete.title}
                </strong>
                ?
              </span>
            </>
          }
          confirmLabel="Delete note"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeletePending}
          errorMessage={deleteErrorMessage}
          onCancel={closeDeleteDialog}
          onConfirm={() => void confirmDeleteNote()}
        />
      )}
    </div>
  )
}
