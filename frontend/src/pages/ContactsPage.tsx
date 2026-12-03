import { AnimatePresence, motion } from "motion/react"
import { useState, type ReactNode } from "react"
import Skeleton from "react-loading-skeleton"
import { errorText } from "../api/apiClient.ts"
import { setParticipantArchived } from "../api/participantClient.ts"
import type { Participant } from "../api/participantTypes.ts"
import { AnimatedErrorMessage } from "../components/AnimatedErrorMessage.tsx"
import { Button } from "../components/Button.tsx"
import { Collapsible } from "../components/Collapsible.tsx"
import { MaterialIcon } from "../components/MaterialIcon.tsx"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "../components/pageWidth.ts"
import { ContactSheetIllustration } from "../components/participants/ContactSheetIllustration.tsx"
import { DeleteParticipantDialog } from "../components/participants/DeleteParticipantDialog.tsx"
import { ParticipantCard } from "../components/participants/ParticipantCard.tsx"
import { ParticipantDetailsDialog } from "../components/participants/ParticipantDetailsDialog.tsx"
import { ParticipantFilterMenu } from "../components/participants/ParticipantFilterMenu.tsx"
import { ParticipantFormDialog } from "../components/participants/ParticipantFormDialog.tsx"
import { ParticipantListRow } from "../components/participants/ParticipantListRow.tsx"
import type { ParticipantMenuControls } from "../components/participants/participantMenu.ts"
import { ParticipantViewToggle } from "../components/participants/ParticipantViewToggle.tsx"
import { SearchInput } from "../components/SearchInput.tsx"
import { SlidingListItem } from "../components/SlidingListItem.tsx"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"
import { usePersistedParticipantView } from "../hooks/usePersistedParticipantView.ts"
import { useParticipants } from "../hooks/useParticipants.ts"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../motionTokens.ts"
import { notifyParticipantsChanged } from "../participantChanges.ts"
import { idsOfContactsSharingAName } from "../participants/participantDuplicates.ts"
import { participantNameOf, participantSearchPartsOf } from "../participants/participantNames.ts"
import {
  DEFAULT_PARTICIPANT_SORT_ORDER,
  sortParticipants,
  type ParticipantSortOrder,
} from "../participants/participantSortOrder.ts"
import { namePartsMatchSearchText } from "../searchText.ts"
import { useDurationSecondsUnlessReducedMotion } from "../hooks/useDurationSecondsUnlessReducedMotion.ts"

// The Contacts page: every person the user has saved as a contact, from
// `GET /api/participants`, who can be added to a plan as a model, a client, an
// assistant, or any other role. A contact is private to the person who saved
// it. The page lists the contacts as cards or as rows, searches them, hides the
// archived ones until "Show archived" is on, and opens the Add contact and
// Edit contact dialog, plus a read-only details dialog that a card opens when
// it is pressed. The Filters menu holds "Sort by" (A to Z, Z to A, newest or
// oldest created) and "Show archived". A contact's ellipsis menu archives,
// unarchives, or deletes it. Archiving only removes the contact from the plan
// picker: it stays on the plans it is already on, and an Archived chip marks it
// here.
//
// Everything that changes on the page is animated with the `motion` library. The
// blocks under the header grow open and collapse (`PageBlock`). A contact fades
// and scales in or out of the list when a search, a filter, an archive, an add, or
// a delete changes what is shown, and the contacts that stay slide to their new
// places, also when the sort order or the cards-or-rows view changes
// (`SlidingListItem`). The dialogs fade and rise in and sink out. The menus are
// animated in their own components.

// Cards use the same grid as the Gear page: 1 per row on a phone, 2 on a tablet,
// 3 on a laptop and 4 on a wide page.
const PARTICIPANT_CARD_GRID_CLASS_NAME = "layout-grid *:col-span-4 page-large:*:col-span-3"

