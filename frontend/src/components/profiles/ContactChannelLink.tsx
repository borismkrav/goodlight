import type { ReactNode } from "react"
import type { ContactChannelType } from "../../api/types.ts"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { contactChannelProfileUrlOf } from "./contactChannelOptions.ts"

type ContactChannelLinkProps = {
  channelType: ContactChannelType
  contactAddress: string
  // Layout classes for the element around the children. A link and a plain
  // element take the same classes, so a channel is laid out the same either way.
  className?: string
  children: ReactNode
}

// Makes a channel's icon and address a link to the person's social media
// profile. The link opens in a new browser tab and shows its web address in a
// tooltip, and the pointer becomes a hand because the element is an `<a>`. It
// adds no color or underline, so the channel looks the same as a plain one. A
// channel that is not social media, such as an email, is drawn in a plain
// `<span>` with the same classes and has no link.
export function ContactChannelLink({ channelType, contactAddress, className, children }: ContactChannelLinkProps) {
  const profileUrl = contactChannelProfileUrlOf(channelType, contactAddress)
  if (profileUrl === null) {
    return <span className={className}>{children}</span>
  }
  return (
    <HoverTooltip label={profileUrl} className="flex min-w-0">
      <a href={profileUrl} target="_blank" rel="noopener noreferrer" className={className}>
        {children}
      </a>
    </HoverTooltip>
  )
}
