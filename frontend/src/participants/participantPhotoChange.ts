// What the contact form will do with the contact's photo when Save is pressed.
// The form keeps the choice on screen and sends nothing until Save, because an
// Add contact form has no contact id to upload a photo to, and because Cancel
// must leave the stored photo as it was.

import { removeParticipantPhoto, uploadParticipantPhoto } from "../api/participantClient.ts"
import type { Participant } from "../api/participantTypes.ts"

// "unchanged" keeps the stored photo (or the lack of one). "replace" uploads
// `file` as the new photo; `previewUrl` is the short address the browser made for
// the file (`URL.createObjectURL`), so the form can show it before it is
// uploaded. "remove" deletes the stored photo.
export type ParticipantPhotoChange =
  | { kind: "unchanged" }
  | { kind: "replace"; file: File; previewUrl: string }
  | { kind: "remove" }

export const UNCHANGED_PHOTO: ParticipantPhotoChange = { kind: "unchanged" }

// The change that makes the contact show no photo. A contact with a stored photo
// needs it deleted. A contact with none, such as one being added, only needs the
// file that was picked forgotten, so nothing is sent.
export function photoChangeThatShowsNoPhoto(storedPhotoUrl: string | null): ParticipantPhotoChange {
  return storedPhotoUrl === null ? UNCHANGED_PHOTO : { kind: "remove" }
}

// Sends the photo change for a contact that is already stored. Resolves with the
// contact as the API returns it afterwards, with its new `photo_url`, or with the
// same contact when there is nothing to send.
export async function sendPhotoChange(
  savedParticipant: Participant,
  photoChange: ParticipantPhotoChange,
): Promise<Participant> {
  switch (photoChange.kind) {
    case "unchanged":
      return savedParticipant
    case "replace":
      return uploadParticipantPhoto(savedParticipant.participant_id, photoChange.file)
    case "remove":
      return removeParticipantPhoto(savedParticipant.participant_id)
  }
}
