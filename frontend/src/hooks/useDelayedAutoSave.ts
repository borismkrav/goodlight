import { useEffect, useRef } from "react"
import { errorText } from "../api/apiClient.ts"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"

// How long the page waits after the last change before it saves. Each new
// change restarts the wait, so three quick genre clicks send one request.
const AUTO_SAVE_DELAY_MS = 2000

type DelayedAutoSaveOptions<Draft> = {
  // What the page would send now. Pass it already cleaned up the way the
  // request sends it (names trimmed, lists in display order), so a trailing
  // space does not count as a change that needs saving.
  draft: Draft
  // The same shape built from what the API last returned.
  savedDraft: Draft
  // False while a required field is empty, such as a blank first name. Nothing
  // is saved until it is true again.
  isDraftValid: boolean
  // Sends the draft and puts the stored result in place, such as
  // `replaceSelectedPerson`. It must not copy the response back into the
  // form, because the person may have kept typing while the request ran.
  saveDraft: (draft: Draft) => Promise<void>
  failureMessage: string
}

// Saves a settings form on its own, `AUTO_SAVE_DELAY_MS` after the person's
// last change, instead of waiting for a Save Changes button. My Profile and
// the Agent settings page use it. The outcome is shown in the app's snackbar:
// "Changes saved", or the error with a Retry button. The snackbar is used
// rather than a message under the form because the save can finish after
// the person has scrolled away or left the page.
//
// Saves run one after another, never side by side, so an older request
// cannot finish last and overwrite a newer one. If the person leaves the page
// while a change is still waiting, it is sent at once instead of being lost.
export function useDelayedAutoSave<Draft>({
  draft,
  savedDraft,
  isDraftValid,
  saveDraft,
  failureMessage,
}: DelayedAutoSaveOptions<Draft>): void {
  const showSnackbar = useShowSnackbar()
  const draftKey = JSON.stringify(draft)
  const savedDraftKey = JSON.stringify(savedDraft)
  const isWaitingToSave = draftKey !== savedDraftKey && isDraftValid

  // The timer, the leave-the-page save, and Retry all run after this render,
  // so they read the newest draft and save function from here.
  const latestSaveInputsRef = useRef({ draft, saveDraft, failureMessage, showSnackbar })
  // True from a change until its timer fires, so leaving the page knows
  // whether a change has not been sent yet.
  const hasUnsentChangeRef = useRef(false)
  // The end of the line of saves; each new save starts after it.
  const saveQueueRef = useRef<Promise<void>>(Promise.resolve())

  useEffect(() => {
    latestSaveInputsRef.current = { draft, saveDraft, failureMessage, showSnackbar }
  })

  // Not a hook: it only reads refs, so the timer, the unmount cleanup, and
  // the Retry button can all call it.
  function queueSaveOfLatestDraft() {
    saveQueueRef.current = saveQueueRef.current.then(async () => {
      const saveInputs = latestSaveInputsRef.current
      try {
        await saveInputs.saveDraft(saveInputs.draft)
        saveInputs.showSnackbar({ tone: "success", message: "Changes saved" })
      } catch (error: unknown) {
        saveInputs.showSnackbar({
          tone: "error",
          message: errorText(error, saveInputs.failureMessage),
          action: { label: "Retry", onClick: queueSaveOfLatestDraft },
        })
      }
    })
  }

  // `draftKey` is listed so every change clears the running timer and starts
  // a new one, even when the page was already waiting.
  useEffect(() => {
    if (!isWaitingToSave) {
      hasUnsentChangeRef.current = false
      return
    }
    hasUnsentChangeRef.current = true
    const saveTimeoutId = window.setTimeout(() => {
      hasUnsentChangeRef.current = false
      queueSaveOfLatestDraft()
    }, AUTO_SAVE_DELAY_MS)
    return () => {
      window.clearTimeout(saveTimeoutId)
    }
  }, [draftKey, isWaitingToSave])

  useEffect(() => {
    return () => {
      if (hasUnsentChangeRef.current) {
        queueSaveOfLatestDraft()
      }
    }
  }, [])
}
