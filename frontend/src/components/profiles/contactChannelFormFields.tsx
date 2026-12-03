import type { HTMLAttributes, HTMLInputTypeAttribute } from "react"
import type { ContactChannelType } from "../../api/types.ts"
import type { DropdownSelectChoice } from "../DropdownSelect.tsx"
import { ContactChannelIcon } from "./ContactChannelIcon.tsx"
import { contactChannelOptions, type ContactAddressKind } from "./contactChannelOptions.ts"

// The pieces of a contact channel form that the personal settings page and the
// contact dialog share: how the address field behaves for each kind of address,
// and the rows of the type dropdown. One copy means the two forms ask for an
// address the same way.

export type AddressInputSettings = {
  inputType: HTMLInputTypeAttribute
  inputMode: HTMLAttributes<HTMLInputElement>["inputMode"]
  autoComplete: string
  placeholder: string
}

// How the address field behaves for each kind of address: the keyboard a
// phone shows, what the browser may fill in, and the hint in the empty field.
// The phone hint shows the country code, because the API refuses a number
// without one.
export const addressInputSettingsByKind: Record<ContactAddressKind, AddressInputSettings> = {
  email: { inputType: "email", inputMode: "email", autoComplete: "email", placeholder: "you@example.com" },
  phone_number: { inputType: "tel", inputMode: "tel", autoComplete: "tel", placeholder: "+1 305 555 1234" },
  social_handle: { inputType: "text", inputMode: "text", autoComplete: "off", placeholder: "yourhandle" },
  website: { inputType: "url", inputMode: "url", autoComplete: "url", placeholder: "yourportfolio.com" },
}

// The type dropdown's rows: every channel type with its icon.
export const channelTypeChoices: DropdownSelectChoice<ContactChannelType>[] = contactChannelOptions.map((option) => ({
  value: option.channelType,
  label: option.label,
  leadingIcon: <ContactChannelIcon channelType={option.channelType} size="md" className="shrink-0" />,
}))
