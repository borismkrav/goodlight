import { SegmentedToggle, type SegmentedToggleChoice } from "../SegmentedToggle.tsx"

// How the Contacts page lays its contacts out: "list" is one row per contact,
// "cards" is a grid of cards.
export type ParticipantView = "list" | "cards"

const participantViewChoices: SegmentedToggleChoice<ParticipantView>[] = [
  { value: "list", label: "List", iconName: "format_list_bulleted" },
  { value: "cards", label: "Cards", iconName: "grid_view" },
]

type ParticipantViewToggleProps = {
  participantView: ParticipantView
  onParticipantViewChange: (participantView: ParticipantView) => void
}

// The switch in the Contacts page's header between the list and the cards. It is
// the same `SegmentedToggle` as the Plans page and the Moodboard tab use, so the
// three look and slide alike.
export function ParticipantViewToggle({ participantView, onParticipantViewChange }: ParticipantViewToggleProps) {
  return (
    <SegmentedToggle
      ariaLabel="Contacts view"
      choices={participantViewChoices}
      selectedValue={participantView}
      onSelect={onParticipantViewChange}
    />
  )
}
