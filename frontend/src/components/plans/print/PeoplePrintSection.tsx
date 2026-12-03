import type { PlanParticipant } from "../../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../../participants/participantNames.ts"
import { ParticipantAvatar } from "../../participants/ParticipantAvatar.tsx"
import { ContactChannelIcon } from "../../profiles/ContactChannelIcon.tsx"
import { contactChannelOptionOf, displayedContactAddressOf } from "../../profiles/contactChannelOptions.ts"
import { ReadOnlyRichText } from "../notes/ReadOnlyRichText.tsx"
import { PrintChip, PrintEmptyMessage } from "./PrintSectionParts.tsx"

// The People tab on paper: everyone on the shoot in the order they were added,
// each with their role, every way to reach them, and their notes, so the sheet
// can be handed to the crew or kept on set. A person is kept on one page, so a
// phone number is never cut from the name above it. A contact the person
// archived after adding them is still on the plan, so it is still printed.
export function PeoplePrintSection({ planParticipants }: { planParticipants: PlanParticipant[] }) {
  if (planParticipants.length === 0) {
    return <PrintEmptyMessage message="Nobody is on this plan yet." />
  }

  return (
    <ul className="flex flex-col gap-4">
      {planParticipants.map((planParticipant) => {
        const legalNameUnderDisplayName = legalNameShownUnderDisplayNameOf(planParticipant)
        const notesJson = planParticipant.notes_json
        const hasNotes = notesJson !== null && planParticipant.notes_text.trim() !== ""
        return (
          <li
            key={planParticipant.plan_participant_id}
            className="flex flex-col gap-4 rounded-shape-md border border-surface-container-high bg-surface-container p-5 break-inside-avoid"
          >
            <div className="flex items-center gap-4">
              <ParticipantAvatar participant={planParticipant} size="md" />
              <div className="flex min-w-0 flex-1 flex-col">
                <span className="text-title-lg text-on-surface">{participantNameOf(planParticipant)}</span>
                {legalNameUnderDisplayName !== null ? (
                  <span className="text-body-sm text-outline">{legalNameUnderDisplayName}</span>
                ) : null}
              </div>
              <PrintChip
                iconName="badge"
                label={planParticipant.plan_role}
                className="bg-primary-container/15 text-primary"
              />
            </div>
            {planParticipant.contact_channels.length === 0 ? null : (
              <ul className="grid grid-cols-2 gap-x-6 gap-y-2">
                {planParticipant.contact_channels.map((contactChannel) => (
                  <li key={contactChannel.contact_channel_id} className="flex items-center gap-3">
                    <ContactChannelIcon channelType={contactChannel.channel_type} size="md" className="shrink-0 text-primary" />
                    <span className="flex min-w-0 flex-col">
                      <span className="text-label-md text-outline">{contactChannelOptionOf(contactChannel.channel_type).label}</span>
                      <span className="text-body-md break-all text-on-surface">
                        {displayedContactAddressOf(contactChannel.channel_type, contactChannel.contact_address)}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            {hasNotes ? (
              <div className="flex flex-col gap-2 border-t border-surface-container-high pt-4">
                <span className="eyebrow-label">Notes</span>
                <ReadOnlyRichText editorState={notesJson} ariaLabel={`Notes about ${participantNameOf(planParticipant)}`} />
              </div>
            ) : null}
          </li>
        )
      })}
    </ul>
  )
}
