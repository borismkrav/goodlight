import { FilterMenuFrame } from "../FilterMenuFrame.tsx"
import { FilterMenuSectionTitle } from "../FilterMenuSectionTitle.tsx"
import { FilterOptionRow, SortOptionRow } from "../FilterOptionRow.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import {
  DEFAULT_PARTICIPANT_SORT_ORDER,
  participantSortOptions,
  type ParticipantSortOrder,
} from "../../participants/participantSortOrder.ts"

type ParticipantFilterMenuProps = {
  sortOrder: ParticipantSortOrder
  showArchivedParticipants: boolean
  archivedParticipantCount: number
  onSortOrderChange: (sortOrder: ParticipantSortOrder) => void
  onShowArchivedParticipantsChange: (showArchivedParticipants: boolean) => void
}

// The Filters menu on the Contacts page, built from the same pieces as the plans
// page's menu. "Sort by" is a group of radio rows, one per order, so exactly one
// order applies. Below it, "Show archived" adds the archived contacts to the
// list. The button is tinted when either differs from its starting value.
export function ParticipantFilterMenu({
  sortOrder,
  showArchivedParticipants,
  archivedParticipantCount,
  onSortOrderChange,
  onShowArchivedParticipantsChange,
}: ParticipantFilterMenuProps) {
  const isChanged = showArchivedParticipants || sortOrder !== DEFAULT_PARTICIPANT_SORT_ORDER

  return (
    <FilterMenuFrame tooltipLabel="Sort and filter contacts" isChanged={isChanged}>
      <FilterMenuSectionTitle title="Sort by" />
      {participantSortOptions.map((sortOption) => (
        <SortOptionRow
          key={sortOption.sortOrder}
          isSelected={sortOrder === sortOption.sortOrder}
          onSelect={() => onSortOrderChange(sortOption.sortOrder)}
        >
          <TruncatedText text={sortOption.label} />
        </SortOptionRow>
      ))}
      <div className="my-1 border-t border-surface-container-high" />
      <FilterOptionRow
        isChecked={showArchivedParticipants}
        count={archivedParticipantCount}
        onToggle={() => onShowArchivedParticipantsChange(!showArchivedParticipants)}
      >
        <MaterialIcon size="sm" name="archive" className="text-outline" />
        <span>Show archived</span>
      </FilterOptionRow>
    </FilterMenuFrame>
  )
}
