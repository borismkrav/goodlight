import { useId } from "react"
import type { Participant } from "../../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../../participants/participantNames.ts"
import { Button } from "../../Button.tsx"
import { DropdownSelect, type DropdownSelectChoice } from "../../DropdownSelect.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { ParticipantAvatar } from "../../participants/ParticipantAvatar.tsx"
import { PlanRoleField } from "./PlanRoleField.tsx"

type AddPlanParticipantRowProps = {
  participantId: string
  role: string
  // The contacts this row may pick: not archived, not on the plan, and not
  // already chosen in another row. The row's own contact is included.
  choosableParticipants: Participant[]
  // True while the form is sending, so a row cannot change under the request.
  isDisabled: boolean
  onParticipantChange: (participantId: string) => void
  onRoleChange: (role: string) => void
  onRemove: () => void
}

// The text of a contact in the dropdown. Two contacts can share a name, so when
// that happens the real name or the first contact address is added in brackets
// to tell them apart.
function dropdownLabelOf(participant: Participant, choosableParticipants: Participant[]): string {
  const name = participantNameOf(participant)
  const sharesNameWithAnotherContact = choosableParticipants.some(
    (otherParticipant) =>
      otherParticipant.participant_id !== participant.participant_id && participantNameOf(otherParticipant) === name,
  )
  if (!sharesNameWithAnotherContact) {
    return name
  }
  const detail = legalNameShownUnderDisplayNameOf(participant) ?? participant.contact_channels[0]?.contact_address
  return detail === undefined ? name : `${name} (${detail})`
}

// One row of the Add people form: a dropdown of contacts, the role field beside
// it, and an X that removes the row. The X is always at the right end. Under
// 600px of page width the contact and the role stack so each stays readable;
// from 600px they sit side by side and share the space. The dropdown and the role
// field have no visible label, because the row is self-explanatory from their
// placeholders, so each gets a hidden one for screen readers.
export function AddPlanParticipantRow({
  participantId,
  role,
  choosableParticipants,
  isDisabled,
  onParticipantChange,
  onRoleChange,
  onRemove,
}: AddPlanParticipantRowProps) {
  const contactLabelId = useId()
  const roleInputId = useId()
  const choices: DropdownSelectChoice<string>[] = choosableParticipants.map((participant) => ({
    value: participant.participant_id,
    label: dropdownLabelOf(participant, choosableParticipants),
    leadingIcon: <ParticipantAvatar participant={participant} size="sm" />,
  }))

  return (
    <div className="flex items-start gap-3">
      <span id={contactLabelId} className="sr-only">
        Contact
      </span>
      <label htmlFor={roleInputId} className="sr-only">
        Role on this shoot
      </label>
      <div className="flex min-w-0 flex-1 flex-col gap-3 page-medium:flex-row">
        <DropdownSelect
          labelId={contactLabelId}
          choices={choices}
          selectedValue={participantId}
          onSelect={onParticipantChange}
          isDisabled={isDisabled}
          widthClassName="min-w-0 page-medium:flex-1"
          placeholderLabel="Choose a contact"
        />
        <div className="min-w-0 page-medium:flex-1">
          <PlanRoleField role={role} onRoleChange={onRoleChange} inputId={roleInputId} />
        </div>
      </div>
      <Button
        type="button"
        aria-label="Remove this row"
        disabled={isDisabled}
        className="flex size-control-md shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-60"
        onClick={onRemove}
      >
        <MaterialIcon size="md" name="close" />
      </Button>
    </div>
  )
}
