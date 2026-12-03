import { useCallback, useEffect, useRef, useState } from "react"
import { ApiError, errorText, isChangedElsewhereError, isRequestCancelled } from "../api/apiClient.ts"
import { getPlanNote, savePlanNoteContent } from "../api/planNoteClient.ts"
import type { NoteEditorState, PlanNote } from "../api/planNoteTypes.ts"
import {
  clearStoredNoteDraft,
  readStoredNoteDraft,
  shouldRestoreStoredDraft,
  writeStoredNoteDraft,
} from "../noteDraftStorage.ts"

// How long the editor waits after the last keystroke before it saves. Each new
// keystroke restarts the wait, so typing a sentence sends one request.
const NOTE_SAVE_DELAY_MS = 1500

// The content the editor holds: its saved state and the same content as plain
// text. Both are sent on every autosave, so the stored row never has a text
// that describes different content.
export type PlanNoteDraft = {
  contentJson: NoteEditorState
  contentText: string
}

// "changedElsewhere" means another tab or window saved the note after this
// editor loaded it. Nothing more is sent until the person picks a version.
export type PlanNoteSaveStatus = "idle" | "saving" | "error" | "changedElsewhere"

type PlanNoteOptions = {
  planId: string
  planNoteId: string
  // Called with the stored note after every successful save, so the rail can
  // show the new preview. It is also called when the save finishes after the
  // editor was closed.
  onNoteStored: (storedNote: PlanNote) => void
  // True while the person is deleting this note. The editor then closes
  // without sending a change that is still waiting, because that save would go
  // to a note that no longer exists and the server would answer 404.
  shouldDiscardUnsentChange: boolean
}

// The sentence shown when a save failed. When the server never answered, it
// also says that the words are kept and when they are sent again, because
// "Can't reach GoodLight." alone does not tell the person whether their writing
// is safe.
function saveFailureMessageOf(error: unknown): string {
  const message = errorText(error, "The note could not be saved.")
  const isNoAnswer = error instanceof ApiError && error.statusCode === null
  if (!isNoAnswer) {
    return message
  }
  return `${message} Your words are kept in this browser. They are sent again when the connection is back, or when you press Retry.`
}

