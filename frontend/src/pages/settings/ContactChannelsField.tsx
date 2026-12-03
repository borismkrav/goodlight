import { useEffect, useState } from "react"
import Skeleton from "react-loading-skeleton"
import { errorText, isRequestCancelled } from "../../api/apiClient.ts"
import {
  addContactChannel,
  deleteContactChannel,
  listContactChannels,
  updateContactChannel,
} from "../../api/personClient.ts"
import type { ContactChannel, ContactChannelEntryRequest } from "../../api/types.ts"
import { Button } from "../../components/Button.tsx"
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { HoverTooltip } from "../../components/HoverTooltip.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { deleteConfirmButtonClassName } from "../../components/plans/planListParts.tsx"
import { ContactChannelIcon } from "../../components/profiles/ContactChannelIcon.tsx"
import { ContactChannelLink } from "../../components/profiles/ContactChannelLink.tsx"
import {
  contactChannelOptionOf,
  contactChannelProfileUrlOf,
  displayedContactAddressOf,
} from "../../components/profiles/contactChannelOptions.ts"
import { useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useShowSnackbar } from "../../contexts/snackbarContext.ts"
import { TruncatedText } from "../../components/TruncatedText.tsx"
import { ContactChannelEditor } from "./ContactChannelEditor.tsx"

// The stored channels while they load, after they load, or after loading
// failed.
type ContactChannelList =
  | { loadStatus: "loading" }
  | { loadStatus: "loaded"; contactChannels: ContactChannel[] }
  | { loadStatus: "failed"; errorMessage: string }

// Which editor is open. Only one is open at a time, so the person never has
// two unsaved forms on the page.
type OpenContactChannelEditor =
  | { editorMode: "none" }
  | { editorMode: "adding" }
  | { editorMode: "editing"; contactChannelId: string }

// A new channel starts as an email, the most common way to be reached.
const NEW_CONTACT_CHANNEL_ENTRY: ContactChannelEntryRequest = { channel_type: "email", contact_address: "" }

const LOADING_ROW_COUNT = 2

// The shared look of the Edit and Delete buttons on a row. Each button adds
// its own hover text color: Delete turns red to warn before the click.
const ICON_BUTTON_CLASS_NAME =
  "flex size-control-md cursor-pointer items-center justify-center rounded-shape-sm text-on-surface-variant transition-colors hover:bg-surface-container-highest"

