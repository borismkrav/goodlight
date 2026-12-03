import { MaterialIcon } from "../MaterialIcon.tsx"

type PossibleDuplicateChipProps = {
  // True when another contact has the same name (`idsOfContactsSharingAName`).
  isPossibleDuplicate: boolean
}

// The "Possible duplicate" label on a contact's card or row. It has the same
// shape as `ArchivedChip` so the two sit side by side, and it draws nothing when
// the contact has no namesake, so a caller needs no condition of its own. It is a
// hint: two different people can share a name, so nothing is blocked.
export function PossibleDuplicateChip({ isPossibleDuplicate }: PossibleDuplicateChipProps) {
  if (!isPossibleDuplicate) {
    return null
  }
  return (
    <span className="inline-flex shrink-0 items-center gap-1 rounded-shape-xs bg-secondary/10 px-2 py-1 text-label-md text-secondary">
      <MaterialIcon size="xs" name="content_copy" />
      Possible duplicate
    </span>
  )
}
