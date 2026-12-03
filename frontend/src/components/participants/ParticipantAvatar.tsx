import type { Participant } from "../../api/participantTypes.ts"
import { participantInitialsOf } from "../../participants/participantNames.ts"

type ParticipantAvatarSize = "sm" | "md" | "lg"

const avatarSizeClassNames: Record<ParticipantAvatarSize, string> = {
  sm: "h-8 w-8 text-label-md font-semibold",
  md: "h-12 w-12 text-title-md font-semibold",
  lg: "h-16 w-16 text-title-lg font-semibold",
}

type ParticipantAvatarProps = {
  participant: Pick<Participant, "first_name" | "last_name" | "display_name" | "photo_url">
  // "sm" for a row in a list, "md" for a card, "lg" for a header.
  size: ParticipantAvatarSize
}

// The round avatar of a contact: their photo when `photo_url` is set, and
// their initials in a circle tinted with the primary color when it is null. The
// Contacts page, the plan's People tab, and the printed plan all draw this, so a
// person looks the same in each. The browser caches the image by its URL, so a
// list of twenty contacts loads each photo once. It is hidden from screen
// readers, because the name is always written next to it.
export function ParticipantAvatar({ participant, size }: ParticipantAvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-primary/20 bg-primary-container/20 text-primary ${avatarSizeClassNames[size]}`}
    >
      {participant.photo_url === null ? (
        participantInitialsOf(participant)
      ) : (
        <img src={participant.photo_url} alt="" className="h-full w-full object-cover" />
      )}
    </span>
  )
}