const ADD_CONTACT_BUTTON_CLASS_NAME =
  "flex h-control-md cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg font-semibold text-on-primary-container shadow-glow-sm transition-all hover:bg-primary"

const LOADING_PLACEHOLDER_COUNT = 6

// The space between the header and each block under it, and between those blocks.
// It is the top padding of the block itself, inside its animated box, so the
// space grows and shrinks with the block. A flex gap would appear all at once.
const PAGE_BLOCK_TOP_SPACING_CLASS_NAME = "pt-8"

type AddContactButtonProps = {
  className?: string
  onPress: () => void
}

function AddContactButton({ className = "", onPress }: AddContactButtonProps) {
  return (
    <Button
      type="button"
      className={`${ADD_CONTACT_BUTTON_CLASS_NAME} ${className}`}
      onClick={onPress}
    >
      <MaterialIcon size="md" name="add" />
      <span>Add contact</span>
    </Button>
  )
}

type PageBlockProps = {
  isOpen: boolean
  children: ReactNode
}

// One block of the Contacts page under the header: the loading placeholders, the
// empty message, the "no matches" message, or the list. It grows open when
// `isOpen` turns true and collapses when it turns false, so a block that arrives
// or leaves does not make the others jump.
function PageBlock({ isOpen, children }: PageBlockProps) {
  return (
    <Collapsible isOpen={isOpen}>
      <div className={PAGE_BLOCK_TOP_SPACING_CLASS_NAME}>{children}</div>
    </Collapsible>
  )
}

// Which dialog is open. Only one is open at a time.
type OpenParticipantDialog =
  | { dialogKind: "none" }
  | { dialogKind: "adding" }
  | { dialogKind: "viewing"; participantId: string }
  | { dialogKind: "editing"; participant: Participant }
  | { dialogKind: "deleting"; participant: Participant }

