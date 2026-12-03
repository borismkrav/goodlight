import { motion } from "motion/react"
import { useEffect, useId, useRef, useState, type FormEvent, type RefObject } from "react"
import { errorText } from "../../api/apiClient.ts"
import { createParticipant, updateParticipant } from "../../api/participantClient.ts"
import { MAX_PARTICIPANT_NAME_LENGTH, MAX_PARTICIPANT_NOTES_LENGTH, type Participant } from "../../api/participantTypes.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"
import { useBodyScrollLock } from "../../hooks/useBodyScrollLock.ts"
import { useCloseOnEscape } from "../../hooks/useCloseOnEscape.ts"
import { useParticipants } from "../../hooks/useParticipants.ts"
import { useSaveRequest } from "../../hooks/useSaveRequest.ts"
import { useDialogPanelMotionProps } from "../../hooks/useOverlayMotion.ts"
import { notifyParticipantsChanged } from "../../participantChanges.ts"
import {
  buildDraftOf,
  buildEntryRequestOf,
  hasFirstOrLastName,
  namesOf,
  type ParticipantDraft,
} from "../../participants/participantDraft.ts"
import { findContactWithSameName } from "../../participants/participantDuplicates.ts"
import { participantNameOf } from "../../participants/participantNames.ts"
import { sendPhotoChange, UNCHANGED_PHOTO, type ParticipantPhotoChange } from "../../participants/participantPhotoChange.ts"
import { TEXT_INPUT_CLASS_NAME } from "../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../Button.tsx"
import { Collapsible } from "../Collapsible.tsx"
import { DialogBackdrop } from "../DialogBackdrop.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { PlanRichTextEditor } from "../plans/notes/PlanRichTextEditor.tsx"
import { ScrollArea } from "../ScrollArea.tsx"
import { ParticipantChannelFields } from "./ParticipantChannelFields.tsx"
import { ParticipantDialogSection } from "./ParticipantDialogSection.tsx"
import { ParticipantPhotoField } from "./ParticipantPhotoField.tsx"
import {
  dialogTextInputBoxClassName,
  PARTICIPANT_DIALOG_BODY_CLASS_NAME,
  PARTICIPANT_DIALOG_PANEL_CLASS_NAME,
} from "./participantDialogStyles.ts"

type ParticipantFormDialogProps = {
  // The contact to change, or null to add a new one.
  participantToEdit: Participant | null
  // Called when the person cancels, and after a save that worked. A caller that
  // only needs to close the dialog uses this alone.
  onClose: () => void
  // Called with the stored contact after a save that worked, just before
  // `onClose`. The plan's People tab uses it to put a contact it just created
  // on the plan.
  onSaved?: (savedParticipant: Participant) => void
}

function NameField({
  label,
  hint,
  value,
  isDisabled,
  onChange,
  inputRef,
}: {
  label: string
  hint?: string
  value: string
  isDisabled: boolean
  onChange: (value: string) => void
  inputRef?: RefObject<HTMLInputElement | null>
}) {
  const inputId = useId()
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <label htmlFor={inputId} className="text-label-md text-on-surface-variant">
        {label}
      </label>
      <div className={dialogTextInputBoxClassName()}>
        <input
          ref={inputRef}
          id={inputId}
          type="text"
          value={value}
          maxLength={MAX_PARTICIPANT_NAME_LENGTH}
          disabled={isDisabled}
          autoComplete="off"
          onChange={(changeEvent) => onChange(changeEvent.target.value)}
          className={TEXT_INPUT_CLASS_NAME}
        />
      </div>
      {hint === undefined ? null : <p className="text-body-sm text-outline">{hint}</p>}
    </div>
  )
}

