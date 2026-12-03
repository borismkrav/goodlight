// The rule the "new name" fields share: a name that is already on the list is
// refused. The mood board's New folder field and the Shots tab's Add location
// form both use it, so the two compare names the same way and word the
// refusal the same way.

// Writes a name so two spellings of one name compare as equal: the same
// letters in upper or lower case, and an accented letter stored as one
// character or as a letter plus a combining mark. macOS stores file names in
// the second form while a name typed in a browser or sent by the API usually
// has the first, so without this, `Café.jpg` would not match itself.
export function normalizeNameForComparison(name: string): string {
  return name.normalize("NFC").trim().toLowerCase()
}

// True when `candidateName` is the same as one of `existingNames`, ignoring
// letter case and outer spaces. A blank candidate is never taken, because a
// blank name is refused for a different reason (there is nothing to name).
export function isNameTaken(existingNames: string[], candidateName: string): boolean {
  const wantedName = normalizeNameForComparison(candidateName)
  if (wantedName === "") {
    return false
  }
  return existingNames.some((existingName) => normalizeNameForComparison(existingName) === wantedName)
}

// The helper text shown under a name field when `isNameTaken` is true, for
// example `A folder with the name "Poses" already exists.`. `itemKind` is the
// lower-case singular word for what is being named ("folder", "location").
export function buildNameTakenMessage(itemKind: string, candidateName: string): string {
  return `A ${itemKind} with the name "${candidateName.trim()}" already exists.`
}