export function ContactsPage() {
  const showSnackbar = useShowSnackbar()
  const { participants, loadErrorMessage } = useParticipants()
  const { participantView, changeParticipantView } = usePersistedParticipantView()
  const [showArchivedParticipants, setShowArchivedParticipants] = useState(false)
  const [sortOrder, setSortOrder] = useState<ParticipantSortOrder>(DEFAULT_PARTICIPANT_SORT_ORDER)
  const [searchText, setSearchText] = useState("")
  const [openMenuParticipantId, setOpenMenuParticipantId] = useState<string | null>(null)
  const [changingParticipantId, setChangingParticipantId] = useState<string | null>(null)
  const [changeErrorMessage, setChangeErrorMessage] = useState<string | null>(null)
  const [openDialog, setOpenDialog] = useState<OpenParticipantDialog>({ dialogKind: "none" })
  const countFadeSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)

  async function changeArchivedState(participant: Participant, isArchived: boolean) {
    setChangingParticipantId(participant.participant_id)
    setChangeErrorMessage(null)
    try {
      await setParticipantArchived(participant.participant_id, isArchived)
      notifyParticipantsChanged()
      const participantName = participantNameOf(participant)
      showSnackbar({
        tone: "success",
        message: isArchived
          ? `${participantName} was archived. They stay on their plans.`
          : `${participantName} was unarchived.`,
      })
    } catch (error: unknown) {
      const fallbackMessage = isArchived ? "The contact could not be archived." : "The contact could not be unarchived."
      setChangeErrorMessage(errorText(error, fallbackMessage))
    } finally {
      setChangingParticipantId(null)
    }
  }

  function menuControlsFor(participant: Participant): ParticipantMenuControls {
    const { participant_id: participantId } = participant
    return {
      isMenuOpen: openMenuParticipantId === participantId,
      isChangePending: changingParticipantId === participantId,
      onToggleMenu: () =>
        setOpenMenuParticipantId((currentParticipantId) => (currentParticipantId === participantId ? null : participantId)),
      onCloseMenu: () => setOpenMenuParticipantId(null),
      onEdit: () => setOpenDialog({ dialogKind: "editing", participant }),
      onSetArchived: (isArchived) => void changeArchivedState(participant, isArchived),
      onDelete: () => setOpenDialog({ dialogKind: "deleting", participant }),
    }
  }

  function openAddDialog() {
    setOpenDialog({ dialogKind: "adding" })
  }

  function closeDialog() {
    setOpenDialog({ dialogKind: "none" })
  }

  const isLoading = participants === null && loadErrorMessage === null
  const allParticipants = participants ?? []
  const activeParticipantCount = allParticipants.filter((participant) => !participant.is_archived).length
  const archivedParticipantCount = allParticipants.length - activeParticipantCount
  // A contact is shown when it is not archived, or when "Show archived" is on,
  // and when it matches the search box. The shown contacts are then put in the
  // order picked under "Sort by".
  const matchingParticipants = allParticipants.filter((participant) => {
    const isHiddenAsArchived = participant.is_archived && !showArchivedParticipants
    return !isHiddenAsArchived && namePartsMatchSearchText(searchText, participantSearchPartsOf(participant))
  })
  const shownParticipants = sortParticipants(matchingParticipants, sortOrder)
  // Found on every contact, not only the shown ones, so a namesake hidden by the
  // search or by "Show archived" still marks the one on screen.
  const idsOfPossibleDuplicates = idsOfContactsSharingAName(allParticipants)
  const hasNoContacts = !isLoading && loadErrorMessage === null && allParticipants.length === 0
  const hasNoMatches = !isLoading && allParticipants.length > 0 && shownParticipants.length === 0
  // While a search is typed, the chip counts what the search shows ("12 of 153"),
  // as the plans page's count does, so the number matches the list under it.
  const isSearching = searchText.trim() !== ""
  const contactsWord = activeParticipantCount === 1 ? "contact" : "contacts"
  const activeCountLabel = isSearching
    ? `${shownParticipants.length} of ${activeParticipantCount} ${contactsWord}`
    : `${activeParticipantCount} ${contactsWord}`
  // The details dialog draws the contact from the loaded list, not from a copy
  // taken when it opened, so Archive in its menu updates the Archived chip it
  // shows.
  const participantBeingViewed =
    openDialog.dialogKind === "viewing"
      ? allParticipants.find((participant) => participant.participant_id === openDialog.participantId)
      : undefined
  const listLayoutClassName = participantView === "cards" ? PARTICIPANT_CARD_GRID_CLASS_NAME : "flex flex-col gap-3"
  // A card must fill its grid cell so cards in one row are the same height; a
  // row is as wide as the list already.
  const listItemClassName = participantView === "cards" ? "flex" : undefined

  return (
    <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} flex flex-col pb-24`}>
      <div className="flex flex-col gap-4 border-b border-surface-container-high/60 pb-6 page-expanded:flex-row page-expanded:items-center page-expanded:justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-headline-md font-semibold leading-none tracking-tight whitespace-nowrap text-on-surface">
            Contacts
          </h1>
          <motion.span
            key={isLoading ? "loading" : activeCountLabel}
            className="rounded-full border border-surface-container-high bg-surface-container px-3 py-1 text-body-md whitespace-nowrap text-outline"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: countFadeSeconds, ease: MOTION_EASE_STANDARD }}
          >
            {isLoading ? "…" : activeCountLabel}
          </motion.span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            searchText={searchText}
            onSearchTextChange={setSearchText}
            placeholder="Search contacts…"
            ariaLabel="Search contacts"
          />
          <ParticipantViewToggle participantView={participantView} onParticipantViewChange={changeParticipantView} />
          <ParticipantFilterMenu
            sortOrder={sortOrder}
            showArchivedParticipants={showArchivedParticipants}
            archivedParticipantCount={archivedParticipantCount}
            onSortOrderChange={setSortOrder}
            onShowArchivedParticipantsChange={setShowArchivedParticipants}
          />
          <AddContactButton onPress={openAddDialog} />
        </div>
      </div>

      <AnimatedErrorMessage message={loadErrorMessage} topSpacingClassName={PAGE_BLOCK_TOP_SPACING_CLASS_NAME} />
      <AnimatedErrorMessage message={changeErrorMessage} topSpacingClassName={PAGE_BLOCK_TOP_SPACING_CLASS_NAME} />

      <PageBlock isOpen={isLoading}>
        <div className={listLayoutClassName} aria-busy="true" aria-label="Loading your contacts">
          {Array.from({ length: LOADING_PLACEHOLDER_COUNT }, (_, placeholderNumber) => (
            <Skeleton key={placeholderNumber} height={participantView === "cards" ? 168 : 84} borderRadius={12} />
          ))}
        </div>
      </PageBlock>

      <PageBlock isOpen={hasNoContacts}>
        <div className="flex flex-col items-center justify-center rounded-shape-lg border border-dashed border-surface-container-high bg-surface-container/50 px-4 py-16 text-center">
          <div className="mb-4">
            <ContactSheetIllustration />
          </div>
          <h2 className="text-title-lg font-medium tracking-tight text-on-surface">No contacts yet</h2>
          <p className="mt-2 max-w-sm text-body-lg text-on-surface-variant">
            Save the models, clients, and assistants you work with, then add them to a plan with their role.
          </p>
          <AddContactButton className="mt-6" onPress={openAddDialog} />
        </div>
      </PageBlock>

      <PageBlock isOpen={hasNoMatches}>
        <p className="rounded-shape-md border border-dashed border-surface-container-high bg-surface-container/40 px-4 py-6 text-center text-body-md text-outline">
          {searchText.trim() === "" ? "Every contact is archived. Turn on Show archived in Filters to see them." : "No contacts match your search."}
        </p>
      </PageBlock>

      <PageBlock isOpen={shownParticipants.length > 0}>
        <div className={`relative ${listLayoutClassName}`}>
          <AnimatePresence mode="popLayout" initial={false}>
            {shownParticipants.map((participant) => (
              <SlidingListItem key={participant.participant_id} className={listItemClassName}>
                {participantView === "cards" ? (
                  <ParticipantCard
                    participant={participant}
                    menuControls={menuControlsFor(participant)}
                    isPossibleDuplicate={idsOfPossibleDuplicates.has(participant.participant_id)}
                    onOpen={() => setOpenDialog({ dialogKind: "viewing", participantId: participant.participant_id })}
                  />
                ) : (
                  <ParticipantListRow
                    participant={participant}
                    menuControls={menuControlsFor(participant)}
                    isPossibleDuplicate={idsOfPossibleDuplicates.has(participant.participant_id)}
                  />
                )}
              </SlidingListItem>
            ))}
          </AnimatePresence>
        </div>
      </PageBlock>

      <AnimatePresence>
        {openDialog.dialogKind === "adding" ? (
          <ParticipantFormDialog key="adding" participantToEdit={null} onClose={closeDialog} />
        ) : null}
        {participantBeingViewed === undefined ? null : (
          <ParticipantDetailsDialog
            key={`viewing-${participantBeingViewed.participant_id}`}
            participant={participantBeingViewed}
            menuControls={menuControlsFor(participantBeingViewed)}
            onClose={closeDialog}
          />
        )}
        {openDialog.dialogKind === "editing" ? (
          <ParticipantFormDialog
            key={`editing-${openDialog.participant.participant_id}`}
            participantToEdit={openDialog.participant}
            onClose={closeDialog}
          />
        ) : null}
        {openDialog.dialogKind === "deleting" ? (
          <DeleteParticipantDialog
            key={`deleting-${openDialog.participant.participant_id}`}
            participant={openDialog.participant}
            onClose={closeDialog}
          />
        ) : null}
      </AnimatePresence>
    </div>
  )
}
