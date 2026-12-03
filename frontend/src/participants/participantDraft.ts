// The contact form's working copy. The form edits a draft on screen and sends
// nothing until Save, so these functions turn a stored contact into a draft and
// a draft into the request body. They hold the rules that are easy to get wrong
// in a component: which rows are dropped, and when the notes count as empty.

import type { NoteEditorState } from "../api/planNoteTypes.ts"
import type { Participant, ParticipantEntryRequest } from "../api/participantTypes.ts"
import type { ContactChannelType } from "../api/types.ts"

// One row of the channel list in the form. `draftKey` identifies the row while
// the person adds and removes rows, because a row has no id until it is saved,
// and the position in the list changes when an earlier row is removed.
export type ContactChannelDraft = {
  draftKey: string
  channelType: ContactChannelType
  contactAddress: string
}

// The notes the editor last reported: its saved state and the same text as
// plain text.
export type NotesDraft = {
  contentJson: NoteEditorState | null
  contentText: string
}

export type ParticipantDraft = {
  firstName: string
  lastName: string
  displayName: string
  contactChannelDrafts: ContactChannelDraft[]
  notesDraft: NotesDraft
}

// A new row starts as an email, the most common way to reach someone, as on the
// settings page.
export function buildEmptyContactChannelDraft(draftKey: string): ContactChannelDraft {
  return { draftKey, channelType: "email", contactAddress: "" }
}

// The draft the form starts from: empty for a new contact, or the stored values
// of the contact being edited. A stored name that is null becomes an empty
// field, because the inputs hold text.
export function buildDraftOf(participantToEdit: Participant | null): ParticipantDraft {
  if (participantToEdit === null) {
    return {
      firstName: "",
      lastName: "",
      displayName: "",
      contactChannelDrafts: [],
      notesDraft: { contentJson: null, contentText: "" },
    }
  }
  return {
    firstName: participantToEdit.first_name ?? "",
    lastName: participantToEdit.last_name ?? "",
    displayName: participantToEdit.display_name ?? "",
    contactChannelDrafts: participantToEdit.contact_channels.map((contactChannel) => ({
      draftKey: contactChannel.contact_channel_id,
      channelType: contactChannel.channel_type,
      contactAddress: contactChannel.contact_address,
    })),
    notesDraft: { contentJson: participantToEdit.notes_json, contentText: participantToEdit.notes_text },
  }
}

// True when the draft has a first name or a last name. This is the API's rule:
// a display name alone does not say who the person is, so it does not count.
export function hasFirstOrLastName(draft: ParticipantDraft): boolean {
  return draft.firstName.trim() !== "" || draft.lastName.trim() !== ""
}

// The three names of the draft in the shape of a stored contact, where a blank
// field is null. The photo row draws initials from them while the person types,
// and the initials code treats an empty string as a name that is present.
export function namesOf(draft: ParticipantDraft): Pick<Participant, "first_name" | "last_name" | "display_name"> {
  return {
    first_name: draft.firstName.trim() === "" ? null : draft.firstName.trim(),
    last_name: draft.lastName.trim() === "" ? null : draft.lastName.trim(),
    display_name: draft.displayName.trim() === "" ? null : draft.displayName.trim(),
  }
}

// The request body for the draft. A row with no address is dropped, because the
// person added a row and then left it empty, and the API would refuse a blank
// address. Notes with no words are sent as no notes, so an editor that holds one
// empty paragraph does not leave a stored state behind.
export function buildEntryRequestOf(draft: ParticipantDraft): ParticipantEntryRequest {
  const filledContactChannelDrafts = draft.contactChannelDrafts.filter(
    (contactChannelDraft) => contactChannelDraft.contactAddress.trim() !== "",
  )
  const hasNotes = draft.notesDraft.contentText.trim() !== ""
  return {
    first_name: draft.firstName,
    last_name: draft.lastName,
    display_name: draft.displayName,
    notes_json: hasNotes ? draft.notesDraft.contentJson : null,
    notes_text: hasNotes ? draft.notesDraft.contentText : "",
    contact_channels: filledContactChannelDrafts.map((contactChannelDraft) => ({
      channel_type: contactChannelDraft.channelType,
      contact_address: contactChannelDraft.contactAddress,
    })),
  }
}
