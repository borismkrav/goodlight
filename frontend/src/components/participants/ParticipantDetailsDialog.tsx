import { motion } from "motion/react"
import { useId, useState, type PointerEvent } from "react"
import type { Participant } from "../../api/participantTypes.ts"
import { legalNameShownUnderDisplayNameOf, participantNameOf } from "../../participants/participantNames.ts"
import { useBodyScrollLock } from "../../hooks/useBodyScrollLock.ts"
import { useCloseOnEscape } from "../../hooks/useCloseOnEscape.ts"
import { useDialogPanelMotionProps } from "../../hooks/useOverlayMotion.ts"
import { Button } from "../Button.tsx"
import { DialogBackdrop } from "../DialogBackdrop.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ReadOnlyRichText } from "../plans/notes/ReadOnlyRichText.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { ArchivedChip } from "./ArchivedChip.tsx"
import { ParticipantAvatar } from "./ParticipantAvatar.tsx"
import { ParticipantContactChannels } from "./ParticipantContactChannels.tsx"
import { ParticipantDialogSection } from "./ParticipantDialogSection.tsx"
import {
  PARTICIPANT_DIALOG_BODY_CLASS_NAME,
  PARTICIPANT_DIALOG_PANEL_CLASS_NAME,
} from "./participantDialogStyles.ts"
import { planCountLabelOf, type ParticipantMenuControls } from "./participantMenu.ts"
import { ParticipantOptionsMenu } from "./ParticipantOptionsMenu.tsx"

type ParticipantDetailsDialogProps = {
  participant: Participant
  // The same actions as the card's ellipsis menu. Only the menu's open state is
  // taken from here, because the dialog keeps its own: the card's menu is open
  // when its own ellipsis was pressed, not when the dialog's was.
  menuControls: ParticipantMenuControls
  onClose: () => void
}

// The dialog that shows one contact in full, opened by pressing a contact's
// card: the avatar, the names, the Archived chip, how many plans the contact is
// on, every way to reach them, and their notes as they were written. Nothing in
// it can be typed into. Its ellipsis menu has the card's choices, so Edit
// switches to the edit dialog, and Archive, Unarchive, and Delete work from
// here too. Escape, the Close button, and a press on the dimmed area around the
// dialog close it, except while its menu is open, when Escape or such a press
// closes the menu first.
export function ParticipantDetailsDialog({ participant, menuControls, onClose }: ParticipantDetailsDialogProps) {
  const headingId = useId()
  const panelMotionProps = useDialogPanelMotionProps()
  useBodyScrollLock()
  const [isMenuOpen, setIsMenuOpen] = useState(false)
  const legalName = legalNameShownUnderDisplayNameOf(participant)
  const dialogMenuControls: ParticipantMenuControls = {
    ...menuControls,
    isMenuOpen,
    onToggleMenu: () => setIsMenuOpen(!isMenuOpen),
    onCloseMenu: () => setIsMenuOpen(false),
  }

  // The backdrop is the dimmed area around the dialog. Only a press that starts
  // on the backdrop itself closes the dialog, so a press inside the dialog, or
  // a text selection that ends outside it, does not. While the menu is open the
  // press only closes the menu, which the menu does on its own.
  function closeOnBackdropPointerDown(pointerEvent: PointerEvent<HTMLDivElement>) {
    if (pointerEvent.target === pointerEvent.currentTarget && !isMenuOpen) {
      onClose()
    }
  }

  useCloseOnEscape({ isActive: !isMenuOpen, onClose })

  return (
    <DialogBackdrop onPointerDown={closeOnBackdropPointerDown}>
      <motion.div
        {...panelMotionProps}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        className={PARTICIPANT_DIALOG_PANEL_CLASS_NAME}
      >
        <div className="flex items-start gap-4 border-b border-surface-container-high/60 px-6 py-4">
          <ParticipantAvatar participant={participant} size="lg" />
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <TruncatedText
              id={headingId}
              as="h1"
              text={participantNameOf(participant)}
              className="text-headline-sm font-semibold tracking-tight text-on-surface"
            />
            {legalName === null ? null : <TruncatedText text={legalName} as="div" className="text-body-md text-outline" />}
            <div className="flex flex-wrap items-center gap-2">
              <ArchivedChip isArchived={participant.is_archived} />
              <span className="text-body-sm text-outline">{planCountLabelOf(participant.plan_count)}</span>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <ParticipantOptionsMenu isArchived={participant.is_archived} menuControls={dialogMenuControls} />
            <Button
              type="button"
              aria-label="Close"
              className="cursor-pointer rounded-shape-sm p-1 text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface"
              onClick={onClose}
            >
              <MaterialIcon size="md" name="close" />
            </Button>
          </div>
        </div>

        <ScrollArea className={PARTICIPANT_DIALOG_BODY_CLASS_NAME}>
          <ParticipantDialogSection title="Contact details">
            {participant.contact_channels.length === 0 ? (
              <p className="text-body-md text-outline">No contact details yet</p>
            ) : (
              <ParticipantContactChannels
                contactChannels={participant.contact_channels}
                maximumShownChannels={participant.contact_channels.length}
              />
            )}
          </ParticipantDialogSection>

          <ParticipantDialogSection title="Notes">
            {participant.notes_json === null ? (
              <p className="text-body-md text-outline">No notes yet</p>
            ) : (
              <ReadOnlyRichText editorState={participant.notes_json} ariaLabel="Notes" />
            )}
          </ParticipantDialogSection>
        </ScrollArea>
      </motion.div>
    </DialogBackdrop>
  )
}
