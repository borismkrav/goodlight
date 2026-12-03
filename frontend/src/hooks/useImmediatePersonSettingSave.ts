import { useState } from "react"
import { errorText } from "../api/apiClient.ts"
import type { Person } from "../api/types.ts"
import { useReplaceSelectedPerson } from "../contexts/selectedPersonContext.ts"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"

type ImmediatePersonSettingSaveOptions<Value extends string> = {
  // The value stored on the person now, such as `person.theme_preference`.
  savedValue: Value
  // Calls the route that stores one new value and returns the saved person.
  saveSetting: (value: Value) => Promise<Person>
  // Shown in the snackbar once the API confirms the save, such as "Theme saved".
  successMessage: string
  // Shown under the control when the API gives no message of its own.
  failureMessage: string
}

type ImmediatePersonSettingSave<Value extends string> = {
  // The value the control should show as picked: the one being saved while
  // a request runs, and the stored one otherwise.
  shownValue: Value
  isSaving: boolean
  errorMessage: string | null
  saveValue: (value: Value) => void
}

// Saves one person setting the moment it is clicked, without the two-second
// wait the rest of the personal settings page uses, because the person
// expects the screen to change as soon as they click. The theme and font
// fields use it. The person the API returns replaces the one in
// `SelectedPersonContext`, and `RequirePerson` applies it to every page; the
// snackbar then shows `successMessage`. A failure is shown under the control
// instead, next to the choice that did not take. While the request runs, the
// clicked value shows as picked and `isSaving` lets the control disable
// itself, so a second click cannot race the first. Clicking the value already
// stored sends nothing.
export function useImmediatePersonSettingSave<Value extends string>({
  savedValue,
  saveSetting,
  successMessage,
  failureMessage,
}: ImmediatePersonSettingSaveOptions<Value>): ImmediatePersonSettingSave<Value> {
  const replaceSelectedPerson = useReplaceSelectedPerson()
  const showSnackbar = useShowSnackbar()
  const [savingValue, setSavingValue] = useState<Value | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  async function saveClickedValue(value: Value) {
    if (value === savedValue) {
      return
    }
    setSavingValue(value)
    setErrorMessage(null)
    try {
      const updatedPerson = await saveSetting(value)
      replaceSelectedPerson(updatedPerson)
      showSnackbar({ tone: "success", message: successMessage })
    } catch (error: unknown) {
      setErrorMessage(errorText(error, failureMessage))
    } finally {
      setSavingValue(null)
    }
  }

  return {
    shownValue: savingValue ?? savedValue,
    isSaving: savingValue !== null,
    errorMessage,
    saveValue: (value) => void saveClickedValue(value),
  }
}
