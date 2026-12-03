// Finds a contact the person already has under the name they are typing, so the
// form can say so before a second copy is added. It is a hint, not a rule: two
// people can share a name, so the form still lets the person add the contact.

import type { Participant } from "../api/participantTypes.ts"
import { foldTextForComparison } from "../searchText.ts"
import type { ParticipantDraft } from "./participantDraft.ts"
import { participantNameOf } from "./participantNames.ts"

// A name compared without capital letters, accents, or spaces at the ends or in
// a row, so "Ana  Silva" and "ana silva" are the same name, and so are "Zoë Ng"
// and "zoe ng".
function comparableNameOf(name: string): string {
  return foldTextForComparison(name.trim().replace(/\s+/g, " "))
}

// The names a draft can be matched by: its display name when it has one, and its
// first and last name joined by a space.
function namesOfDraft(draft: ParticipantDraft): string[] {
  const legalName = [draft.firstName, draft.lastName].filter((namePart) => namePart.trim() !== "").join(" ")
  return [draft.displayName, legalName].map(comparableNameOf).filter((name) => name !== "")
}

// The first contact whose shown name or real name is a name of the draft, or null
// when there is none. The contact being edited is skipped, because it always has
// its own name. Archived contacts count, because adding the person again would
// leave two copies and the archived one would still be there.
export function findContactWithSameName(
  participants: Participant[],
  draft: ParticipantDraft,
  editedParticipantId: string | null,
): Participant | null {
  const draftNames = namesOfDraft(draft)
  if (draftNames.length === 0) {
    return null
  }
  for (const participant of participants) {
    if (participant.participant_id === editedParticipantId) {
      continue
    }
    const participantNames = comparableNamesOfContact(participant)
    if (draftNames.some((draftName) => participantNames.includes(draftName))) {
      return participant
    }
  }
  return null
}

// The names one contact can be matched by: the name a screen shows for it, and
// its first and last name joined by a space, in comparable form.
function comparableNamesOfContact(participant: Participant): string[] {
  const legalName = [participant.first_name, participant.last_name].filter((namePart) => namePart !== null).join(" ")
  return [participantNameOf(participant), legalName].map(comparableNameOf).filter((name) => name !== "")
}

// The ids of contacts that share a name with at least one other contact in the
// list, so the Contacts page can mark them "Possible duplicate". Two contacts
// match when the name shown for one or its real name equals either name of the
// other, ignoring capitals, accents and extra spaces. It is a hint only: two
// people can share a name. Archived contacts count, as in `findContactWithSameName`.
export function idsOfContactsSharingAName(participants: Participant[]): Set<string> {
  const contactIdsByName = new Map<string, Set<string>>()
  for (const participant of participants) {
    for (const comparableName of comparableNamesOfContact(participant)) {
      const contactIds = contactIdsByName.get(comparableName) ?? new Set<string>()
      contactIds.add(participant.participant_id)
      contactIdsByName.set(comparableName, contactIds)
    }
  }
  const duplicateContactIds = new Set<string>()
  for (const contactIds of contactIdsByName.values()) {
    if (contactIds.size > 1) {
      contactIds.forEach((contactId) => duplicateContactIds.add(contactId))
    }
  }
  return duplicateContactIds
}
