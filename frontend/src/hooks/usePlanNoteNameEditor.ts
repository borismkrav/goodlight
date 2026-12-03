import { renamePlanNote } from "../api/planNoteClient.ts"
import type { PlanNote, PlanNoteSummary } from "../api/planNoteTypes.ts"
import { useInlineNameEditor } from "./useInlineNameEditor.ts"

type PlanNoteNameEditorOptions = {
  planId: string
  planNotes: PlanNoteSummary[]
  onNoteRenamed: (renamedNote: PlanNote) => void
}

// Renames a note in place with the same behavior as renaming a session or a plan:
// Enter or leaving the field saves, Escape cancels, and a blank or unchanged
// name closes the editor without a request. Only the title is sent, through
// the route that ends in `/title`, so a rename cannot overwrite the content.
export function usePlanNoteNameEditor({ planId, planNotes, onNoteRenamed }: PlanNoteNameEditorOptions) {
  return useInlineNameEditor<PlanNote>({
    nameForId: (planNoteId) => planNotes.find((note) => note.plan_note_id === planNoteId)?.title ?? null,
    saveName: (planNoteId, title) => renamePlanNote(planId, planNoteId, title),
    onSaved: onNoteRenamed,
    saveFailureMessage: "The note name could not be saved.",
  })
}

export type PlanNoteNameEditor = ReturnType<typeof usePlanNoteNameEditor>
