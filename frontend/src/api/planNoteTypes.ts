// The shapes of the plan note routes. They mirror `plan_note_models.py`.

// The longest title the server accepts, in characters.
export const MAX_NOTE_TITLE_LENGTH = 200

// The most plain-text characters a note's content may have, as the server counts
// them (`NOTE_TEXT_MAX_CHARACTERS` in `plan_note_models.py`).
export const MAX_NOTE_TEXT_LENGTH = 50000

// A note's rich text as the editor saves it: Lexical's serialized editor state,
// an object with a `root`. The server stores it as JSON and hands it back
// unchanged, so the screen does not look inside it.
export type NoteEditorState = Record<string, unknown>

// One note with its full content. `content_json` is null for a note nobody has
// typed in yet, and `title` is an empty string for a note with no name.
export type PlanNote = {
  plan_note_id: string
  plan_id: string
  title: string
  content_json: NoteEditorState | null
  content_text: string
  // Goes up by one on every content save. The editor sends the revision its
  // text started from with each save, and the API answers 409 when another tab
  // saved a newer one first.
  content_revision: number
  created_at: string
  updated_at: string
}

// One note as the rail lists it. `preview_text` is the first 200 characters of
// the note's plain text, and the editor state is left out.
export type PlanNoteSummary = {
  plan_note_id: string
  title: string
  preview_text: string
  created_at: string
  updated_at: string
}

// What an autosave sends: the revision the editor's text started from, the
// whole editor state, and the same content as plain text.
export type PlanNoteContentUpdate = {
  base_content_revision: number
  content_json: NoteEditorState
  content_text: string
}
