import { motion } from "motion/react"
import type { Participant } from "../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../participants/participantNames.ts"
import { Button } from "../Button.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { ArchivedChip } from "./ArchivedChip.tsx"
import { PossibleDuplicateChip } from "./PossibleDuplicateChip.tsx"
import { ParticipantAvatar } from "./ParticipantAvatar.tsx"
import { ParticipantContactChannels } from "./ParticipantContactChannels.tsx"
import { planCountLabelOf, type ParticipantMenuControls } from "./participantMenu.ts"
import { ParticipantOptionsMenu } from "./ParticipantOptionsMenu.tsx"
import { useArchivedDimmingMotionProps } from "./useArchivedDimmingMotionProps.ts"

// The most channels a card lists before "+N more", so cards in one row stay
// about the same height.
const MAXIMUM_CARD_CHANNELS = 3

type ParticipantCardProps = {
  participant: Participant
  menuControls: ParticipantMenuControls
  // True when another contact has the same name, so the card shows "Possible duplicate".
  isPossibleDuplicate: boolean
  // Called when the card is pressed: the Contacts page opens the contact's
  // details dialog.
  onOpen: () => void
}

// One contact as a card on the Contacts page: the avatar, the name, an Archived
// chip when the contact is archived, the ways to reach them, a preview of the
// notes, and how many plans they are on. Pressing the card opens the contact's
// details dialog, which is read-only; the ellipsis menu has Edit, Archive or
// Unarchive, and Delete. An archived card is dimmed, but stays pressable,
// because the person may want to read the contact or unarchive it. A contact
// with a display name has the real name under it, so it is not lost.
//
// The card is not itself a button, because it holds the ellipsis menu button and
// a button cannot contain another button. The contact's name is the real button
// ("Open Maria Garcia"): the keyboard and screen readers use it. A mouse click
// anywhere on the card reaches the same `onOpen`, because a click on the name
// button bubbles up to the card's `onClick`.
export function ParticipantCard({ participant, menuControls, isPossibleDuplicate, onOpen }: ParticipantCardProps) {
  const legalName = legalNameShownUnderDisplayNameOf(participant)
  const archivedDimmingMotionProps = useArchivedDimmingMotionProps(participant.is_archived)

  return (
    <motion.div
      className="group relative flex min-w-0 flex-1 cursor-pointer flex-col gap-4 rounded-shape-md border border-surface-container-high bg-surface-container-low p-4 transition-colors duration-short hover:border-outline"
      {...archivedDimmingMotionProps}
      onClick={onOpen}
    >
      <div className="flex items-start gap-3">
        <ParticipantAvatar participant={participant} size="md" />
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <Button
            type="button"
            aria-label={`Open ${participantNameOf(participant)}`}
            className="block min-w-0 cursor-pointer text-left"
          >
            <TruncatedText
              text={participantNameOf(participant)}
              as="div"
              className="text-title-md font-semibold text-on-surface transition-colors group-hover:text-primary"
            />
          </Button>
          {legalName === null ? null : (
            <TruncatedText text={legalName} as="div" className="text-body-md text-outline" />
          )}
          <div className="flex flex-wrap gap-2 empty:hidden">
            <ArchivedChip isArchived={participant.is_archived} />
            <PossibleDuplicateChip isPossibleDuplicate={isPossibleDuplicate} />
          </div>
        </div>
        <ParticipantOptionsMenu isArchived={participant.is_archived} menuControls={menuControls} />
      </div>
      {participant.contact_channels.length === 0 ? (
        <p className="text-body-md text-outline">No contact details yet</p>
      ) : (
        <ParticipantContactChannels
          contactChannels={participant.contact_channels}
          maximumShownChannels={MAXIMUM_CARD_CHANNELS}
        />
      )}
      {participant.notes_text === "" ? null : (
        <TruncatedText
          text={participant.notes_text}
          as="div"
          maxLines={2}
          className="border-t border-surface-container-high/60 pt-3 text-body-md text-on-surface-variant"
        />
      )}
      <p className="mt-auto text-body-sm text-outline">{planCountLabelOf(participant.plan_count)}</p>
    </motion.div>
  )
}
