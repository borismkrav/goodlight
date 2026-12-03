import { useId, type KeyboardEventHandler, type ReactNode, type Ref } from "react"
import type { ContactChannelType } from "../../api/types.ts"
import { DropdownSelect } from "../DropdownSelect.tsx"
import { ContactAddressInput } from "./ContactAddressInput.tsx"
import { channelTypeChoices } from "./contactChannelFormFields.tsx"
import { addressKeptWhenTypeChanges, contactChannelOptionOf } from "./contactChannelOptions.ts"

// What a person has picked and typed for one contact channel.
export type ContactChannelFieldsValue = {
  channelType: ContactChannelType
  contactAddress: string
}

type ContactChannelFieldsProps = {
  value: ContactChannelFieldsValue
  // Called with the whole new value after the person picks a type or types an
  // address. When the type changes, the address is already adjusted by
  // `addressKeptWhenTypeChanges`.
  onChange: (value: ContactChannelFieldsValue) => void
  isDisabled: boolean
  // True draws "Type" and "Address" above their fields. False keeps the labels
  // for screen readers only, for a row where the fields speak for themselves.
  areLabelsVisible: boolean
  // The classes that lay the two fields and `children` out, as one flex row or
  // column. The caller picks them because the settings page and the contact
  // dialog place the fields differently.
  className: string
  typeWidthClassName: string
  // The classes of the rounded box around the address field, which differ in
  // background between the settings page and the contact dialog.
  addressBoxClassName: string
  addressInputRef?: Ref<HTMLInputElement>
  onAddressKeyDown?: KeyboardEventHandler<HTMLInputElement>
  // Controls that sit after the fields in the same layout, such as Save and
  // Cancel or a remove button.
  children?: ReactNode
}

const VISIBLE_LABEL_CLASS_NAME = "text-label-md text-on-surface-variant"

// The two fields that describe one contact channel: a dropdown for the type
// (email, phone number, handle, or website) and the address field drawn for that
// type by `ContactAddressInput`. The personal settings page and the contact
// dialog both use it, so both ask for an address the same way and both keep what
// was typed when the person switches between types that take the same kind of
// address. The address is sent as typed; the API owns the checks and the cleanup
// for each type, and the form that saves shows its sentence when it refuses.
export function ContactChannelFields({
  value,
  onChange,
  isDisabled,
  areLabelsVisible,
  className,
  typeWidthClassName,
  addressBoxClassName,
  addressInputRef,
  onAddressKeyDown,
  children,
}: ContactChannelFieldsProps) {
  const typeLabelId = useId()
  const addressInputId = useId()
  const { addressKind } = contactChannelOptionOf(value.channelType)
  const addressLabel = addressKind === "social_handle" ? "Handle" : "Address"
  const labelClassName = areLabelsVisible ? VISIBLE_LABEL_CLASS_NAME : "sr-only"

  function changeChannelType(pickedChannelType: ContactChannelType) {
    onChange({
      channelType: pickedChannelType,
      contactAddress: addressKeptWhenTypeChanges({
        previousChannelType: value.channelType,
        nextChannelType: pickedChannelType,
        contactAddress: value.contactAddress,
      }),
    })
  }

  return (
    <div className={className}>
      <div className="flex shrink-0 flex-col gap-2">
        <span id={typeLabelId} className={labelClassName}>
          {areLabelsVisible ? "Type" : "Contact type"}
        </span>
        <DropdownSelect
          labelId={typeLabelId}
          choices={channelTypeChoices}
          selectedValue={value.channelType}
          onSelect={changeChannelType}
          isDisabled={isDisabled}
          widthClassName={typeWidthClassName}
        />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <label htmlFor={addressInputId} className={labelClassName}>
          {addressLabel}
        </label>
        <ContactAddressInput
          channelType={value.channelType}
          contactAddress={value.contactAddress}
          onContactAddressChange={(contactAddress) => onChange({ channelType: value.channelType, contactAddress })}
          inputId={addressInputId}
          boxClassName={addressBoxClassName}
          isDisabled={isDisabled}
          inputRef={addressInputRef}
          onKeyDown={onAddressKeyDown}
        />
      </div>
      {children}
    </div>
  )
}
