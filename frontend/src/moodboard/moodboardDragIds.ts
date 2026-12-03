// The ids the drag library (dnd-kit) is given on the Moodboard tab. A picture tile
// and a folder section are both draggable or droppable in one drag context, and
// their database ids could not tell them apart, so each id starts with its kind.
// Parsing the id back tells a drop handler what was dragged and what it was
// dropped on.

export type MoodboardDragItem =
  | { kind: "reference"; planReferenceId: string }
  // A folder section, or the unsorted pictures when `planReferenceFolderId` is null.
  | { kind: "folder"; planReferenceFolderId: string | null }

const UNSORTED_FOLDER_TEXT = "none"

export function referenceDragId(planReferenceId: string): string {
  return `reference:${planReferenceId}`
}

export function folderDragId(planReferenceFolderId: string | null): string {
  return `folder:${planReferenceFolderId ?? UNSORTED_FOLDER_TEXT}`
}

// Reads an id made by one of the functions above, or null for any other id.
export function parseMoodboardDragId(dragId: string | number): MoodboardDragItem | null {
  const [kind, value] = String(dragId).split(":")
  if (value === undefined) {
    return null
  }
  if (kind === "reference") {
    return { kind: "reference", planReferenceId: value }
  }
  if (kind === "folder") {
    return { kind: "folder", planReferenceFolderId: value === UNSORTED_FOLDER_TEXT ? null : value }
  }
  return null
}