// The contact list on the personal settings page: each way to reach the
// person with its icon, plus the editor to add one or change one. It loads
// the list with `GET /api/people/{person_id}/contact-channels`. Adding,
// editing, and deleting each save at once with their own route, without the
// page's two-second wait, because each one is a complete change the person
// confirms with the editor's own button. The list is updated from the channel
// the API returns, so the page shows the address in its stored form, such as
// a phone number in E.164 form, without loading the list again, and the
// snackbar confirms the save. A failure stays in the open editor or the
// delete dialog, next to what the person was doing. A delete asks for
// confirmation first.
export function ContactChannelsField() {
  const person = useSelectedPerson()
  const showSnackbar = useShowSnackbar()
  const [contactChannelList, setContactChannelList] = useState<ContactChannelList>({ loadStatus: "loading" })
  const [listLoadGeneration, setListLoadGeneration] = useState(0)
  const [openEditor, setOpenEditor] = useState<OpenContactChannelEditor>({ editorMode: "none" })
  const [contactChannelPendingDelete, setContactChannelPendingDelete] = useState<ContactChannel | null>(null)
  const [isDeletePending, setIsDeletePending] = useState(false)
  const [deleteErrorMessage, setDeleteErrorMessage] = useState<string | null>(null)

  useEffect(() => {
    const abortController = new AbortController()
    listContactChannels(person.person_id, abortController.signal)
      .then((contactChannels) => {
        setContactChannelList({ loadStatus: "loaded", contactChannels })
      })
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setContactChannelList({
            loadStatus: "failed",
            errorMessage: errorText(error, "Your contact details could not be loaded."),
          })
        }
      })
    return () => {
      abortController.abort()
    }
  }, [person.person_id, listLoadGeneration])

  function reloadContactChannels() {
    setContactChannelList({ loadStatus: "loading" })
    setListLoadGeneration((generation) => generation + 1)
  }

  // Puts the list the API now holds on the page. Only a loaded list can be
  // changed, because the editor is only shown once the list has loaded.
  function replaceLoadedContactChannels(changeContactChannels: (contactChannels: ContactChannel[]) => ContactChannel[]) {
    setContactChannelList((currentList) => {
      if (currentList.loadStatus !== "loaded") {
        return currentList
      }
      return { loadStatus: "loaded", contactChannels: changeContactChannels(currentList.contactChannels) }
    })
  }

  async function saveNewContactChannel(entry: ContactChannelEntryRequest) {
    const addedContactChannel = await addContactChannel(person.person_id, entry)
    replaceLoadedContactChannels((contactChannels) => [...contactChannels, addedContactChannel])
    setOpenEditor({ editorMode: "none" })
    showSnackbar({ tone: "success", message: "Contact added" })
  }

  async function saveEditedContactChannel(contactChannelId: string, entry: ContactChannelEntryRequest) {
    const updatedContactChannel = await updateContactChannel(person.person_id, contactChannelId, entry)
    replaceLoadedContactChannels((contactChannels) =>
      contactChannels.map((contactChannel) =>
        contactChannel.contact_channel_id === contactChannelId ? updatedContactChannel : contactChannel,
      ),
    )
    setOpenEditor({ editorMode: "none" })
    showSnackbar({ tone: "success", message: "Contact saved" })
  }

  function askToDeleteContactChannel(contactChannel: ContactChannel) {
    setDeleteErrorMessage(null)
    setContactChannelPendingDelete(contactChannel)
  }

  async function confirmDeleteContactChannel(contactChannel: ContactChannel) {
    setIsDeletePending(true)
    setDeleteErrorMessage(null)
    try {
      await deleteContactChannel(person.person_id, contactChannel.contact_channel_id)
      replaceLoadedContactChannels((contactChannels) =>
        contactChannels.filter(
          (storedContactChannel) => storedContactChannel.contact_channel_id !== contactChannel.contact_channel_id,
        ),
      )
      setContactChannelPendingDelete(null)
      showSnackbar({ tone: "success", message: "Contact deleted" })
    } catch (error: unknown) {
      setDeleteErrorMessage(errorText(error, "This contact could not be deleted."))
    } finally {
      setIsDeletePending(false)
    }
  }

  if (contactChannelList.loadStatus === "failed") {
    return <ErrorMessage message={contactChannelList.errorMessage} onRetry={reloadContactChannels} />
  }
  if (contactChannelList.loadStatus === "loading") {
    const loadingRowNumbers = Array.from({ length: LOADING_ROW_COUNT }, (_, index) => index + 1)
    return (
      <div className="flex flex-col gap-2" aria-busy="true">
        {loadingRowNumbers.map((loadingRowNumber) => (
          <Skeleton key={loadingRowNumber} height={60} borderRadius={8} />
        ))}
      </div>
    )
  }

  const { contactChannels } = contactChannelList
  const hasNoContactChannels = contactChannels.length === 0 && openEditor.editorMode !== "adding"

  return (
    <div className="flex flex-col gap-3">
      {hasNoContactChannels ? (
        <p className="rounded-shape-sm border border-dashed border-outline-variant/60 px-4 py-5 text-center text-body-md text-on-surface-variant">
          No contact details yet. Add an email, a phone number, or a social account.
        </p>
      ) : null}

      {contactChannels.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {contactChannels.map((contactChannel) => {
            const isBeingEdited =
              openEditor.editorMode === "editing" && openEditor.contactChannelId === contactChannel.contact_channel_id
            return (
              <li key={contactChannel.contact_channel_id}>
                {isBeingEdited ? (
                  <ContactChannelEditor
                    initialEntry={{
                      channel_type: contactChannel.channel_type,
                      contact_address: contactChannel.contact_address,
                    }}
                    saveLabel="Save"
                    onSave={(entry) => saveEditedContactChannel(contactChannel.contact_channel_id, entry)}
                    onCancel={() => setOpenEditor({ editorMode: "none" })}
                  />
                ) : (
                  <ContactChannelRow
                    contactChannel={contactChannel}
                    onEdit={() =>
                      setOpenEditor({ editorMode: "editing", contactChannelId: contactChannel.contact_channel_id })
                    }
                    onDelete={() => askToDeleteContactChannel(contactChannel)}
                  />
                )}
              </li>
            )
          })}
        </ul>
      ) : null}

      {openEditor.editorMode === "adding" ? (
        <ContactChannelEditor
          initialEntry={NEW_CONTACT_CHANNEL_ENTRY}
          saveLabel="Add"
          onSave={saveNewContactChannel}
          onCancel={() => setOpenEditor({ editorMode: "none" })}
        />
      ) : (
        <Button
          type="button"
          onClick={() => setOpenEditor({ editorMode: "adding" })}
          className="flex cursor-pointer items-center gap-2 self-start rounded-shape-sm px-3 h-control-md text-label-lg text-primary transition-colors hover:bg-surface-container"
        >
          <MaterialIcon size="md" name="add" />
          <span>Add</span>
        </Button>
      )}

      {contactChannelPendingDelete === null ? null : (
        <ContactChannelDeleteDialog
          contactChannel={contactChannelPendingDelete}
          isDeletePending={isDeletePending}
          deleteErrorMessage={deleteErrorMessage}
          onCancel={() => setContactChannelPendingDelete(null)}
          onConfirm={() => {
            void confirmDeleteContactChannel(contactChannelPendingDelete)
          }}
        />
      )}
    </div>
  )
}

