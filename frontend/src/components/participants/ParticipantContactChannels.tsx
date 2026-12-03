import type { ContactChannel } from "../../api/types.ts"
import { ContactChannelIcon } from "../profiles/ContactChannelIcon.tsx"
import { ContactChannelLink } from "../profiles/ContactChannelLink.tsx"
import {
  contactChannelOptionOf,
  contactChannelProfileUrlOf,
  displayedContactAddressOf,
} from "../profiles/contactChannelOptions.ts"
import { TruncatedText } from "../TruncatedText.tsx"

type ParticipantContactChannelsProps = {
  contactChannels: ContactChannel[]
  // How many channels are drawn before "+N more". A card is short, so it
  // shows fewer than a plan's People tab does.
  maximumShownChannels: number
}

// The ways to reach a contact, one line each: the channel's icon and its
// address. A handle gets its `@` back, as on the settings page, and a social
// media channel links to the profile (see `ContactChannelLink`). Channels past
// `maximumShownChannels` collapse into a "+N more" line, so one contact with
// many channels cannot make a card taller than its neighbors. Nothing is drawn
// for a contact with no channels, so a caller decides what to show instead.
export function ParticipantContactChannels({
  contactChannels,
  maximumShownChannels,
}: ParticipantContactChannelsProps) {
  const shownChannels = contactChannels.slice(0, maximumShownChannels)
  const hiddenChannelCount = contactChannels.length - shownChannels.length
  return (
    <ul className="flex min-w-0 flex-col gap-1">
      {shownChannels.map((contactChannel) => (
        <li key={contactChannel.contact_channel_id} className="flex min-w-0">
          <ContactChannelLink
            channelType={contactChannel.channel_type}
            contactAddress={contactChannel.contact_address}
            className="flex min-w-0 items-center gap-2"
          >
            <ContactChannelIcon
              channelType={contactChannel.channel_type}
              size="sm"
              className="shrink-0 text-outline"
            />
            <span className="sr-only">{contactChannelOptionOf(contactChannel.channel_type).label}:</span>
            <TruncatedText
              text={displayedContactAddressOf(contactChannel.channel_type, contactChannel.contact_address)}
              className="min-w-0 text-body-md text-on-surface-variant"
              isTooltipDisabled={
                contactChannelProfileUrlOf(contactChannel.channel_type, contactChannel.contact_address) !== null
              }
            />
          </ContactChannelLink>
        </li>
      ))}
      {hiddenChannelCount > 0 ? (
        <li className="text-body-sm text-outline">+{hiddenChannelCount} more</li>
      ) : null}
    </ul>
  )
}
