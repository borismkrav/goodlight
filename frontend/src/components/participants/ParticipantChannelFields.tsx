import { MAX_CONTACT_CHANNELS_PER_PARTICIPANT } from "../../api/participantTypes.ts"
import { MOTION_DURATION_MEDIUM_SECONDS } from "../../motionTokens.ts"
import {
  buildEmptyContactChannelDraft,
  type ContactChannelDraft,
} from "../../participants/participantDraft.ts"
import { Button } from "../Button.tsx"
import { FadeList, FadeListItem } from "../FadeInOut.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { ContactChannelFields } from "../profiles/ContactChannelFields.tsx"
import { dialogTextInputBoxClassName } from "./participantDialogStyles.ts"

type ParticipantChannelRowProps = {
  contactChannelDraft: ContactChannelDraft
  isDisabled: boolean
  onChange: (contactChannelDraft: ContactChannelDraft) => void
  onRemove: () => void
}

// One row of the contact form's channel list: the type and address fields of
// `ContactChannelFields` and a button that removes the row, side by side. The
// row does not wait for a wide page before going side by side, because the
// dialog is drawn outside any page container, so a `page-*` variant never
// applies in it. The address is sent as typed; the API owns the checks and the
// cleanup for each type, and its sentence is shown by the dialog when Save is
// refused.
function ParticipantChannelRow({ contactChannelDraft, isDisabled, onChange, onRemove }: ParticipantChannelRowProps) {
  return (
    <ContactChannelFields
      value={contactChannelDraft}
      onChange={(changedValue) => onChange({ ...contactChannelDraft, ...changedValue })}
      isDisabled={isDisabled}
      areLabelsVisible={false}
      className="flex items-center gap-2"
      typeWidthClassName="w-40 shrink-0"
      addressBoxClassName={dialogTextInputBoxClassName()}
    >
      <Button
        type="button"
        aria-label="Remove this contact detail"
        disabled={isDisabled}
        className="flex size-control-md shrink-0 cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container-highest hover:text-error disabled:cursor-not-allowed disabled:opacity-50"
        onClick={onRemove}
      >
        <MaterialIcon size="md" name="delete" />
      </Button>
    </ContactChannelFields>
  )
}

type ParticipantChannelFieldsProps = {
  contactChannelDrafts: ContactChannelDraft[]
  isDisabled: boolean
  onContactChannelDraftsChange: (contactChannelDrafts: ContactChannelDraft[]) => void
}

// The "Contact details" part of the contact form: the rows for the contact's
// emails, phone numbers, and handles, and a button that adds a row. The rows
// live in the form's draft and nothing is sent until Save, so a row can be
// added and removed freely. The list stops at the same number the API allows. A
// row grows open when it is added and collapses when it is removed, so the rows
// and the button below it slide instead of jumping. Each row carries its own
// space below it, because a gap between rows would not shrink with a leaving row.
export function ParticipantChannelFields({
  contactChannelDrafts,
  isDisabled,
  onContactChannelDraftsChange,
}: ParticipantChannelFieldsProps) {
  const hasReachedMaximum = contactChannelDrafts.length >= MAX_CONTACT_CHANNELS_PER_PARTICIPANT

  function addRow() {
    onContactChannelDraftsChange([...contactChannelDrafts, buildEmptyContactChannelDraft(crypto.randomUUID())])
  }

  function replaceRow(changedDraft: ContactChannelDraft) {
    onContactChannelDraftsChange(
      contactChannelDrafts.map((contactChannelDraft) =>
        contactChannelDraft.draftKey === changedDraft.draftKey ? changedDraft : contactChannelDraft,
      ),
    )
  }

  function removeRow(draftKey: string) {
    onContactChannelDraftsChange(
      contactChannelDrafts.filter((contactChannelDraft) => contactChannelDraft.draftKey !== draftKey),
    )
  }

  return (
    <div className="flex flex-col">
      <FadeList>
        {contactChannelDrafts.map((contactChannelDraft) => (
          <FadeListItem
            key={contactChannelDraft.draftKey}
            element="div"
            fadeSeconds={MOTION_DURATION_MEDIUM_SECONDS}
            className="pb-3"
          >
            <ParticipantChannelRow
              contactChannelDraft={contactChannelDraft}
              isDisabled={isDisabled}
              onChange={replaceRow}
              onRemove={() => removeRow(contactChannelDraft.draftKey)}
            />
          </FadeListItem>
        ))}
      </FadeList>
      <div>
        <Button
          type="button"
          disabled={isDisabled || hasReachedMaximum}
          className="flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm px-3 text-label-lg text-primary transition-colors hover:bg-primary/10 disabled:cursor-not-allowed disabled:opacity-50"
          onClick={addRow}
        >
          <MaterialIcon size="md" name="add" />
          <span>Add email, phone, or social</span>
        </Button>
      </div>
    </div>
  )
}
