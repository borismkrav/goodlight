import { motion } from "motion/react"
import { useState } from "react"
import type { Participant } from "../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../participants/participantNames.ts"
import { AnimatedHeight } from "../AnimatedHeight.tsx"
import { Button } from "../Button.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { ArchivedChip } from "./ArchivedChip.tsx"
import { PossibleDuplicateChip } from "./PossibleDuplicateChip.tsx"
import { ParticipantAvatar } from "./ParticipantAvatar.tsx"
import { ParticipantContactChannels } from "./ParticipantContactChannels.tsx"
import { planCountLabelOf, type ParticipantMenuControls } from "./participantMenu.ts"
import { ParticipantOptionsMenu } from "./ParticipantOptionsMenu.tsx"
import { useArchivedDimmingMotionProps } from "./useArchivedDimmingMotionProps.ts"

// A collapsed row lists this many channels; an expanded one lists all of them.
const MAXIMUM_ROW_CHANNELS = 2

type ParticipantListRowProps = {
  participant: Participant
  menuControls: ParticipantMenuControls
  // True when another contact has the same name, so the row shows "Possible duplicate".
  isPossibleDuplicate: boolean
}

// One contact as a row on the Contacts page: the avatar and the name on the
// left, the ways to reach them in the middle, and the plan count, the Archived
// chip, and the menu on the right. Under 840px of page width the channels and
// the plan count move under the name instead of beside it, so the row never
// squeezes the name. Under a thin border the row shows the contact's notes on
// one line. Pressing the row expands it to list every channel and the whole
// notes, and pressing it again collapses it. Editing the contact is in the
// ellipsis menu, so a stray press never opens the Edit dialog.
//
// The row is not itself a button, because it holds the ellipsis menu button and
// a button cannot contain another button. The contact's name is the real button,
// with `aria-expanded`, for the keyboard and screen readers. A mouse click
// anywhere on the row reaches the same `toggleExpanded`, because a click on the
// name button bubbles up to the row's `onClick`.
export function ParticipantListRow({ participant, menuControls, isPossibleDuplicate }: ParticipantListRowProps) {
  const legalName = legalNameShownUnderDisplayNameOf(participant)
  const archivedDimmingMotionProps = useArchivedDimmingMotionProps(participant.is_archived)
  const [isExpanded, setIsExpanded] = useState(false)
  // A collapsed row is one line tall, so its parts are centered on a wide page.
  // An expanded row is taller on the channels side, so its parts start at the top.
  const topSectionAlignmentClassName = isExpanded ? "" : "page-expanded:items-center"
  const shownChannelCount = isExpanded ? participant.contact_channels.length : MAXIMUM_ROW_CHANNELS

  function toggleExpanded() {
    setIsExpanded(!isExpanded)
  }

  return (
    <motion.div
      className="group cursor-pointer rounded-shape-md border border-surface-container-high bg-surface-container-low p-4 transition-colors duration-short hover:border-outline"
      {...archivedDimmingMotionProps}
      onClick={toggleExpanded}
    >
      <AnimatedHeight>
        <div className="flex flex-col gap-3">
          <div className={`flex items-start gap-4 ${topSectionAlignmentClassName}`}>
            <ParticipantAvatar participant={participant} size="md" />
            <div
              className={`flex min-w-0 flex-1 flex-col gap-2 page-expanded:flex-row page-expanded:gap-6 ${topSectionAlignmentClassName}`}
            >
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <div className="flex min-w-0 items-center gap-2">
                  <Button
                    type="button"
                    aria-expanded={isExpanded}
                    className="min-w-0 cursor-pointer text-left"
                  >
                    <TruncatedText
                      text={participantNameOf(participant)}
                      className="min-w-0 text-title-md font-semibold text-on-surface transition-colors group-hover:text-primary"
                    />
                  </Button>
                  <ArchivedChip isArchived={participant.is_archived} />
                  <PossibleDuplicateChip isPossibleDuplicate={isPossibleDuplicate} />
                </div>
                {legalName === null ? null : (
                  <TruncatedText text={legalName} as="div" className="text-body-md text-outline" />
                )}
              </div>
              <div className="min-w-0 page-expanded:w-64">
                {participant.contact_channels.length === 0 ? (
                  <p className="text-body-md text-outline">No contact details yet</p>
                ) : (
                  <ParticipantContactChannels
                    contactChannels={participant.contact_channels}
                    maximumShownChannels={shownChannelCount}
                  />
                )}
              </div>
              <p className="shrink-0 text-body-sm whitespace-nowrap text-outline page-expanded:w-32">
                {planCountLabelOf(participant.plan_count)}
              </p>
            </div>
            <ParticipantOptionsMenu isArchived={participant.is_archived} menuControls={menuControls} />
          </div>
          {participant.notes_text === "" ? null : (
            <div className="border-t border-surface-container-high/60 pt-3 text-body-md text-on-surface-variant">
              {isExpanded ? (
                <p className="break-words whitespace-pre-wrap">{participant.notes_text}</p>
              ) : (
                <TruncatedText text={participant.notes_text} as="div" />
              )}
            </div>
          )}
        </div>
      </AnimatedHeight>
    </motion.div>
  )
}
