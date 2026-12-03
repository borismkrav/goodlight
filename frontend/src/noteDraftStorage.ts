import type { PlanNoteDraft } from "./hooks/usePlanNote.ts"

// What this browser keeps of a note's words that the server has not stored yet.
// A note saves 1.5 seconds after the last keystroke, and a save can fail (the
// connection is down). While the words exist only in the open editor, closing
// the tab or reloading loses them. So each save attempt first copies the words
// here, the copy is removed once the server has stored them, and the next time
// the note opens, words still here are put back and sent. Every read returns
// null when nothing is stored or the browser has no storage, and every write
// ignores a failure (private windows, a full disk), because the draft is a
// safety net and not the saved note.

const NOTE_DRAFT_STORAGE_KEY_PREFIX = "plan-note-draft:"

// A stored draft also keeps the note revision its words started from. When the
// words are sent after a reload, the server then compares against that
// revision, so words typed offline cannot silently replace a newer note that
// another tab saved meanwhile. A copy written by an older version of the app
// has no revision, which reads as null.
export type StoredNoteDraft = PlanNoteDraft & {
  baseContentRevision: number | null
}

function storageKeyForNote(planNoteId: string): string {
  return `${NOTE_DRAFT_STORAGE_KEY_PREFIX}${planNoteId}`
}

// Turns a stored string back into a draft, or null when it is not one. The
// string came from this browser's storage, which any older version of the app
// or the person could have changed, so each part is checked before it reaches
// the editor: the words must be text and the editor state an object with a
// `root`, as the server also requires.
export function parseStoredNoteDraft(storedText: string | null): StoredNoteDraft | null {
  if (storedText === null) {
    return null
  }
  let parsedValue: unknown
  try {
    parsedValue = JSON.parse(storedText)
  } catch {
    return null
  }
  if (typeof parsedValue !== "object" || parsedValue === null) {
    return null
  }
  const { contentJson, contentText, baseContentRevision } = parsedValue as Record<string, unknown>
  const isEditorState = typeof contentJson === "object" && contentJson !== null && "root" in contentJson
  if (!isEditorState || typeof contentText !== "string") {
    return null
  }
  return {
    contentJson: contentJson as PlanNoteDraft["contentJson"],
    contentText,
    baseContentRevision: typeof baseContentRevision === "number" ? baseContentRevision : null,
  }
}

// Whether a stored draft should replace what the server sent. It should when its
// words differ from the stored note's words: then the draft holds typing the
// server never received. Equal words mean the server already has them and the
// copy is left over. Only the plain words are compared, because the server
// returns the editor state with its keys in another order, so comparing the
// states would always say "different". A change that only alters formatting
// (bold, a heading level) is therefore not restored.
export function shouldRestoreStoredDraft({
  storedDraft,
  loadedContentText,
}: {
  storedDraft: PlanNoteDraft | null
  loadedContentText: string
}): boolean {
  return storedDraft !== null && storedDraft.contentText !== loadedContentText
}

export function readStoredNoteDraft(planNoteId: string): StoredNoteDraft | null {
  try {
    return parseStoredNoteDraft(window.localStorage.getItem(storageKeyForNote(planNoteId)))
  } catch {
    return null
  }
}

export function writeStoredNoteDraft(planNoteId: string, draft: StoredNoteDraft): void {
  try {
    window.localStorage.setItem(storageKeyForNote(planNoteId), JSON.stringify(draft))
  } catch {
    // Storage is unavailable or full. The words stay in the editor.
  }
}

export function clearStoredNoteDraft(planNoteId: string): void {
  try {
    window.localStorage.removeItem(storageKeyForNote(planNoteId))
  } catch {
    // Nothing to remove if the browser has no storage.
  }
}
