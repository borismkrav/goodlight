// How the Contacts page orders its contacts. The Filters menu offers these four
// orders, and `sortParticipants` applies the one that is picked, so the menu and
// the list cannot disagree about what an order means.

import type { Participant } from "../api/participantTypes.ts"
import { sortParticipantsByName } from "./participantNames.ts"

export type ParticipantSortOrder = "name_ascending" | "name_descending" | "newest_first" | "oldest_first"

export const DEFAULT_PARTICIPANT_SORT_ORDER: ParticipantSortOrder = "name_ascending"

// The orders in the order the menu lists them, each with the label it shows.
export const participantSortOptions: { sortOrder: ParticipantSortOrder; label: string }[] = [
  { sortOrder: "name_ascending", label: "Alphabetical (A to Z)" },
  { sortOrder: "name_descending", label: "Alphabetical (Z to A)" },
  { sortOrder: "newest_first", label: "Date created (newest first)" },
  { sortOrder: "oldest_first", label: "Date created (oldest first)" },
]

type SortableParticipant = Pick<Participant, "first_name" | "last_name" | "display_name" | "created_at">

// Orders contacts by the picked order and returns a copy; the input is left
// alone. Contacts created at the same moment keep the A to Z order, so the list
// does not shuffle between renders.
export function sortParticipants<Entry extends SortableParticipant>(
  participants: Entry[],
  sortOrder: ParticipantSortOrder,
): Entry[] {
  const participantsByName = sortParticipantsByName(participants)
  switch (sortOrder) {
    case "name_ascending":
      return participantsByName
    case "name_descending":
      return participantsByName.reverse()
    case "newest_first":
      return participantsByName.sort(
        (firstParticipant, secondParticipant) => createdAtMillisecondsOf(secondParticipant) - createdAtMillisecondsOf(firstParticipant),
      )
    case "oldest_first":
      return participantsByName.sort(
        (firstParticipant, secondParticipant) => createdAtMillisecondsOf(firstParticipant) - createdAtMillisecondsOf(secondParticipant),
      )
  }
}

function createdAtMillisecondsOf(participant: Pick<Participant, "created_at">): number {
  return Date.parse(participant.created_at)
}
