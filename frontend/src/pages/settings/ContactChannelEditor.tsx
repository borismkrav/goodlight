import { useEffect, useRef, useState, type FormEvent } from "react"
import type { ContactChannelEntryRequest } from "../../api/types.ts"
import { Button } from "../../components/Button.tsx"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import {
  ContactChannelFields,
  type ContactChannelFieldsValue,
} from "../../components/profiles/ContactChannelFields.tsx"
import { useSaveRequest } from "../../hooks/useSaveRequest.ts"
import { textInputBoxClassName } from "./settingsTextInputClassNames.ts"

type ContactChannelEditorProps = {
  // The type and address the form starts with: the stored channel when
  // editing, or an empty email when adding.
  initialEntry: ContactChannelEntryRequest
  // The text of the submit button, such as "Add" or "Save".
  saveLabel: string
  // Sends the entry to the API. A rejected promise keeps the form open and
  // shows the API's reason, such as a phone number without a country code.
  onSave: (entry: ContactChannelEntryRequest) => Promise<void>
  onCancel: () => void
}

// The form for adding or editing one contact channel on the personal
// settings page: the type and address fields of `ContactChannelFields`, and
// Cancel and Save buttons. The address is sent as typed, because the API owns
// the checks and the cleanup for each type (see `ContactChannelEntry` in the
// backend); the browser's own checks are turned off with `noValidate` so the
// person sees the API's sentence and not a browser popup. Escape in the address
// field cancels.
export function ContactChannelEditor({ initialEntry, saveLabel, onSave, onCancel }: ContactChannelEditorProps) {
  const addressInputRef = useRef<HTMLInputElement>(null)
  const [channelValue, setChannelValue] = useState<ContactChannelFieldsValue>({
    channelType: initialEntry.channel_type,
    contactAddress: initialEntry.contact_address,
  })
  const { isSaving, saveErrorMessage, save } = useSaveRequest({
    failureMessage: "This contact could not be saved.",
    shouldStayDisabledAfterSuccess: true,
  })

  // The address field is a different element for a phone number than for
  // other types, so a pick in the type dropdown replaces the field the person
  // was about to type into. Focusing from an effect finds the field that is on
  // screen after the pick, and the same effect focuses it when the form opens.
  useEffect(() => {
    addressInputRef.current?.focus()
  }, [channelValue.channelType])

  const isAddressMissing = channelValue.contactAddress.trim() === ""
  const canSave = !isAddressMissing && !isSaving

  async function saveEntry(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    if (!canSave) {
      return
    }
    await save(() =>
      onSave({ channel_type: channelValue.channelType, contact_address: channelValue.contactAddress }),
    )
  }

  return (
    <form
      noValidate
      onSubmit={(submitEvent) => void saveEntry(submitEvent)}
      className="flex flex-col gap-4 rounded-shape-sm bg-surface-container-lowest/60 p-4 ring-1 ring-primary-container/25"
    >
      <ContactChannelFields
        value={channelValue}
        onChange={setChannelValue}
        isDisabled={isSaving}
        areLabelsVisible
        className="flex flex-col gap-4 page-medium:flex-row page-medium:items-end"
        typeWidthClassName="w-full page-medium:w-48"
        addressBoxClassName={textInputBoxClassName()}
        addressInputRef={addressInputRef}
        onAddressKeyDown={(keyEvent) => {
          if (keyEvent.key === "Escape") {
            keyEvent.preventDefault()
            onCancel()
          }
        }}
      >
        <div className="flex items-center justify-end gap-2">
          <Button
            type="button"
            onClick={onCancel}
            disabled={isSaving}
            className="h-control-md cursor-pointer rounded-shape-sm px-4 text-label-lg text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-60"
          >
            Cancel
          </Button>
          <Button
            type="submit"
            disabled={!canSave}
            className="flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg font-semibold text-on-primary-container shadow-raised transition-all duration-short enabled:hover:bg-primary disabled:cursor-not-allowed disabled:opacity-50"
          >
            <MaterialIcon size="sm" name={isSaving ? "progress_activity" : "check"} className={isSaving ? "animate-spin" : ""} />
            <span>{saveLabel}</span>
          </Button>
        </div>
      </ContactChannelFields>
      {saveErrorMessage === null ? null : <ErrorMessage message={saveErrorMessage} />}
    </form>
  )
}
