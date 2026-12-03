import { useState } from "react"
import { errorText } from "../api/apiClient.ts"
import { createPlanNote, deletePlanNote, listPlanNotes } from "../api/planNoteClient.ts"
import type { PlanNote, PlanNoteSummary } from "../api/planNoteTypes.ts"
import { notifyPlanContentChanged, useLoadedPlanContent } from "../planContentChanges.ts"

// How many characters of a note's text the rail previews. It is the same number
// the server cuts `preview_text` at, so a row looks the same before and after
// a reload.
const PREVIEW_CHARACTER_COUNT = 200

const LOAD_FAILURE_MESSAGE = "The notes could not be loaded."

// The rail row a stored note turns into.
function summaryOfNote(planNote: PlanNote): PlanNoteSummary {
  return {
    plan_note_id: planNote.plan_note_id,
    title: planNote.title,
    preview_text: planNote.content_text.slice(0, PREVIEW_CHARACTER_COUNT),
    created_at: planNote.created_at,
    updated_at: planNote.updated_at,
  }
}

// The notes of one plan and the changes the rail makes. The list is newest
// first, the same order the server returns, so a new note is put on top.
// Creating and deleting tell the notifier, so the tab bar's count follows.
// `showStoredNote` puts a stored note's title, preview, and time on its row,
// and is what a rename and each autosave call.
export function usePlanNotes(planId: string) {
  const {
    content: planNotes,
    setContent: setPlanNotes,
    loadErrorMessage,
  } = useLoadedPlanContent(planId, "notes", listPlanNotes, LOAD_FAILURE_MESSAGE)
  const [isCreatingNote, setIsCreatingNote] = useState(false)
  const [createErrorMessage, setCreateErrorMessage] = useState<string | null>(null)

  // Resolves to the new note so the tab can open it, or null when the server
  // refused, with the reason in `createErrorMessage`.
  async function createNote(): Promise<PlanNote | null> {
    setIsCreatingNote(true)
    setCreateErrorMessage(null)
    try {
      const createdNote = await createPlanNote(planId)
      setPlanNotes((currentNotes) => [summaryOfNote(createdNote), ...(currentNotes ?? [])])
      notifyPlanContentChanged({ planId, changedContentKinds: ["notes"] })
      return createdNote
    } catch (error: unknown) {
      setCreateErrorMessage(errorText(error, "The note could not be added."))
      return null
    } finally {
      setIsCreatingNote(false)
    }
  }

  // Resolves to the error sentence to show in the delete dialog, or null when
  // the note was deleted.
  async function removeNote(planNoteId: string): Promise<string | null> {
    try {
      await deletePlanNote(planId, planNoteId)
      setPlanNotes((currentNotes) => (currentNotes ?? []).filter((note) => note.plan_note_id !== planNoteId))
      notifyPlanContentChanged({ planId, changedContentKinds: ["notes"] })
      return null
    } catch (error: unknown) {
      return errorText(error, "The note could not be deleted.")
    }
  }

  function showStoredNote(storedNote: PlanNote) {
    setPlanNotes((currentNotes) =>
      (currentNotes ?? []).map((note) =>
        note.plan_note_id === storedNote.plan_note_id ? summaryOfNote(storedNote) : note,
      ),
    )
  }

  return {
    planNotes,
    loadErrorMessage,
    isCreatingNote,
    createErrorMessage,
    createNote,
    removeNote,
    showStoredNote,
  }
}

// The number the Notes tab's chip shows: every note of the plan. Null while it
// loads, so the chip is not drawn with a wrong number.
export function usePlanNoteCount(planId: string): number | null {
  const { content: planNotes } = useLoadedPlanContent(planId, "notes", listPlanNotes, LOAD_FAILURE_MESSAGE)
  return planNotes === null ? null : planNotes.length
}
