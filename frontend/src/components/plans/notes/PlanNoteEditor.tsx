import { useEffect } from "react"
import { MAX_NOTE_TEXT_LENGTH, type PlanNote } from "../../../api/planNoteTypes.ts"
import { useShowSnackbar } from "../../../contexts/snackbarContext.ts"
import { formatInstantClock } from "../../../dateFormat.ts"
import { usePlanNote, type PlanNoteSaveStatus } from "../../../hooks/usePlanNote.ts"
import { ChangedElsewhereNotice } from "../../ChangedElsewhereNotice.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { PlanRichTextEditor } from "./PlanRichTextEditor.tsx"

function savedTimeLabelOf(updatedAt: string): string {
  const savedTime = formatInstantClock(new Date(updatedAt))
  return `Saved at ${savedTime}`
}

type SaveStatusLineProps = {
  saveStatus: PlanNoteSaveStatus
  hasUnsavedChange: boolean
  updatedAt: string | null
}

// The line under the editor that says whether the latest words are stored.
function SaveStatusLine({ saveStatus, hasUnsavedChange, updatedAt }: SaveStatusLineProps) {
  let saveStatusLabel = "Not saved yet"
  if (saveStatus === "saving") {
    saveStatusLabel = "Saving…"
  } else if (saveStatus === "error" || saveStatus === "changedElsewhere") {
    saveStatusLabel = "Not saved"
  } else if (hasUnsavedChange) {
    saveStatusLabel = "Unsaved changes"
  } else if (updatedAt !== null) {
    saveStatusLabel = savedTimeLabelOf(updatedAt)
  }
  return (
    <span aria-live="polite" className="flex items-center gap-2 text-label-md text-outline">
      <MaterialIcon size="sm" name={saveStatus === "saving" ? "sync" : "cloud_done"} />
      {saveStatusLabel}
    </span>
  )
}

type PlanNoteEditorProps = {
  planId: string
  planNoteId: string
  // Called with the stored note after every save, so the rail can show the new preview.
  onNoteStored: (storedNote: PlanNote) => void
  // True while this note is being deleted, so closing the editor does not save
  // words that are still waiting into a note that is about to be gone.
  shouldDiscardUnsentChange: boolean
  // True for a note the person just created, so the keyboard focus moves into it.
  isFocusedOnOpen: boolean
}

// The open note: loads it, shows the toolbar and the editor, and saves what is
// typed a moment after the last keystroke, so there is no Save button. The tab
// gives this component the note's id as its `key`, so opening another note
// builds a new editor, and the one being closed sends any words still waiting
// to be saved as it unmounts. Words that never reached the server are put back
// from this browser when the note opens (`usePlanNote`). When another tab saved
// the note first, `ChangedElsewhereNotice` lets the person pick which version
// stays, instead of one tab silently erasing the other's words.
export function PlanNoteEditor({
  planId,
  planNoteId,
  onNoteStored,
  shouldDiscardUnsentChange,
  isFocusedOnOpen,
}: PlanNoteEditorProps) {
  const {
    loadedNote,
    initialContentJson,
    wasRestoredFromBrowser,
    loadErrorMessage,
    updatedAt,
    saveStatus,
    saveErrorMessage,
    hasUnsavedChange,
    isResolvingChange,
    changeDraft,
    retryLoad,
    retrySave,
    loadNewerVersion,
    keepMyVersion,
  } = usePlanNote({ planId, planNoteId, onNoteStored, shouldDiscardUnsentChange })
  const showSnackbar = useShowSnackbar()

  // Words typed before the page closed (or with no connection) come back from
  // this browser's storage. Say so once, so the person knows why the text is
  // not the one the server stored, and that it is being saved now.
  useEffect(() => {
    if (wasRestoredFromBrowser) {
      showSnackbar({ tone: "success", message: "Brought back the words you typed before the page closed. Saving them now." })
    }
  }, [wasRestoredFromBrowser, showSnackbar])

  if (loadedNote === null) {
    return loadErrorMessage === null ? (
      <p className="text-body-md text-outline">Loading the note…</p>
    ) : (
      <ErrorMessage message={loadErrorMessage} onRetry={retryLoad} />
    )
  }

  return (
    <div className="flex flex-col gap-3">
      {saveErrorMessage === null || saveStatus !== "error" ? null : (
        <ErrorMessage message={saveErrorMessage} onRetry={retrySave} />
      )}
      {saveErrorMessage === null || saveStatus !== "changedElsewhere" ? null : (
        <ChangedElsewhereNotice
          message={saveErrorMessage}
          onLoadNewerVersion={loadNewerVersion}
          onKeepMyVersion={() => void keepMyVersion()}
          isBusy={isResolvingChange}
        />
      )}
      <PlanRichTextEditor
        namespace="PlanNote"
        initialEditorState={initialContentJson}
        ariaLabel="Note text"
        placeholder="Write your note. Use # for a heading, - for a list, or [] for a checklist."
        minHeightClassName="min-h-64"
        maxCharacters={MAX_NOTE_TEXT_LENGTH}
        cardClassName="shadow-raised"
        footer={<SaveStatusLine saveStatus={saveStatus} hasUnsavedChange={hasUnsavedChange} updatedAt={updatedAt} />}
        onContentChange={(contentJson, contentText) => changeDraft({ contentJson, contentText })}
        isFocusedOnOpen={isFocusedOnOpen}
      />
    </div>
  )
}
