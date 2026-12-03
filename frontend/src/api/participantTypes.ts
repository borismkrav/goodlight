// The shapes of the participant routes and the plan participant routes. They
// mirror `participant_models.py`. A participant is a contact of the person who
// may be put on a shoot: a model, a client, an assistant.

import type { ContactChannel, ContactChannelEntryRequest } from "./types.ts"
import type { NoteEditorState } from "./planNoteTypes.ts"

// The longest a first, last, or display name may be, in characters.
export const MAX_PARTICIPANT_NAME_LENGTH = 100

// The longest a person's role on a plan may be, in characters. The role is free
// text, so this is the only limit on it.
export const MAX_PLAN_ROLE_LENGTH = 100

// The most plain-text characters a contact's notes may have, as the server counts
// them (`PARTICIPANT_NOTES_TEXT_MAX_CHARACTERS` in `participant_models.py`).
export const MAX_PARTICIPANT_NOTES_LENGTH = 10000

// The most ways to reach one contact (emails, phone numbers, handles).
export const MAX_CONTACT_CHANNELS_PER_PARTICIPANT = 20

// One contact with its ways to be reached. At least one of `first_name` and
// `last_name` is set. `display_name` is shown instead of the two when present.
// `notes_json` is the rich-text editor's saved state, or null when nothing was
// written, and `notes_text` is the same notes as plain text. An archived
// contact is no longer offered when adding someone to a plan, but stays on the
// plans it is already on. `plan_count` is how many plans the contact is on.
// `photo_url` is where an avatar `<img>` loads the contact's photo from, and
// null when the contact has none; it changes on every upload, so the browser
// never shows an old cached photo.
export type Participant = {
  participant_id: string
  owner_person_id: string
  first_name: string | null
  last_name: string | null
  display_name: string | null
  notes_json: NoteEditorState | null
  notes_text: string
  is_archived: boolean
  created_at: string
  updated_at: string
  contact_channels: ContactChannel[]
  plan_count: number
  photo_updated_at: string | null
  photo_url: string | null
}

// A contact together with the role it has on one plan. `plan_participant_id`
// names this place on the plan when the role is changed or the person is
// removed. `plan_count` still counts all of the contact's plans.
export type PlanParticipant = Participant & {
  plan_participant_id: string
  plan_id: string
  plan_role: string
  added_to_plan_at: string
  // When the row last changed, which today means the last change of the role.
  // It is stored for the record and no screen shows it yet.
  plan_participant_updated_at: string
}

// The body of `POST /api/participants` and of `PUT` on one contact: the whole
// form, so a save replaces the names, the notes, and the list of channels.
// Blank names are sent as empty strings and the API stores them as null.
export type ParticipantEntryRequest = {
  first_name: string
  last_name: string
  display_name: string
  notes_json: NoteEditorState | null
  notes_text: string
  contact_channels: ContactChannelEntryRequest[]
}

// One person in the body of `POST /api/plans/{plan_id}/participants`: a contact
// and the role it will have on the plan.
export type AddPlanParticipantRequest = {
  participant_id: string
  plan_role: string
}

// The body of `POST /api/plans/{plan_id}/participants`: everyone to add, in the
// order they are listed. They are added together or not at all.
export type AddPlanParticipantsRequest = {
  participants: AddPlanParticipantRequest[]
}

// What the same route answers: the id of each new place on the plan. The People
// tab loads the list again, so nothing else comes back.
export type AddedPlanParticipant = {
  plan_participant_id: string
}