type ContactChannelDeleteDialogProps = {
  contactChannel: ContactChannel
  isDeletePending: boolean
  deleteErrorMessage: string | null
  onCancel: () => void
  onConfirm: () => void
}

// The "Delete contact?" confirmation, naming the address and its type so the
// person can see which row they are about to remove.
function ContactChannelDeleteDialog({
  contactChannel,
  isDeletePending,
  deleteErrorMessage,
  onCancel,
  onConfirm,
}: ContactChannelDeleteDialogProps) {
  const channelTypeLabel = contactChannelOptionOf(contactChannel.channel_type).label
  const displayedContactAddress = displayedContactAddressOf(contactChannel.channel_type, contactChannel.contact_address)

  return (
    <ConfirmDialog
      iconName="delete_forever"
      iconWellClassName="bg-error/15 text-error"
      heading="Delete contact?"
      body={
        <span className="block">
          Remove <strong className="font-semibold text-on-surface">{displayedContactAddress}</strong> from your{" "}
          {channelTypeLabel} contacts?
        </span>
      }
      confirmLabel="Delete Contact"
      confirmIconName="delete"
      confirmClassName={deleteConfirmButtonClassName}
      isConfirmPending={isDeletePending}
      errorMessage={deleteErrorMessage}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}

type ContactChannelRowProps = {
  contactChannel: ContactChannel
  onEdit: () => void
  onDelete: () => void
}

// One stored channel: its icon in a tile, the type's name above the address,
// and Edit and Delete buttons on the right. A social media channel's icon and
// text link to the profile; the buttons stay outside the link.
function ContactChannelRow({ contactChannel, onEdit, onDelete }: ContactChannelRowProps) {
  const channelTypeLabel = contactChannelOptionOf(contactChannel.channel_type).label
  const displayedContactAddress = displayedContactAddressOf(contactChannel.channel_type, contactChannel.contact_address)

  return (
    <div className="group flex items-center gap-3 rounded-shape-sm bg-surface-container px-3 py-3 transition-colors hover:bg-surface-container-high">
      <ContactChannelLink
        channelType={contactChannel.channel_type}
        contactAddress={contactChannel.contact_address}
        className="flex min-w-0 flex-1 items-center gap-3"
      >
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high text-primary-container transition-colors group-hover:bg-surface-container-highest">
          <ContactChannelIcon channelType={contactChannel.channel_type} size="lg" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col">
          <span className="text-label-md text-on-surface-variant">{channelTypeLabel}</span>
          <TruncatedText
            as="div"
            text={displayedContactAddress}
            className="text-body-lg text-on-surface"
            isTooltipDisabled={contactChannelProfileUrlOf(contactChannel.channel_type, contactChannel.contact_address) !== null}
          />
        </div>
      </ContactChannelLink>
      <div className="flex shrink-0 items-center gap-1">
        <HoverTooltip label={`Edit ${channelTypeLabel}`}>
          <Button
            type="button"
            aria-label={`Edit ${channelTypeLabel}`}
            onClick={onEdit}
            className={`${ICON_BUTTON_CLASS_NAME} hover:text-on-surface`}
          >
            <MaterialIcon size="md" name="edit" />
          </Button>
        </HoverTooltip>
        <HoverTooltip label={`Delete ${channelTypeLabel}`}>
          <Button
            type="button"
            aria-label={`Delete ${channelTypeLabel}`}
            onClick={onDelete}
            className={`${ICON_BUTTON_CLASS_NAME} hover:text-error`}
          >
            <MaterialIcon size="md" name="delete" />
          </Button>
        </HoverTooltip>
      </div>
    </div>
  )
}
