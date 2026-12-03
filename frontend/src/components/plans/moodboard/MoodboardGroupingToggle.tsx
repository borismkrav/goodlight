import { SegmentedToggle, type SegmentedToggleChoice } from "../../SegmentedToggle.tsx"

// How the pictures of the board are grouped: "folders" draws one section per
// folder (and one for the unsorted pictures), "flat" draws every picture one
// after another with no folder headings.
export type MoodboardGrouping = "folders" | "flat"

const moodboardGroupingChoices: SegmentedToggleChoice<MoodboardGrouping>[] = [
  { value: "folders", label: "Folders", iconName: "folder" },
  { value: "flat", label: "Flat", iconName: "view_agenda" },
]

type MoodboardGroupingToggleProps = {
  moodboardGrouping: MoodboardGrouping
  // True while the board has no folders: there is nothing to group, so the
  // switch stays on "flat" and cannot be changed.
  isDisabled: boolean
  // True in the Moodboard tab's header, where space is tight, so the labels
  // are drawn only on a wide page. The export dialog passes false: it has room
  // for the labels at every width.
  areLabelsHiddenOnNarrowPage: boolean
  onMoodboardGroupingChange: (moodboardGrouping: MoodboardGrouping) => void
}

// The switch in the Moodboard tab's header, to the right of the List / Cards
// switch, between the board with its folders and the board as one flat run of
// pictures. It is the same `SegmentedToggle` as `MoodboardViewToggle`.
export function MoodboardGroupingToggle({
  moodboardGrouping,
  isDisabled,
  areLabelsHiddenOnNarrowPage,
  onMoodboardGroupingChange,
}: MoodboardGroupingToggleProps) {
  return (
    <SegmentedToggle
      ariaLabel="Moodboard grouping"
      areLabelsHiddenOnNarrowPage={areLabelsHiddenOnNarrowPage}
      choices={moodboardGroupingChoices}
      selectedValue={moodboardGrouping}
      isDisabled={isDisabled}
      onSelect={onMoodboardGroupingChange}
    />
  )
}
