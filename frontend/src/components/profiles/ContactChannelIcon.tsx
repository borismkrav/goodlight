import type { ContactChannelType } from "../../api/types.ts"
import { BrandIcon } from "../BrandIcon.tsx"
import type { IconSize } from "../iconSizes.ts"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { contactChannelOptionOf } from "./contactChannelOptions.ts"

type ContactChannelIconProps = {
  channelType: ContactChannelType
  size: IconSize
  className?: string
}

// The icon of one contact channel type: the company's logo for a social
// network or messenger, and a Material icon for email, phone, mobile,
// website, and LinkedIn. The contact list and the type dropdown both draw it,
// so a type looks the same in both places.
export function ContactChannelIcon({ channelType, size, className }: ContactChannelIconProps) {
  const { icon } = contactChannelOptionOf(channelType)
  if (icon.source === "brand") {
    return <BrandIcon brandIcon={icon.brandIcon} size={size} className={className} />
  }
  return <MaterialIcon name={icon.materialIconName} size={size} className={className} />
}
