import type { ComponentProps, KeyboardEventHandler, Ref } from "react"
import PhoneInput from "react-phone-number-input"
import flags from "react-phone-number-input/flags"
import "react-phone-number-input/style.css"
import type { ContactChannelType } from "../../api/types.ts"
import { TEXT_INPUT_CLASS_NAME } from "../../pages/settings/settingsTextInputClassNames.ts"
import { addressInputSettingsByKind } from "./contactChannelFormFields.tsx"
import { contactChannelOptionOf } from "./contactChannelOptions.ts"
import { phoneCountryOfLanguage } from "./phoneCountryOfLanguage.ts"

type ContactAddressInputProps = {
  channelType: ContactChannelType
  contactAddress: string
  onContactAddressChange: (contactAddress: string) => void
  // The id the form's `<label>` points at, so a screen reader names the field.
  inputId: string
  // The classes of the rounded box around the field, from
  // `textInputBoxClassName`. A form passes its own, because the background
  // differs between the settings page and the contact dialog.
  boxClassName: string
  isDisabled: boolean
  inputRef?: Ref<HTMLInputElement>
  onKeyDown?: KeyboardEventHandler<HTMLInputElement>
}

// The flag shown first in an empty phone field. It is read once, when the
// module loads, because the browser's language does not change while the page
// is open.
const startingPhoneCountry = phoneCountryOfLanguage(navigator.language)

// The address field of a contact channel, drawn to fit the channel type: a
// plain text field for an email, a website, or a handle (a handle gets an `@` in
// front, because handles are shown with one), and for a phone number a flag
// button that picks the country next to a field that formats the number as it is
// typed. The settings page and the contact dialog both draw their address field
// with this component, so the two forms ask for an address the same way.
//
// A phone number is reported as `+` and digits only (`+13055551234`), which is
// the form the API stores, so the number is complete with its country code
// whichever flag was used. The country picker is the library's native
// `<select>` under the flag, so it opens the device's own list, which a
// keyboard can type into and a phone shows as a wheel.
export function ContactAddressInput({
  channelType,
  contactAddress,
  onContactAddressChange,
  inputId,
  boxClassName,
  isDisabled,
  inputRef,
  onKeyDown,
}: ContactAddressInputProps) {
  const { addressKind } = contactChannelOptionOf(channelType)
  const addressInputSettings = addressInputSettingsByKind[addressKind]

  if (addressKind === "phone_number") {
    // The library's type says this ref receives the component, but its source
    // forwards it to the `<input>` ("forwardRef() to the <input/>"), and the
    // `focus()` call in `ContactChannelEditor` relies on that. The cast
    // corrects the type here, in the one place that passes the ref.
    const phoneInputRef = inputRef as unknown as ComponentProps<typeof PhoneInput>["ref"]
    return (
      <div className={boxClassName}>
        <PhoneInput
          ref={phoneInputRef}
          id={inputId}
          international
          countryCallingCodeEditable={false}
          defaultCountry={startingPhoneCountry}
          flags={flags}
          value={contactAddress === "" ? undefined : contactAddress}
          onChange={(phoneNumber) => onContactAddressChange(phoneNumber ?? "")}
          disabled={isDisabled}
          onKeyDown={onKeyDown}
          autoComplete={addressInputSettings.autoComplete}
          className="phone-number-input w-full"
          numberInputProps={{ className: TEXT_INPUT_CLASS_NAME }}
        />
      </div>
    )
  }

  const isSocialHandle = addressKind === "social_handle"
  return (
    <div className={boxClassName}>
      {isSocialHandle ? <span className="mr-1 text-body-lg text-outline">@</span> : null}
      <input
        ref={inputRef}
        id={inputId}
        type={addressInputSettings.inputType}
        inputMode={addressInputSettings.inputMode}
        autoComplete={addressInputSettings.autoComplete}
        placeholder={addressInputSettings.placeholder}
        value={contactAddress}
        disabled={isDisabled}
        onChange={(changeEvent) => onContactAddressChange(changeEvent.target.value)}
        onKeyDown={onKeyDown}
        className={TEXT_INPUT_CLASS_NAME}
      />
    </div>
  )
}
