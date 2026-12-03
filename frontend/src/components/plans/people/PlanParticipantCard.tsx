import { useId, useState, type FormEvent } from "react"
import type { PlanParticipant } from "../../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../../participants/participantNames.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { AnimatedHeight } from "../../AnimatedHeight.tsx"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { OptionsMenuButton, type OptionsMenuItem } from "../../OptionsMenuButton.tsx"
import { ArchivedChip } from "../../participants/ArchivedChip.tsx"
import { ParticipantAvatar } from "../../participants/ParticipantAvatar.tsx"
import { ParticipantContactChannels } from "../../participants/ParticipantContactChannels.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { PlanItemCard } from "../PlanItemParts.tsx"
import { PlanRoleField } from "./PlanRoleField.tsx"
import { isPlanRoleComplete, trimmedPlanRoleOf } from "./planRoles.ts"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

// How many of the person's contact channels the card lists before "+N more".
const MAXIMUM_SHOWN_CHANNELS = 4

type PlanParticipantCardProps = {
  planParticipant: PlanParticipant
  // Saves the new role. Resolves true when it was saved, so the editor can close.
  onChangeRole: (planParticipantId: string, planRole: string) => Promise<boolean>
  // Takes the person off the plan. The contact stays in the contact list.
  onRemove: (planParticipantId: string) => void
}

type RoleEditorProps = {
  initialRole: string
  onSave: (planRole: string) => Promise<boolean>
  onCancel: () => void
}

// The inline editor that replaces the role chip while the role is changed. It is
// a form, so Enter saves, and Escape cancels when the suggestion list is closed.
function RoleEditor({ initialRole, onSave, onCancel }: RoleEditorProps) {
  const roleInputId = useId()
  const [roleDraft, setRoleDraft] = useState(initialRole)
  const { isSaving, save } = useConfirmedSave({ onSaved: onCancel })
  const canSave = isPlanRoleComplete(roleDraft) && !isSaving

  async function saveRole(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (!canSave) {
      return
    }
    await save(() => onSave(trimmedPlanRoleOf(roleDraft)))
  }

  return (
    <form
      onSubmit={(submitEvent) => void saveRole(submitEvent)}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Escape") {
          onCancel()
        }
      }}
      className="flex flex-col gap-2"
    >
      <label htmlFor={roleInputId} className="eyebrow-label">
        Role
      </label>
      <PlanRoleField role={roleDraft} onRoleChange={setRoleDraft} inputId={roleInputId} shouldFocusOnMount />
      <div className="flex items-center gap-2">
        <Button type="submit" disabled={!canSave} className={PRIMARY_BUTTON_CLASS_NAME}>
          Save role
        </Button>
        <Button type="button" className={SECONDARY_BUTTON_CLASS_NAME} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}

// One person on the plan: their avatar and name, the role they have on this
// shoot as a prominent chip, how to reach them, and a preview of their notes.
// A display name is shown as the name with the real name under it. A contact
// the person archived after adding them stays on the plan, and carries an
// "Archived" chip so it is clear why they are not offered for other plans. The
// menu changes the role or removes the person from this plan; it never deletes
// the contact, which is done on the Contacts page. The card eases to its new
// height when the role editor opens or closes.
export function PlanParticipantCard({ planParticipant, onChangeRole, onRemove }: PlanParticipantCardProps) {
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const [isEditingRole, setIsEditingRole] = useState(false)

  const participantName = participantNameOf(planParticipant)
  const legalNameUnderDisplayName = legalNameShownUnderDisplayNameOf(planParticipant)
  const hasContactChannels = planParticipant.contact_channels.length > 0
  const hasNotes = planParticipant.notes_text.trim() !== ""

  const menuItems: OptionsMenuItem[] = [
    { label: "Change role", iconName: "edit", onSelect: () => setIsEditingRole(true) },
    {
      label: "Remove from plan",
      iconName: "person_remove",
      isDestructive: true,
      onSelect: () => onRemove(planParticipant.plan_participant_id),
    },
  ]

  return (
    <PlanItemCard isSuggestion={false} className="min-w-0 flex-1 p-4">
      <AnimatedHeight>
        <div className="flex flex-col gap-4">
          <div className="flex items-start gap-3">
            <ParticipantAvatar participant={planParticipant} size="md" />
            <div className="flex min-w-0 flex-1 flex-col">
              <TruncatedText as="div" text={participantName} className="text-title-md font-semibold text-on-surface" />
              {legalNameUnderDisplayName !== null ? (
                <TruncatedText as="div" text={legalNameUnderDisplayName} className="text-body-md text-outline" />
              ) : null}
            </div>
            <OptionsMenuButton
              isOpen={isMenuOpen}
              placement="floating"
              menuItems={menuItems}
              onToggle={() => setIsMenuOpen(!isMenuOpen)}
              onClose={() => setIsMenuOpen(false)}
            />
          </div>
          {isEditingRole ? (
            <RoleEditor
              initialRole={planParticipant.plan_role}
              onSave={(planRole) => onChangeRole(planParticipant.plan_participant_id, planRole)}
              onCancel={() => setIsEditingRole(false)}
            />
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex min-w-0 items-center gap-2 rounded-full bg-primary-container/15 px-3 py-1 text-label-lg font-medium text-primary">
                <MaterialIcon size="sm" name="badge" />
                <TruncatedText text={planParticipant.plan_role} />
              </span>
              <ArchivedChip isArchived={planParticipant.is_archived} />
            </div>
          )}
          {hasContactChannels ? (
            <ParticipantContactChannels
              contactChannels={planParticipant.contact_channels}
              maximumShownChannels={MAXIMUM_SHOWN_CHANNELS}
            />
          ) : null}
          {hasNotes ? (
            <TruncatedText as="div" text={planParticipant.notes_text} maxLines={3} className="text-body-md text-on-surface-variant" />
          ) : null}
        </div>
      </AnimatedHeight>
    </PlanItemCard>
  )
}
