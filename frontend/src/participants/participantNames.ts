// How a contact is called on screen. Contacts have a first name, a last name, or
// both, and an optional display name, so every screen shares these rules and
// shows one person the same way everywhere.

import type { Participant } from "../api/participantTypes.ts"
import { leadingCharactersOf } from "../leadingCharacters.ts"

// The first and last name, leaving out whichever one is missing.
function presentNamePartsOf(participant: Pick<Participant, "first_name" | "last_name">): string[] {
  return [participant.first_name, participant.last_name].filter((namePart): namePart is string => namePart !== null)
}

// The name a screen shows for a contact: the display name when the person set
// one, otherwise the first and last name joined by a space. The API guarantees
// at least one of the two names, so the result is never empty.
export function participantNameOf(
  participant: Pick<Participant, "first_name" | "last_name" | "display_name">,
): string {
  if (participant.display_name !== null) {
    return participant.display_name
  }
  return legalNameOf(participant)
}

// The first and last name joined by a space, without the display name. It is
// shown under a display name so the real name is not lost.
export function legalNameOf(participant: Pick<Participant, "first_name" | "last_name">): string {
  return presentNamePartsOf(participant).join(" ")
}

// The real name to print under the display name, or null when there is nothing
// to add: the contact has no display name (the real name is already the title)
// or has no real name at all.
export function legalNameShownUnderDisplayNameOf(
  participant: Pick<Participant, "first_name" | "last_name" | "display_name">,
): string | null {
  const legalName = legalNameOf(participant)
  return participant.display_name !== null && legalName !== "" ? legalName : null
}

// Up to two capital letters for an avatar: the first letter of the first and the
// last name, or of the display name when the contact has no legal name. A name
// that starts with an emoji gives the whole emoji (`leadingCharactersOf`).
export function participantInitialsOf(
  participant: Pick<Participant, "first_name" | "last_name" | "display_name">,
): string {
  const nameParts = presentNamePartsOf(participant)
  const sourceParts = nameParts.length > 0 ? nameParts : [participant.display_name ?? ""]
  return sourceParts
    .slice(0, 2)
    .map((namePart) => leadingCharactersOf(namePart, 1).toUpperCase())
    .join("")
}

// The words a search box matches a contact against: every name, the plain text
// of the notes, and every contact address.
export function participantSearchPartsOf(participant: Participant): (string | null)[] {
  return [
    participant.first_name,
    participant.last_name,
    participant.display_name,
    participant.notes_text,
    ...participant.contact_channels.map((contactChannel) => contactChannel.contact_address),
  ]
}

// Orders contacts by the name a screen shows, ignoring case, so the list reads
// like an address book. A copy is returned; the input is left alone.
export function sortParticipantsByName<Entry extends Pick<Participant, "first_name" | "last_name" | "display_name">>(
  participants: Entry[],
): Entry[] {
  return [...participants].sort((firstParticipant, secondParticipant) =>
    participantNameOf(firstParticipant).localeCompare(participantNameOf(secondParticipant), undefined, {
      sensitivity: "base",
    }),
  )
}