// The dialog that adds a contact or changes one: the photo, the names, the ways
// to reach the person, and rich-text notes. The form edits a draft on screen and
// sends the whole form when Save is pressed, because the API replaces the
// contact's names, notes, and list of channels in one request. The photo is a
// second request to its own route, sent right after the contact is stored,
// because a new contact has no id to upload a photo to before that. If the photo
// request fails, the contact is already stored, so the dialog closes and a
// notice says the photo was not saved; keeping it open would let a second Save
// add the contact twice. Save waits until there is a first name or a last name,
// which is the API's rule (a display name alone does not count). A refused save, such as a phone number without a country
// code, keeps the dialog open and shows the API's sentence above the buttons,
// so what the person typed is not lost. Escape and the Close button cancel
// unless a save is running.
//
// The notes editor reads its starting text only once, so the dialog is mounted
// fresh for each contact: the caller renders it only while it is open.
export function ParticipantFormDialog({ participantToEdit, onClose, onSaved }: ParticipantFormDialogProps) {
  const headingId = useId()
  const panelMotionProps = useDialogPanelMotionProps()
  useBodyScrollLock()
  const showSnackbar = useShowSnackbar()
  const firstNameInputRef = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<ParticipantDraft>(() => buildDraftOf(participantToEdit))
  const [photoChange, setPhotoChange] = useState<ParticipantPhotoChange>(UNCHANGED_PHOTO)
  const { isSaving, saveErrorMessage, save } = useSaveRequest({
    failureMessage: "The contact could not be saved.",
    shouldStayDisabledAfterSuccess: true,
  })

  const isAdding = participantToEdit === null
  const canSave = hasFirstOrLastName(draft) && !isSaving
  const { participants } = useParticipants()
  // A hint only: two people can share a name, so Save stays available.
  const contactWithSameName =
    participants === null ? null : findContactWithSameName(participants, draft, participantToEdit?.participant_id ?? null)

  useEffect(() => {
    firstNameInputRef.current?.focus()
  }, [])

  useCloseOnEscape({ isActive: !isSaving, onClose })

  async function saveContact(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault()
    if (!canSave) {
      return
    }
    const participantEntry = buildEntryRequestOf(draft)
    await save(async () => {
      const savedParticipant =
        participantToEdit === null
          ? await createParticipant(participantEntry)
          : await updateParticipant(participantToEdit.participant_id, participantEntry)
      let participantAfterPhoto = savedParticipant
      let photoProblem: string | null = null
      try {
        participantAfterPhoto = await sendPhotoChange(savedParticipant, photoChange)
      } catch (error: unknown) {
        photoProblem = errorText(error, "Open the contact to try again.")
      }
      notifyParticipantsChanged()
      const savedMessage = isAdding
        ? `${participantNameOf(savedParticipant)} was added to your contacts.`
        : `${participantNameOf(savedParticipant)} was saved.`
      showSnackbar(
        photoProblem === null
          ? { tone: "success", message: savedMessage }
          : { tone: "error", message: `${savedMessage} The photo was not saved. ${photoProblem}` },
      )
      onSaved?.(participantAfterPhoto)
      onClose()
    })
  }

  return (
    <DialogBackdrop>
      <motion.form
        {...panelMotionProps}
        noValidate
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        onSubmit={(submitEvent) => void saveContact(submitEvent)}
        className={PARTICIPANT_DIALOG_PANEL_CLASS_NAME}
      >
        <div className="flex items-center justify-between gap-4 border-b border-surface-container-high/60 px-6 py-4">
          <h2 id={headingId} className="text-headline-sm font-semibold tracking-tight text-on-surface">
            {isAdding ? "Add contact" : "Edit contact"}
          </h2>
          <Button
            type="button"
            aria-label="Close"
            disabled={isSaving}
            className="cursor-pointer rounded-shape-sm p-1 text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-60"
            onClick={onClose}
          >
            <MaterialIcon size="md" name="close" />
          </Button>
        </div>

        <ScrollArea className={PARTICIPANT_DIALOG_BODY_CLASS_NAME}>
          <ParticipantPhotoField
            names={namesOf(draft)}
            storedPhotoUrl={participantToEdit?.photo_url ?? null}
            photoChange={photoChange}
            isDisabled={isSaving}
            onPhotoChange={setPhotoChange}
          />

          <div className="flex flex-col gap-3">
            <div className="grid grid-cols-2 gap-3">
              <NameField
                label="First name"
                value={draft.firstName}
                isDisabled={isSaving}
                inputRef={firstNameInputRef}
                onChange={(firstName) => setDraft({ ...draft, firstName })}
              />
              <NameField
                label="Last name"
                value={draft.lastName}
                isDisabled={isSaving}
                onChange={(lastName) => setDraft({ ...draft, lastName })}
              />
            </div>
            <NameField
              label="Display name (optional)"
              hint="Shown instead of the first and last name, such as a nickname. A first or last name is still needed."
              value={draft.displayName}
              isDisabled={isSaving}
              onChange={(displayName) => setDraft({ ...draft, displayName })}
            />
          </div>

          <ParticipantDialogSection title="Contact details">
            <ParticipantChannelFields
              contactChannelDrafts={draft.contactChannelDrafts}
              isDisabled={isSaving}
              onContactChannelDraftsChange={(contactChannelDrafts) => setDraft({ ...draft, contactChannelDrafts })}
            />
          </ParticipantDialogSection>

          <ParticipantDialogSection title="Notes">
            <PlanRichTextEditor
              namespace="ParticipantNotes"
              initialEditorState={participantToEdit?.notes_json ?? null}
              ariaLabel="Notes"
              placeholder="Sizes, allergies, availability, anything worth remembering."
              minHeightClassName="min-h-32"
              maxCharacters={MAX_PARTICIPANT_NOTES_LENGTH}
              onContentChange={(contentJson, contentText) =>
                setDraft((currentDraft) => ({ ...currentDraft, notesDraft: { contentJson, contentText } }))
              }
            />
          </ParticipantDialogSection>
        </ScrollArea>

        <div className="flex flex-col border-t border-surface-container-high/60 px-6 py-4">
          <Collapsible isOpen={saveErrorMessage !== null}>
            <p role="alert" className="pb-3 text-body-md text-error">
              {saveErrorMessage}
            </p>
          </Collapsible>
          <Collapsible isOpen={contactWithSameName !== null}>
            <p role="status" className="pb-3 text-body-md text-on-surface-variant">
              You already have a contact called {contactWithSameName === null ? "" : participantNameOf(contactWithSameName)}.
              You can still {isAdding ? "add" : "save"} this one.
            </p>
          </Collapsible>
          <div className="flex items-center justify-end gap-3">
            <Button
              type="button"
              disabled={isSaving}
              className="h-control-md cursor-pointer rounded-shape-sm bg-surface-container-high px-4 text-label-lg text-on-surface transition-colors hover:bg-surface-bright disabled:cursor-not-allowed disabled:opacity-60"
              onClick={onClose}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={!canSave}
              className="flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg font-semibold text-on-primary-container shadow-raised transition-all duration-short enabled:hover:bg-primary disabled:cursor-not-allowed disabled:opacity-50"
            >
              <MaterialIcon
                size="sm"
                name={isSaving ? "progress_activity" : "check"}
                className={isSaving ? "animate-spin" : ""}
              />
              <span>{isAdding ? "Add contact" : "Save"}</span>
            </Button>
          </div>
        </div>
      </motion.form>
    </DialogBackdrop>
  )
}
