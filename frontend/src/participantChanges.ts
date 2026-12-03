// The person's contacts are shown by more than one screen at once: the Contacts
// page, the Contacts item in the left nav, and the picker on a plan's People
// tab. When one of them creates, edits, archives, or deletes a contact, the
// others must load the list again. Every such change calls
// `notifyParticipantsChanged`, and each screen that holds the list subscribes
// while it is mounted. A change that also affects a plan's people (a delete
// removes the person from every plan) is picked up by the People tab, which
// loads its own list again when it mounts.

import { createChangeNotifier } from "./changeNotifier.ts"

const participantChangeNotifier = createChangeNotifier()

export const subscribeToParticipantChanges = participantChangeNotifier.subscribe

export function notifyParticipantsChanged(): void {
  participantChangeNotifier.notify()
}
