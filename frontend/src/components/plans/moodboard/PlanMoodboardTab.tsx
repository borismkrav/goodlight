import { DndContext, DragOverlay, MeasuringStrategy } from "@dnd-kit/core"
import { AnimatePresence } from "motion/react"
import { useRef, useState, type ChangeEvent } from "react"
import { ACCEPTED_IMAGE_TYPES } from "../../../api/imageUploadLimits.ts"
import {
  MAX_TAGS_PER_REFERENCE,
  type PlanReference,
  type PlanReferenceFolder,
} from "../../../api/planReferenceTypes.ts"
import type { PinterestPin } from "../../../api/pinterestTypes.ts"
import { useFileDropTarget } from "../../../hooks/useFileDropTarget.ts"
import { useMoodboardDrag } from "../../../hooks/useMoodboardDrag.ts"
import { useMoodboardImport } from "../../../hooks/useMoodboardImport.ts"
import { usePersistedMoodboardGrouping } from "../../../hooks/usePersistedMoodboardGrouping.ts"
import { usePersistedMoodboardView } from "../../../hooks/usePersistedMoodboardView.ts"
import { usePlanReferences } from "../../../hooks/usePlanReferences.ts"
import { useReferenceSelection } from "../../../hooks/useReferenceSelection.ts"
import { useReferenceUploadQueue } from "../../../hooks/useReferenceUploadQueue.ts"
import { useSavePinterestPin } from "../../../hooks/useSavePinterestPin.ts"
import { useToggledIds } from "../../../hooks/useToggledIds.ts"
import { useShowSnackbar } from "../../../contexts/snackbarContext.ts"
import { usePendingPinSaves } from "../../../moodboard/pinterestPinSaves.ts"
import {
  buildBoardGroups,
  flattenBoardGroups,
  folderIdOfGroup,
  isArrangementDifferent,
  moveReferencesToPosition,
} from "../../../moodboard/moodboardBoard.ts"
import {
  buildBulkTagChange,
  commonTagsOf,
  countTagsOfReferences,
  filterReferencesByTags,
  keepSelectedTagsInUse,
  toggleSelectedTag,
} from "../../../moodboard/moodboardTags.ts"
import { PRIMARY_BUTTON_CLASS_NAME, SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { Button } from "../../Button.tsx"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import type { ContextMenuPosition } from "../../contextMenuPosition.ts"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { DuplicatePictureDialog } from "./DuplicatePictureDialog.tsx"
import { MoodboardDragOverlayContent } from "./MoodboardDragOverlayContent.tsx"
import { MoodboardEmptyDropZone } from "./MoodboardEmptyDropZone.tsx"
import { MoodboardFolderSection } from "./MoodboardFolderSection.tsx"
import { MoodboardGroupingToggle } from "./MoodboardGroupingToggle.tsx"
import { MoodboardSelectionActions } from "./MoodboardSelectionActions.tsx"
import { MoodboardSelectionSummary } from "./MoodboardSelectionSummary.tsx"
import { MoodboardTagFilter } from "./MoodboardTagFilter.tsx"
import { MoodboardViewToggle } from "./MoodboardViewToggle.tsx"
import { LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME } from "./moodboardToolbarClassNames.ts"
import { NewFolderControl } from "./NewFolderControl.tsx"
import { PendingPinTile } from "./PendingPinTile.tsx"
import { PendingUploadTile } from "./PendingUploadTile.tsx"
import { ReferenceContextMenu } from "./ReferenceContextMenu.tsx"
import { ReferenceDetailsDialog, type ReferenceDetailsStartField } from "./ReferenceDetailsDialog.tsx"
import { useConfirmedSave } from "../../../hooks/useConfirmedSave.ts"

// The browser attribute that turns a file input into a folder picker. React's
// types do not list it, so it is spread onto the input from this object.
const FOLDER_PICKER_ATTRIBUTES = { webkitdirectory: "" }

// The key the collapsed-sections list uses for the unsorted pictures, which have no folder id.
const UNSORTED_SECTION_KEY = "unsorted"

// What the snackbar says when a drop in the flat view would have rearranged a
// board that has folders.
const FLAT_VIEW_REARRANGE_MESSAGE = "Rearranging pictures and folders needs the Folders view. Switch to Folders to move them."

// The same refusal while select mode is on. The Folders / Flat switch is not
// drawn then, so the sentence names the control that is: the folder list.
const FLAT_VIEW_MOVE_SELECTION_MESSAGE =
  "Dragging pictures into a folder needs the Folders view. Use \"Move to folder\" above to move the selected pictures."

// The width of the Select button, which Done takes over while select mode is
// on. Both have this one width, so the button under the pointer does not change
// size when its label changes, and the switches beside it stay where they are.
const SELECT_BUTTON_SLOT_CLASS_NAME = "w-28 justify-center"

// The square icon button that collapses or expands every folder. It has the
// colors of the secondary buttons beside it, and its tooltip gives its name.
// The picture whose details dialog is open, and the field the cursor starts in
// (null: the dialog's first control).
type OpenedReferenceDetails = {
  planReferenceId: string
  startField: ReferenceDetailsStartField | null
}

// The picture whose right-click menu is open, and where the pointer was.
type OpenReferenceMenu = {
  planReferenceId: string
  position: ContextMenuPosition
}

const COLLAPSE_ALL_BUTTON_CLASS_NAME =
  "flex size-control-md shrink-0 cursor-pointer items-center justify-center rounded-shape-sm bg-surface-container-high text-on-surface transition-colors hover:bg-surface-bright"

// The Moodboard tab: the pictures the person collects to show the look, the pose, or
// the light they want, filed in folders and labelled with tags. A reference is an
// uploaded picture. Claude reads the captions, folders, and tags when it proposes
// shots or gear, but it cannot see the pictures yet, so the words are how the
// person says what a picture is for.
//
// Once the board has loaded, the header is one row with two sides, and the
// whole board accepts dropped pictures.
//
// - The left side adds things: Add images, Upload folder, and New folder, whose
//   name field opens in a panel under the button (`NewFolderControl`).
// - The right side changes how the board is looked at and worked on: the
//   collapse / expand all button (Folders view only), List / Cards,
//   Folders / Flat, and Select at the far right. Select is disabled while there
//   is nothing to select.
//
// Upload folder shows only its icon while the page is under 840px wide, and the
// two switches show only theirs under 1200px, so both sides fit on one line next to a pinned
// session panel. The right side never wraps and is fixed to the top right corner of the row.
// On a page too narrow for both sides, the buttons of the left side wrap onto a
// second line under themselves, so Select is in the same place at every width.
// The collapse button is the first control of the right side, so the controls
// after it keep their place when it comes and goes. The body has
// two parts:
//
// - While there are no pictures and no uploads on their way: the dashed drop
//   zone with an "Add images" button, above the folders if there are any.
// - The tag filter, then one
//   section for the unsorted pictures and one for each folder. The List / Cards
//   switch in the header picks how a section lays its pictures out: as rows with
//   a thumbnail, the caption and the tags, or as cards in a masonry layout, where
//   each picture keeps its own shape. The choice is remembered across reloads
//   (`usePersistedMoodboardView`) and opens as Cards the first time.
//   The Folders / Flat switch picks whether the sections are drawn at all: Flat
//   draws every picture one after another in one section with no headings
//   (`flattenBoardGroups`). A board with no folders has nothing to group, so it
//   is always drawn flat and the switch is greyed out on Flat; the stored choice
//   is kept for when the first folder is made. Flat cannot rearrange a board that
//   has folders, because the order on screen is not the folders' own order: a
//   drop that would have moved something changes nothing and a snackbar says to
//   switch to Folders.
//   Pictures that are still uploading, or that failed, are tiles above the
//   sections, so a failure never hides the pictures that were saved.
//
// Choosing files, by the button or by dropping, starts the upload at once. Files
// dropped on a folder are filed in that folder; files dropped anywhere else on
// the board, and files chosen with the button, are unsorted. A picture dragged in
// from the Pinterest panel is dropped the same way, and the server saves a copy
// of it (a "Saving…" tile shows until it is on the board). Add folder picks a
// folder on the computer and uploads every picture in it, filed in a board
// folder with the same name (made if the board has none).
//
// Every way of adding pictures goes through `useMoodboardImport`. A file whose
// name is already on the board is not uploaded at once: `DuplicatePictureDialog`
// shows the old and the new picture side by side and asks whether to replace
// the old one, keep both, or skip the new file, once for each such file or once
// for all of them.
// Pictures are rearranged by dragging their grip, folders by dragging the grip
// in the folder heading, and everything about one picture is edited in the
// details dialog that opens when its tile is pressed. A right-click on a picture
// opens a menu with the same choices as the dialog (`ReferenceContextMenu`): a
// tag or folder chosen there is saved at once and a failure shows in the
// snackbar, because the menu has closed by then, and Delete asks first. A tag filter hides pictures,
// so dragging is switched off while one is applied.
//
// "Select" turns on select mode: pressing a tile selects it instead of opening
// it. Done is drawn exactly where Select was and has the same width, so the
// button that leaves the mode is under the pointer that entered it. What can be
// done with the selection (a folder list, New folder, Tags, Delete:
// `MoodboardSelectionActions`) is drawn right beside Done, where the two
// switches were, so it appears next to the button that was pressed. The
// switches are not drawn while selecting, because with them the row needed two
// lines next to a pinned session panel. The far
// left shows the count and Select all (`MoodboardSelectionSummary`) in place of
// the buttons that add things. On a narrow page the count moves to a second
// line and the actions stay beside Done. Dragging a selected picture moves
// every selected picture to the folder or the picture it is dropped on.
export function PlanMoodboardTab() {
  const { plan } = usePlanSectionContext()
  const {
    planReferences,
    folders,
    loadErrorMessage,
    addUpload,
    replaceUpload,
    changeCaption,
    changeTags,
    removeReference,
    removeReferences,
    addFolder,
    addFolderForReferences,
    findOrCreateFolderNamed,
    changeTagsOfReferences,
    renameFolder,
    removeFolder,
    arrangeBoard,
  } = usePlanReferences(plan.plan_id)
  const showSnackbar = useShowSnackbar()
  const { pendingUploads, statusAnnouncement, addFiles, replacePictures, retryUpload, removePendingUpload } =
    useReferenceUploadQueue(addUpload, replaceUpload)
  const { duplicatePrompt, importFiles, importPickedFolder, resolveDuplicates } = useMoodboardImport({
    planReferences: planReferences ?? [],
    addFiles,
    replacePictures,
    findOrCreateFolderNamed,
    showSnackbar,
  })
  const saveToMoodboard = useSavePinterestPin()
  const pendingPinSaves = usePendingPinSaves().filter((pendingSave) => pendingSave.planId === plan.plan_id)
  // A pin dropped on a folder is saved in that folder; a drop anywhere else on
  // the board leaves it unsorted. The drop zone ids are the folders' ids.
  function savePinDroppedOnBoard(droppedPin: PinterestPin, dropZoneId: string | null) {
    const droppedOnFolder = (folders ?? []).find((folder) => folder.plan_reference_folder_id === dropZoneId)
    void saveToMoodboard({
      planId: plan.plan_id,
      pin: droppedPin,
      planReferenceFolderId: droppedOnFolder?.plan_reference_folder_id ?? null,
      destinationName: droppedOnFolder === undefined ? "the mood board" : `the folder ${droppedOnFolder.folder_name}`,
    })
  }
  const { isDraggingPictures, dropZoneIdUnderPointer, dropTargetProps } = useFileDropTarget(
    importFiles,
    savePinDroppedOnBoard,
  )
  const fileInputRef = useRef<HTMLInputElement>(null)
  const folderInputRef = useRef<HTMLInputElement>(null)
  const { moodboardView, changeMoodboardView } = usePersistedMoodboardView()
  const { moodboardGrouping: chosenMoodboardGrouping, changeMoodboardGrouping } = usePersistedMoodboardGrouping()
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [openedReferenceDetails, setOpenedReferenceDetails] = useState<OpenedReferenceDetails | null>(null)
  const [openReferenceMenu, setOpenReferenceMenu] = useState<OpenReferenceMenu | null>(null)
  const [referenceAwaitingDeletion, setReferenceAwaitingDeletion] = useState<PlanReference | null>(null)
  const { isSaving: isDeletingReference, save: deleteReferenceRequest } = useConfirmedSave({
    onSaved: () => setReferenceAwaitingDeletion(null),
  })
  const [referenceDeleteErrorMessage, setReferenceDeleteErrorMessage] = useState<string | null>(null)
  const [folderAwaitingDeletion, setFolderAwaitingDeletion] = useState<PlanReferenceFolder | null>(null)
  const { isSaving: isDeletingFolder, save: deleteFolderRequest } = useConfirmedSave({
    onSaved: () => setFolderAwaitingDeletion(null),
  })
  const [folderDeleteErrorMessage, setFolderDeleteErrorMessage] = useState<string | null>(null)
  const {
    toggledIds: collapsedSectionKeys,
    isToggled: isSectionCollapsedByPerson,
    toggleItem: toggleSectionCollapsed,
    replaceToggledItems: replaceCollapsedSections,
  } = useToggledIds()

  const allReferences = planReferences ?? []
  const isBoardLoaded = planReferences !== null && folders !== null
  const hasFolders = folders !== null && folders.length > 0
  // Without folders there is nothing to group, so the board is flat whatever was chosen.
  const moodboardGrouping = hasFolders ? chosenMoodboardGrouping : "flat"
  const isFolderViewShown = moodboardGrouping === "folders"
  // The flat view of a board with folders shows the pictures out of their folders'
  // order, so a drop there is not saved. With no folders, the flat view is the
  // unsorted pictures themselves and rearranges normally.
  const isRearrangingBlocked = hasFolders && !isFolderViewShown
  const boardGroups = isBoardLoaded ? buildBoardGroups(folders, planReferences) : []
  const { selection, startSelecting, stopSelecting, replaceSelectedReferences } = useReferenceSelection(
    allReferences.map((reference) => reference.plan_reference_id),
  )
  const {
    activeDragItem,
    overItem,
    dropIndicator,
    folderDropIndicator,
    arrangeErrorMessage,
    sensors,
    collisionDetection,
    announcements,
    startDrag,
    trackDropTarget,
    finishDrag,
    cancelDrag,
  } = useMoodboardDrag(
    boardGroups,
    selection.selectedReferenceIds,
    arrangeBoard,
    isRearrangingBlocked,
    () =>
      showSnackbar({
        tone: "error",
        message: selection.isSelecting ? FLAT_VIEW_MOVE_SELECTION_MESSAGE : FLAT_VIEW_REARRANGE_MESSAGE,
      }),
  )

  function openFilePicker() {
    fileInputRef.current?.click()
  }

  function openFolderPicker() {
    folderInputRef.current?.click()
  }

  function addPickedFiles(changeEvent: ChangeEvent<HTMLInputElement>) {
    const pickedFiles = Array.from(changeEvent.target.files ?? [])
    // Clearing the input lets the person pick the same file again after a failure.
    changeEvent.target.value = ""
    importFiles(pickedFiles)
  }

  function addPickedFolder(changeEvent: ChangeEvent<HTMLInputElement>) {
    const pickedFiles = Array.from(changeEvent.target.files ?? [])
    // Clearing the input lets the person pick the same folder again.
    changeEvent.target.value = ""
    importPickedFolder(pickedFiles)
  }

  // Files the pictures in the chosen folder, after the pictures already there, or
  // among the unsorted ones when `planReferenceFolderId` is null. A choice that
  // changes nothing sends nothing.
  function moveReferencesToFolder(
    planReferenceIds: string[],
    planReferenceFolderId: string | null,
  ): Promise<string | null> {
    const arrangedGroups = moveReferencesToPosition(
      boardGroups,
      planReferenceIds,
      planReferenceFolderId,
      Number.MAX_SAFE_INTEGER,
    )
    if (!isArrangementDifferent(boardGroups, arrangedGroups)) {
      return Promise.resolve(null)
    }
    return arrangeBoard(arrangedGroups)
  }

  // Edits the tags of every selected picture: the tags shown for the selection
  // are the ones they all share, and the edit gives a new tag to all of them or
  // takes a removed one from all of them. A picture that would get a ninth tag
  // is left as it is, and the sentence says how many.
  async function changeTagsOfSelectedReferences(nextCommonTags: string[]): Promise<string | null> {
    const tagChange = buildBulkTagChange(selectedReferences, commonTagsOfSelection, nextCommonTags)
    const saveErrorMessage = await changeTagsOfReferences(tagChange.updates)
    if (saveErrorMessage !== null) {
      return saveErrorMessage
    }
    if (tagChange.skippedCount > 0) {
      return `${tagChange.skippedCount} of the selected pictures already have ${MAX_TAGS_PER_REFERENCE} tags and were left as they are.`
    }
    return null
  }

  async function deleteFolderAfterConfirmation() {
    if (folderAwaitingDeletion === null) {
      return
    }
    await deleteFolderRequest(async () => {
      const failureMessage = await removeFolder(folderAwaitingDeletion.plan_reference_folder_id)
      setFolderDeleteErrorMessage(failureMessage)
      return failureMessage === null
    })
  }

  async function deleteReferenceAfterConfirmation() {
    if (referenceAwaitingDeletion === null) {
      return
    }
    await deleteReferenceRequest(async () => {
      const failureMessage = await removeReference(referenceAwaitingDeletion.plan_reference_id)
      setReferenceDeleteErrorMessage(failureMessage)
      return failureMessage === null
    })
  }

  // Shows the error sentence of a change made from the right-click menu. The
  // menu closes when a choice is made, so the snackbar is the place left to say it failed.
  async function showFailureOfMenuChange(change: Promise<string | null>) {
    const failureMessage = await change
    if (failureMessage !== null) {
      showSnackbar({ tone: "error", message: failureMessage })
    }
  }

  // A selected tag that no picture carries any more is dropped here, so the
  // filter cannot require a tag nothing has and leave an empty board.
  const activeTags = keepSelectedTagsInUse(selectedTags, allReferences)
  const isFilterActive = activeTags.length > 0
  const tagCounts = countTagsOfReferences(allReferences)
  const selectedReferences = allReferences.filter((reference) =>
    selection.selectedReferenceIds.includes(reference.plan_reference_id),
  )
  const commonTagsOfSelection = commonTagsOf(selectedReferences)
  // Each section pairs the group as stored (for its count) with the group as
  // shown (only the pictures that carry every selected tag). While a filter
  // hides pictures, a section with none of the shown pictures is left out. The
  // folder view has one section per group; the flat view has the one group
  // that joins them all.
  const displayedGroups = isFolderViewShown ? boardGroups : [flattenBoardGroups(boardGroups)]
  const visibleSections = displayedGroups
    .map((storedGroup) => ({
      storedGroup,
      shownGroup: { ...storedGroup, references: filterReferencesByTags(storedGroup.references, activeTags) },
    }))
    .filter((section) => !isFilterActive || section.shownGroup.references.length > 0)
  // The pictures "Select all" selects: every picture, or while a tag filter is
  // applied only the ones that pass it. Pictures in a collapsed folder are
  // included, because the folder's heading and count are still on screen.
  const shownReferenceIds = visibleSections.flatMap((section) =>
    section.shownGroup.references.map((reference) => reference.plan_reference_id),
  )
  const isEveryShownPictureSelected = shownReferenceIds.every((shownReferenceId) =>
    selection.selectedReferenceIds.includes(shownReferenceId),
  )
  const allSectionKeys = boardGroups.map((group) => folderIdOfGroup(group) ?? UNSORTED_SECTION_KEY)
  const areAllSectionsCollapsed = allSectionKeys.every((sectionKey) => collapsedSectionKeys.has(sectionKey))
  const collapseAllLabel = areAllSectionsCollapsed ? "Expand all folders" : "Collapse all folders"
  const hasAnyTiles =
    isBoardLoaded && (allReferences.length > 0 || pendingUploads.length > 0 || pendingPinSaves.length > 0)
  const openedReference = allReferences.find(
    (reference) => reference.plan_reference_id === openedReferenceDetails?.planReferenceId,
  )
  const menuReference = allReferences.find(
    (reference) => reference.plan_reference_id === openReferenceMenu?.planReferenceId,
  )
  const boardTags = tagCounts.map((tagCount) => tagCount.tag)
  const isFolderBeingDragged = activeDragItem?.kind === "folder"
  // Pictures (files or a Pinterest pin) held over a folder highlight that folder's
  // section. The outline around the whole board shows only while they are over no
  // folder, because a drop there leaves the pictures unsorted.
  // While the empty drop zone is showing it draws its own highlight instead.
  const isDraggingPicturesOverBoardOnly = isDraggingPictures && dropZoneIdUnderPointer === null
  const boardDropHighlightClassName = hasAnyTiles && isDraggingPicturesOverBoardOnly
    ? "outline-2 outline-offset-8 outline-dashed outline-primary-container/60"
    : ""

  return (
    <div className="flex flex-col gap-6">
      <PlanSectionHeader
        isButtonRowSticky
        description="Reference pictures for the look, the pose, and the light you are after. File them in folders, tag them, and add a caption to each one: Claude reads the captions, folders, and tags when it suggests shots and gear."
        actions={
          isBoardLoaded ? (
            <div className="flex flex-1 items-start justify-between gap-6">
              {selection.isSelecting ? (
                <div className="flex min-w-0 flex-1 flex-wrap-reverse items-center gap-x-6 gap-y-3">
                  <MoodboardSelectionSummary
                    selectedCount={selection.selectedReferenceIds.length}
                    isEveryShownPictureSelected={isEveryShownPictureSelected}
                    onSelectAll={() => replaceSelectedReferences(shownReferenceIds)}
                    onClearSelection={() => replaceSelectedReferences([])}
                  />
                  <MoodboardSelectionActions
                    selectedCount={selection.selectedReferenceIds.length}
                    folders={folders ?? []}
                    commonTags={commonTagsOfSelection}
                    suggestedTags={boardTags}
                    onMoveToFolder={(planReferenceFolderId) =>
                      moveReferencesToFolder(selection.selectedReferenceIds, planReferenceFolderId)
                    }
                    onCreateFolder={(folderName) => addFolderForReferences(selection.selectedReferenceIds, folderName)}
                    onChangeTags={changeTagsOfSelectedReferences}
                    onDeleteSelected={() => removeReferences(selection.selectedReferenceIds)}
                  />
                </div>
              ) : (
                <div className="flex min-w-0 flex-1 flex-wrap items-center gap-3">
                  <Button type="button" className={PRIMARY_BUTTON_CLASS_NAME} onClick={openFilePicker}>
                    <MaterialIcon size="md" name="add_photo_alternate" />
                    Add images
                  </Button>
                  <HoverTooltip label="Upload every picture in a folder on your computer">
                    <Button
                      type="button"
                      aria-label="Upload folder"
                      className={SECONDARY_BUTTON_CLASS_NAME}
                      onClick={openFolderPicker}
                    >
                      <MaterialIcon size="md" name="drive_folder_upload" />
                      <span className={LABEL_HIDDEN_ON_NARROW_PAGE_CLASS_NAME}>Upload folder</span>
                    </Button>
                  </HoverTooltip>
                  <NewFolderControl
                    existingFolderNames={(folders ?? []).map((folder) => folder.folder_name)}
                    formPlacement="panel-under-button-start"
                    buttonTooltip="Make an empty folder on the board"
                    onCreate={addFolder}
                  />
                </div>
              )}
              <div className="flex shrink-0 items-center gap-3">
                {selection.isSelecting ? null : (
                  <>
                    {isFolderViewShown ? (
                      <HoverTooltip label={collapseAllLabel}>
                        <Button
                          type="button"
                          aria-label={collapseAllLabel}
                          className={COLLAPSE_ALL_BUTTON_CLASS_NAME}
                          onClick={() => replaceCollapsedSections(areAllSectionsCollapsed ? [] : allSectionKeys)}
                        >
                          <MaterialIcon size="md" name={areAllSectionsCollapsed ? "unfold_more" : "unfold_less"} />
                        </Button>
                      </HoverTooltip>
                    ) : null}
                    <MoodboardViewToggle moodboardView={moodboardView} onMoodboardViewChange={changeMoodboardView} />
                    <MoodboardGroupingToggle
                      moodboardGrouping={moodboardGrouping}
                      isDisabled={!hasFolders}
                      areLabelsHiddenOnNarrowPage
                      onMoodboardGroupingChange={changeMoodboardGrouping}
                    />
                  </>
                )}
                {selection.isSelecting ? (
                  <Button
                    type="button"
                    className={`${PRIMARY_BUTTON_CLASS_NAME} ${SELECT_BUTTON_SLOT_CLASS_NAME}`}
                    onClick={stopSelecting}
                  >
                    <MaterialIcon size="md" name="check" />
                    Done
                  </Button>
                ) : (
                  <Button
                    type="button"
                    className={`${SECONDARY_BUTTON_CLASS_NAME} ${SELECT_BUTTON_SLOT_CLASS_NAME}`}
                    disabled={allReferences.length === 0}
                    onClick={startSelecting}
                  >
                    <MaterialIcon size="md" name="check_circle" />
                    Select
                  </Button>
                )}
              </div>
            </div>
          ) : null
        }
      />
      {loadErrorMessage === null ? null : <ErrorMessage message={loadErrorMessage} />}
      {arrangeErrorMessage === null ? null : <ErrorMessage message={arrangeErrorMessage} />}
      {/* Hidden because a file input cannot be styled; the Add images buttons click it. */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept={ACCEPTED_IMAGE_TYPES}
        className="hidden"
        tabIndex={-1}
        aria-hidden="true"
        onChange={addPickedFiles}
      />
      {/* Hidden like the file input above. `webkitdirectory` makes the browser pick a folder and
          give every file inside it, including those in subfolders; `accept` does not apply to it. */}
      <input
        ref={folderInputRef}
        type="file"
        multiple
        {...FOLDER_PICKER_ATTRIBUTES}
        className="hidden"
        tabIndex={-1}
        aria-hidden="true"
        onChange={addPickedFolder}
      />
      <p role="status" className="sr-only">
        {statusAnnouncement}
      </p>
      {!isBoardLoaded && loadErrorMessage === null ? (
        <p className="text-body-md text-outline">Loading the mood board…</p>
      ) : null}
      {isBoardLoaded ? (
        <div {...dropTargetProps} className={`flex flex-col gap-6 rounded-shape-md ${boardDropHighlightClassName}`}>
          {hasAnyTiles ? null : (
            <MoodboardEmptyDropZone
              isDraggingPictures={isDraggingPicturesOverBoardOnly}
              onChooseFiles={openFilePicker}
            />
          )}
          <MoodboardTagFilter
            tagCounts={tagCounts}
            selectedTags={activeTags}
            onToggleTag={(tag) => setSelectedTags(toggleSelectedTag(activeTags, tag))}
            onClear={() => setSelectedTags([])}
          />
          {pendingUploads.length === 0 && pendingPinSaves.length === 0 ? null : (
            <div className="layout-grid *:col-span-2 page-medium:*:col-span-4 page-large:*:col-span-3">
              {pendingPinSaves.map((pendingPinSave) => (
                <PendingPinTile key={pendingPinSave.pin.pin_id} pendingPinSave={pendingPinSave} />
              ))}
              {pendingUploads.map((pendingUpload) => (
                <PendingUploadTile
                  key={pendingUpload.pendingUploadId}
                  pendingUpload={pendingUpload}
                  onRetry={retryUpload}
                  onRemove={removePendingUpload}
                />
              ))}
            </div>
          )}
          <DndContext
            sensors={sensors}
            collisionDetection={collisionDetection}
            measuring={{ droppable: { strategy: MeasuringStrategy.Always } }}
            accessibility={{ announcements }}
            onDragStart={startDrag}
            onDragOver={trackDropTarget}
            onDragEnd={(dragEndEvent) => void finishDrag(dragEndEvent)}
            onDragCancel={cancelDrag}
          >
            <div className="flex flex-col gap-4">
              {visibleSections.map(({ storedGroup, shownGroup }) => {
                const folderId = folderIdOfGroup(storedGroup)
                const sectionKey = folderId ?? UNSORTED_SECTION_KEY
                return (
                  <MoodboardFolderSection
                    key={sectionKey}
                    group={shownGroup}
                    pictureCount={storedGroup.references.length}
                    hasHeading={isFolderViewShown}
                    moodboardView={moodboardView}
                    isCollapsed={isFolderViewShown && (isFolderBeingDragged || isSectionCollapsedByPerson(sectionKey))}
                    isFilterActive={isFilterActive}
                    isDragEnabled={!isFilterActive}
                    isFileDropTarget={folderId !== null && dropZoneIdUnderPointer === folderId}
                    activeDragItem={activeDragItem}
                    overItem={overItem}
                    dropIndicator={dropIndicator}
                    folderDropIndicator={folderDropIndicator}
                    selection={selection}
                    onToggleCollapsed={() => toggleSectionCollapsed(sectionKey)}
                    onOpenDetails={(planReferenceId) => setOpenedReferenceDetails({ planReferenceId, startField: null })}
                    onOpenReferenceMenu={(planReferenceId, position) => setOpenReferenceMenu({ planReferenceId, position })}
                    onRenameFolder={renameFolder}
                    onDeleteFolder={(folder) => {
                      setFolderDeleteErrorMessage(null)
                      setFolderAwaitingDeletion(folder)
                    }}
                  />
                )
              })}
            </div>
            <DragOverlay>
              <MoodboardDragOverlayContent
                activeDragItem={activeDragItem}
                boardGroups={boardGroups}
                selectedReferenceIds={selection.selectedReferenceIds}
              />
            </DragOverlay>
          </DndContext>
          {isFilterActive && visibleSections.length === 0 ? (
            <p className="text-body-md text-outline">No picture has all of the selected tags.</p>
          ) : null}
        </div>
      ) : null}
      <AnimatePresence>
        {menuReference === undefined || openReferenceMenu === null || folders === null ? null : (
          <ReferenceContextMenu
            key="reference-context-menu"
            planReference={menuReference}
            folders={folders}
            boardTags={boardTags}
            position={openReferenceMenu.position}
            onOpenDetails={(startField) =>
              setOpenedReferenceDetails({ planReferenceId: menuReference.plan_reference_id, startField })
            }
            onChangeTags={(tags) => void showFailureOfMenuChange(changeTags(menuReference.plan_reference_id, tags))}
            onMoveToFolder={(planReferenceFolderId) =>
              void showFailureOfMenuChange(
                moveReferencesToFolder([menuReference.plan_reference_id], planReferenceFolderId),
              )
            }
            onDelete={() => {
              setReferenceDeleteErrorMessage(null)
              setReferenceAwaitingDeletion(menuReference)
            }}
            onClose={() => setOpenReferenceMenu(null)}
          />
        )}
      </AnimatePresence>
      {openedReference === undefined || openedReferenceDetails === null || folders === null ? null : (
        <ReferenceDetailsDialog
          key={openedReference.plan_reference_id}
          planReference={openedReference}
          startField={openedReferenceDetails.startField}
          folders={folders}
          suggestedTags={boardTags}
          onClose={() => setOpenedReferenceDetails(null)}
          onChangeCaption={changeCaption}
          onChangeTags={changeTags}
          onMoveToFolder={(planReferenceId, planReferenceFolderId) =>
            moveReferencesToFolder([planReferenceId], planReferenceFolderId)
          }
          onCreateFolderForReference={(planReferenceId, folderName) =>
            addFolderForReferences([planReferenceId], folderName)
          }
          onDelete={removeReference}
        />
      )}
      {referenceAwaitingDeletion === null ? null : (
        <ConfirmDialog
          iconName="delete"
          iconWellClassName="bg-error/15 text-error"
          heading="Delete this picture?"
          body="The picture is removed from the mood board, with its caption and tags. This cannot be undone."
          confirmLabel="Delete picture"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeletingReference}
          errorMessage={referenceDeleteErrorMessage}
          onCancel={() => {
            setReferenceAwaitingDeletion(null)
            setReferenceDeleteErrorMessage(null)
          }}
          onConfirm={() => {
            void deleteReferenceAfterConfirmation()
          }}
        />
      )}
      {duplicatePrompt === null ? null : (
        <DuplicatePictureDialog duplicatePrompt={duplicatePrompt} onChoose={resolveDuplicates} />
      )}
      {folderAwaitingDeletion === null ? null : (
        <ConfirmDialog
          iconName="folder_delete"
          iconWellClassName="bg-error/15 text-error"
          heading="Delete this folder?"
          body={`The folder "${folderAwaitingDeletion.folder_name}" is removed. Every picture in it is deleted too. This cannot be undone.`}
          confirmLabel="Delete folder"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          isConfirmPending={isDeletingFolder}
          errorMessage={folderDeleteErrorMessage}
          onCancel={() => {
            setFolderAwaitingDeletion(null)
            setFolderDeleteErrorMessage(null)
          }}
          onConfirm={() => {
            void deleteFolderAfterConfirmation()
          }}
        />
      )}
    </div>
  )
}
