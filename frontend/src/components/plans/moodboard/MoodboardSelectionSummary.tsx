import { Button } from "../../Button.tsx"

type MoodboardSelectionSummaryProps = {
  selectedCount: number
  // True when every picture on screen is selected. While a tag filter hides
  // pictures, the ones on screen are fewer than the whole board.
  isEveryShownPictureSelected: boolean
  onSelectAll: () => void
  onClearSelection: () => void
}

// The left side of the Moodboard tab's header while select mode is on. It says
// how many pictures are selected, or "Select pictures" while none is, and has
// one button: "Select all" selects every picture on screen, and once they are
// all selected the same button reads "Deselect all" and deselects them without
// leaving select mode. The count is announced to a screen reader as it changes.
export function MoodboardSelectionSummary({
  selectedCount,
  isEveryShownPictureSelected,
  onSelectAll,
  onClearSelection,
}: MoodboardSelectionSummaryProps) {
  const summaryText = selectedCount === 0 ? "Select pictures" : `${selectedCount} selected`
  return (
    <div className="flex shrink-0 items-center gap-2">
      <span aria-live="polite" className="text-body-md font-medium text-on-surface">
        {summaryText}
      </span>
      <Button
        type="button"
        className="flex h-control-md shrink-0 cursor-pointer items-center rounded-shape-sm px-3 text-label-lg text-primary transition-colors hover:bg-primary/10"
        onClick={isEveryShownPictureSelected ? onClearSelection : onSelectAll}
      >
        {isEveryShownPictureSelected ? "Deselect all" : "Select all"}
      </Button>
    </div>
  )
}
