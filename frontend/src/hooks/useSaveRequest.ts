import { useState } from "react"
import { errorText } from "../api/apiClient.ts"

type UseSaveRequestOptions = {
  // The sentence shown when the request fails and the API gave no reason of its
  // own, such as "The contact could not be saved."
  failureMessage: string
  // True for a dialog that closes itself when the save works. It then stays
  // disabled after the success, because its close animation is still playing
  // and a second click would send the request again. False re-enables the form
  // as soon as the request ends, for a form that stays on screen.
  shouldStayDisabledAfterSuccess?: boolean
}

// The state of a form whose submit button sends one request that rejects with an
// error when it fails. `save` runs the request and keeps `isSaving` true while it
// runs, which the form uses to disable its fields and buttons. A request that
// rejects puts the API's sentence, or `failureMessage`, in `saveErrorMessage`
// for the form to show, and `save` resolves false. A second `save` while one is
// running is refused, so a double click cannot send the same change twice.
export function useSaveRequest({ failureMessage, shouldStayDisabledAfterSuccess = false }: UseSaveRequestOptions) {
  const [isSaving, setIsSaving] = useState(false)
  const [saveErrorMessage, setSaveErrorMessage] = useState<string | null>(null)

  // Resolves true when the request worked, so the caller knows to close the form.
  async function save(request: () => Promise<void>): Promise<boolean> {
    if (isSaving) {
      return false
    }
    setIsSaving(true)
    setSaveErrorMessage(null)
    try {
      await request()
    } catch (error: unknown) {
      setSaveErrorMessage(errorText(error, failureMessage))
      setIsSaving(false)
      return false
    }
    if (!shouldStayDisabledAfterSuccess) {
      setIsSaving(false)
    }
    return true
  }

  function clearSaveErrorMessage() {
    setSaveErrorMessage(null)
  }

  return { isSaving, saveErrorMessage, save, clearSaveErrorMessage }
}
