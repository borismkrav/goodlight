import { SegmentedToggle, type SegmentedToggleChoice } from "../../SegmentedToggle.tsx"

// How the pictures of a folder are laid out: "list" is one row per picture with
// its caption and tags beside a thumbnail, "cards" is the masonry layout of
// pictures at their own shape.
export type MoodboardView = "list" | "cards"

const moodboardViewChoices: SegmentedToggleChoice<MoodboardView>[] = [
  { value: "list", label: "List", iconName: "format_list_bulleted" },
  { value: "cards", label: "Cards", iconName: "grid_view" },
]

type MoodboardViewToggleProps = {
  moodboardView: MoodboardView
  onMoodboardViewChange: (moodboardView: MoodboardView) => void
}

// The switch in the Moodboard tab's header between the list and the cards. It is
// the same `SegmentedToggle` as the Plans page's List / Cards / Calendar switch,
// so the two look and slide alike.
export function MoodboardViewToggle({ moodboardView, onMoodboardViewChange }: MoodboardViewToggleProps) {
  return (
    <SegmentedToggle
      ariaLabel="Moodboard view"
      areLabelsHiddenOnNarrowPage
      choices={moodboardViewChoices}
      selectedValue={moodboardView}
      onSelect={onMoodboardViewChange}
    />
  )
}