// The one open note: it loads the note, and saves what the editor sends
// `NOTE_SAVE_DELAY_MS` after the last change. The editor owns its own text, so
// this hook only holds the newest unsent draft, and not a copy of the text for
// the screen. Saves run one after another, so an older request cannot finish
// last and overwrite a newer one. A change still waiting when the person opens
// another note or leaves the tab is sent at once, when the component using this
// hook unmounts, unless the note is being deleted, and then it is dropped. A
// save that fails keeps its draft, and the next change, the Retry button, or the
// browser reporting that the connection is back sends it again.
//
// Each save names the note revision the editor's text started from
// (`baseRevisionRef`). When another tab or window saved the note in between,
// the server answers 409 and stores nothing, so neither tab silently erases the
// other's words. The status then becomes "changedElsewhere", the words stay in
// the editor, and nothing is sent until the person picks a version:
// `loadNewerVersion` drops their words and opens the other tab's version, and
// `keepMyVersion` saves their words over it.
//
// Words that the server has not stored are also copied into this browser's
// storage (`noteDraftStorage.ts`) each time a save starts, together with the
// revision they started from, and the copy is removed when the save succeeds.
// If the page is closed or reloaded first, the copy is put back into the editor
// and sent the next time the note opens, and while words are unsent the browser
// asks before the page closes. Without this, notes typed with no connection are
// lost on a reload.
export function usePlanNote({ planId, planNoteId, onNoteStored, shouldDiscardUnsentChange }: PlanNoteOptions) {
  const [loadedNote, setLoadedNote] = useState<PlanNote | null>(null)
  const [loadErrorMessage, setLoadErrorMessage] = useState<string | null>(null)
  const [loadGeneration, setLoadGeneration] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<string | null>(null)
  const [saveStatus, setSaveStatus] = useState<PlanNoteSaveStatus>("idle")
  const [saveErrorMessage, setSaveErrorMessage] = useState<string | null>(null)
  const [hasUnsavedChange, setHasUnsavedChange] = useState(false)
  const [isResolvingChange, setIsResolvingChange] = useState(false)
  // The words found in this browser's storage when the note opened, or null.
  const [restoredDraft, setRestoredDraft] = useState<PlanNoteDraft | null>(null)

  const pendingDraftRef = useRef<PlanNoteDraft | null>(null)
  // The revision of the stored note that the editor's text is based on. It is
  // set when the note loads and after each save the server accepted.
  const baseRevisionRef = useRef<number | null>(null)
  // True from a 409 until the person picks a version, so typing or the
  // connection coming back does not send a save the server would refuse again.
  const isChangedElsewhereRef = useRef(false)
  const saveTimeoutIdRef = useRef<number | null>(null)
  const saveQueueRef = useRef<Promise<void>>(Promise.resolve())
  const isSaveInFlightRef = useRef(false)
  const onNoteStoredRef = useRef(onNoteStored)
  const shouldDiscardUnsentChangeRef = useRef(shouldDiscardUnsentChange)

  // The unmount cleanup below runs after the last render, so it reads these two
  // values from refs that every render keeps current.
  useEffect(() => {
    onNoteStoredRef.current = onNoteStored
    shouldDiscardUnsentChangeRef.current = shouldDiscardUnsentChange
  })

  // It only reads refs and calls state setters, so it stays the same function
  // for one note, and the timer, the unmount cleanup, and the Retry button can
  // all call it.
  const sendPendingDraft = useCallback(() => {
    if (saveTimeoutIdRef.current !== null) {
      window.clearTimeout(saveTimeoutIdRef.current)
      saveTimeoutIdRef.current = null
    }
    saveQueueRef.current = saveQueueRef.current.then(async () => {
      const draftToSave = pendingDraftRef.current
      const baseRevision = baseRevisionRef.current
      if (draftToSave === null || baseRevision === null || isChangedElsewhereRef.current) {
        return
      }
      pendingDraftRef.current = null
      // The copy in this browser comes first: if the page closes while the
      // request runs, or the request fails, the words are not lost.
      writeStoredNoteDraft(planNoteId, { ...draftToSave, baseContentRevision: baseRevision })
      isSaveInFlightRef.current = true
      setSaveStatus("saving")
      try {
        const storedNote = await savePlanNoteContent(planId, planNoteId, {
          base_content_revision: baseRevision,
          content_json: draftToSave.contentJson,
          content_text: draftToSave.contentText,
        })
        isSaveInFlightRef.current = false
        baseRevisionRef.current = storedNote.content_revision
        // Typed by hand: TypeScript keeps the `null` assigned above and does not
        // see that a keystroke during the request can set the ref again.
        const newerDraft = pendingDraftRef.current as PlanNoteDraft | null
        if (newerDraft === null) {
          clearStoredNoteDraft(planNoteId)
        } else {
          writeStoredNoteDraft(planNoteId, { ...newerDraft, baseContentRevision: storedNote.content_revision })
        }
        setUpdatedAt(storedNote.updated_at)
        setSaveErrorMessage(null)
        setSaveStatus("idle")
        setHasUnsavedChange(newerDraft !== null)
        onNoteStoredRef.current(storedNote)
      } catch (error: unknown) {
        isSaveInFlightRef.current = false
        // Keep the draft for a retry, unless the person typed something newer
        // while the request ran.
        if (pendingDraftRef.current === null) {
          pendingDraftRef.current = draftToSave
        }
        if (isChangedElsewhereError(error)) {
          isChangedElsewhereRef.current = true
          setSaveErrorMessage(errorText(error, "This note was changed in another tab or window."))
          setSaveStatus("changedElsewhere")
          return
        }
        setSaveErrorMessage(saveFailureMessageOf(error))
        setSaveStatus("error")
      }
    })
  }, [planId, planNoteId])

  // Called by the editor on every change to its content. It keeps the newest
  // draft and restarts the wait before the save.
  const changeDraft = useCallback(
    (changedDraft: PlanNoteDraft) => {
      pendingDraftRef.current = changedDraft
      setHasUnsavedChange(true)
      if (saveTimeoutIdRef.current !== null) {
        window.clearTimeout(saveTimeoutIdRef.current)
      }
      saveTimeoutIdRef.current = window.setTimeout(sendPendingDraft, NOTE_SAVE_DELAY_MS)
    },
    [sendPendingDraft],
  )

  // Loads the note. If this browser still holds words the server never stored
  // (the page closed or reloaded before a save finished), those words replace
  // the loaded text in the editor and are scheduled to be sent, based on the
  // revision they were typed against, so what the person typed offline is not
  // lost and cannot replace a newer note unseen. A copy whose words equal the
  // stored note's is left over from a save that did succeed, and is removed.
  useEffect(() => {
    const abortController = new AbortController()
    getPlanNote(planId, planNoteId, abortController.signal)
      .then((note) => {
        const storedDraft = readStoredNoteDraft(planNoteId)
        baseRevisionRef.current = note.content_revision
        if (shouldRestoreStoredDraft({ storedDraft, loadedContentText: note.content_text }) && storedDraft !== null) {
          baseRevisionRef.current = storedDraft.baseContentRevision ?? note.content_revision
          setRestoredDraft(storedDraft)
          changeDraft(storedDraft)
        } else {
          clearStoredNoteDraft(planNoteId)
        }
        setLoadedNote(note)
        setUpdatedAt(note.updated_at)
        setLoadErrorMessage(null)
      })
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setLoadErrorMessage(errorText(error, "The note could not be loaded."))
        }
      })
    return () => {
      abortController.abort()
    }
  }, [planId, planNoteId, loadGeneration, changeDraft])

  // When the browser says the connection is back, words that failed to save
  // are sent without waiting for another keystroke or a press on Retry.
  useEffect(() => {
    function sendWaitingDraftWhenBackOnline() {
      if (pendingDraftRef.current !== null) {
        sendPendingDraft()
      }
    }
    window.addEventListener("online", sendWaitingDraftWhenBackOnline)
    return () => {
      window.removeEventListener("online", sendWaitingDraftWhenBackOnline)
    }
  }, [sendPendingDraft])

  // While words are unsent or a save is still running, the browser asks before
  // the page closes or reloads, and the waiting words are copied into storage
  // first. `pagehide` covers the browsers and cases that skip the question.
  useEffect(() => {
    function copyWaitingDraftToStorage() {
      const waitingDraft = pendingDraftRef.current
      if (waitingDraft !== null) {
        writeStoredNoteDraft(planNoteId, { ...waitingDraft, baseContentRevision: baseRevisionRef.current })
      }
    }
    function askBeforeClosingWithUnsentWords(event: BeforeUnloadEvent) {
      const hasUnsentWords = pendingDraftRef.current !== null || isSaveInFlightRef.current
      if (!hasUnsentWords) {
        return
      }
      copyWaitingDraftToStorage()
      event.preventDefault()
    }
    window.addEventListener("beforeunload", askBeforeClosingWithUnsentWords)
    window.addEventListener("pagehide", copyWaitingDraftToStorage)
    return () => {
      window.removeEventListener("beforeunload", askBeforeClosingWithUnsentWords)
      window.removeEventListener("pagehide", copyWaitingDraftToStorage)
    }
  }, [planNoteId])

  useEffect(() => {
    return () => {
      if (shouldDiscardUnsentChangeRef.current) {
        pendingDraftRef.current = null
        if (saveTimeoutIdRef.current !== null) {
          window.clearTimeout(saveTimeoutIdRef.current)
          saveTimeoutIdRef.current = null
        }
        return
      }
      if (pendingDraftRef.current !== null) {
        sendPendingDraft()
      }
    }
  }, [sendPendingDraft])

  // Drops the person's unsent words and opens the version the other tab saved.
  // The note is unloaded first, so the editor is built again from the newer
  // content instead of keeping the old words on screen.
  function loadNewerVersion() {
    pendingDraftRef.current = null
    isChangedElsewhereRef.current = false
    clearStoredNoteDraft(planNoteId)
    setRestoredDraft(null)
    setHasUnsavedChange(false)
    setSaveErrorMessage(null)
    setSaveStatus("idle")
    setLoadedNote(null)
    setLoadGeneration((generation) => generation + 1)
  }

  // Saves the person's words over the version the other tab saved: it reads the
  // note's current revision and sends the words again based on it.
  async function keepMyVersion() {
    setIsResolvingChange(true)
    try {
      const currentNote = await getPlanNote(planId, planNoteId)
      baseRevisionRef.current = currentNote.content_revision
      isChangedElsewhereRef.current = false
      sendPendingDraft()
    } catch (error: unknown) {
      setSaveErrorMessage(errorText(error, "The note could not be saved."))
    } finally {
      setIsResolvingChange(false)
    }
  }

  return {
    loadedNote,
    // The editor starts from the restored words when there are any.
    initialContentJson: restoredDraft?.contentJson ?? loadedNote?.content_json ?? null,
    wasRestoredFromBrowser: restoredDraft !== null,
    loadErrorMessage,
    updatedAt,
    saveStatus,
    saveErrorMessage,
    hasUnsavedChange,
    isResolvingChange,
    changeDraft,
    retryLoad: () => setLoadGeneration((generation) => generation + 1),
    retrySave: sendPendingDraft,
    loadNewerVersion,
    keepMyVersion,
  }
}
