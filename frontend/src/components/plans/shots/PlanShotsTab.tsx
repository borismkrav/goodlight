import { DndContext, DragOverlay, MeasuringStrategy } from "@dnd-kit/core"
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable"
import { useState, type ReactNode } from "react"
import { planHasApprovedLocation } from "../../../api/planStep.ts"
import type { PlanGear } from "../../../api/planGearTypes.ts"
import type { Shot } from "../../../api/shotTypes.ts"
import { usePlanGear } from "../../../hooks/usePlanGear.ts"
import { useShotListDrag } from "../../../hooks/useShotListDrag.ts"
import { useShots } from "../../../hooks/useShots.ts"
import { useTimeline } from "../../../hooks/useTimeline.ts"
import { useToggledIds } from "../../../hooks/useToggledIds.ts"
import { Collapsible } from "../../Collapsible.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { ConfirmDialog } from "../../ConfirmDialog.tsx"
import { deleteConfirmButtonClassName } from "../planListParts.tsx"
import { AddItemButton, EmptyListMessage } from "../PlanItemParts.tsx"
import { PlanSectionHeader } from "../PlanSectionHeader.tsx"
import { usePlanSectionContext } from "../planSectionContext.ts"
import { ShotCard, type ShotCardActions } from "./ShotCard.tsx"
import { ShotForm } from "./ShotForm.tsx"
import { SHOT_GRID_CLASS_NAME, ShotGroupArea } from "./ShotGroupArea.tsx"
import { ShotLocationForm } from "./ShotLocationForm.tsx"
import { ShotLocationHeading } from "./ShotLocationHeading.tsx"
import {
  findBlockOfSetup,
  findOwnBlockOfShot,
  summarizeShotSchedule,
  type ShotScheduleSummary,
} from "../../../schedule/shotScheduleSummary.ts"
import { formatMinuteRange } from "../../../schedule/scheduleMinutes.ts"
import { locationDragId, setupDragId } from "../../../shots/shotDragIds.ts"
import {
  buildShotListLayout,
  formatShotNumber,
  letterForSetupPosition,
  type LocationRun,
  type SetupGroup,
} from "../../../shots/shotListLayout.ts"
import { ShotSetupForm } from "./ShotSetupForm.tsx"
import { draftOfExistingSetup, EMPTY_SHOT_SETUP_DRAFT } from "./shotSetupDraft.ts"
import { ShotSetupHeading } from "./ShotSetupHeading.tsx"
import { SortableShotCard } from "./SortableShotCard.tsx"
import { SortableShotLocation } from "./SortableShotLocation.tsx"
import { SortableShotSetup } from "./SortableShotSetup.tsx"
import { ClaudeSuggestionsSection } from "../ClaudeSuggestionsSection.tsx"

// The shot rows sit one step to the right of the heading of their setup, in the
// same step the setups sit to the right of their location heading, so the list
// reads like folders inside folders.
const SHOTS_INDENT_CLASS_NAME = "page-medium:pl-6"

// The setups with no location have no id to collapse them by.
const NO_LOCATION_COLLAPSE_ID = "no-location"

const ASK_CLAUDE_FOR_SHOTS_MESSAGE =
  "Suggest a shot list for this shoot. Use the light on the shoot day and the gear on my kit list."

// The buttons of the copy of a card that follows the pointer during a drag. The
// copy is only a picture of the card, so none of them does anything.
const NO_SHOT_CARD_ACTIONS: ShotCardActions = {
  onChangeCaptureStatus: () => undefined,
  onToggleExpanded: () => undefined,
  onUploadImage: () => Promise.resolve(false),
  onSetImageFromPin: () => Promise.resolve(false),
  onRemoveImage: () => Promise.resolve(false),
  onEdit: () => undefined,
  onDuplicate: () => undefined,
  onAccept: () => undefined,
  onRemove: () => undefined,
}

// The Shots tab: the pictures to come home with, grouped the way a shoot is run.
// Shots sit in setups (one arrangement of light and camera that several shots
// share), and setups may sit under a location (a place the photographer will
// shoot at). Both are optional, so a simple shoot is just a list of shots. It is
// open on every plan, and only the "Suggest shots" button waits for an approved
// location, because Claude plans each shot around the light there. Claude's
// suggestions wait at the top as dashed cards the person accepts or dismisses.
// A location is added with the "Add location" button, and it may stay empty
// until a setup is put under it. A setup is added with the plus next to its
// location's name, which opens the setup form with that location picked, or
// from the Setup list of the shot form. A shot is added with the "Add shot"
// button, or with the plus next to a setup's name, which opens the shot form with
// that setup picked. A setup's copy button duplicates it with its shots, right
// below it.
//
// Shots are dragged by their grip: inside a setup, into another setup (also one
// under another location, or a collapsed one), or out of every setup. A setup is
// dragged by its grip above or below the others, or into another location, and a
// location is dragged by its grip above or below the other locations, with its
// setups and shots. The letter of a setup, the number of a location, and the
// number of a shot are worked out from the order each time, never stored (see
// `shotListLayout.ts`), so they change as the item is dragged. On the shoot day
// each shot is marked planned, captured, or skipped. A shot has no time of its own: when it is scheduled, its card shows
// the time from the Shoot Day schedule as a read-only link to it, and reordering
// the list never changes the schedule. Deleting a shot that is on the schedule
// asks first, because its block on the Shoot Day goes with it.
export function PlanShotsTab() {
  const { plan } = usePlanSectionContext()
  const {
    shotList,
    loadErrorMessage,
    actionErrorMessage,
    createShot,
    editShot,
    copyShot,
    changeShotStatus,
    changeCaptureStatus,
    createShotLocation,
    renameShotLocation,
    removeShotLocation,
    createShotSetup,
    editShotSetup,
    copyShotSetup,
    removeShotSetup,
    arrangeShotList,
    uploadReferenceImage,
    setReferenceImageFromPin,
    removeReferenceImage,
  } = useShots(plan.plan_id)
  const { planGear } = usePlanGear(plan.plan_id)
  const { timelineEntries } = useTimeline(plan.plan_id)
  const {
    displayedShotList,
    activeDragItem,
    sensors,
    collisionDetection,
    announcements,
    startDrag,
    moveItemIntoContainerItIsOver,
    finishDrag,
    cancelDrag,
  } = useShotListDrag(shotList, arrangeShotList)
  const [isAddingShot, setIsAddingShot] = useState(false)
  const [isAddingLocation, setIsAddingLocation] = useState(false)
  const [editedShotId, setEditedShotId] = useState<string | null>(null)
  const [editedSetupId, setEditedSetupId] = useState<string | null>(null)
  // The id of the location whose "Add a setup" form is open, or null for none.
  const [locationAddingSetupId, setLocationAddingSetupId] = useState<string | null>(null)
  // The id of the setup whose "Add a shot" form is open, or null for none.
  const [setupAddingShotId, setSetupAddingShotId] = useState<string | null>(null)
  // The scheduled shot the person pressed Delete on, until they confirm or cancel.
  const [shotAwaitingDeleteConfirmation, setShotAwaitingDeleteConfirmation] = useState<Shot | null>(null)
  // Every shot card starts closed, and every setup starts open.
  const { isToggled: isShotExpanded, toggleItem: toggleShotExpanded } = useToggledIds()
  const { isToggled: isSetupCollapsed, toggleItem: toggleSetupCollapsed } = useToggledIds()
  // A location is collapsed by its own id. The setups with no location are
  // collapsed by `NO_LOCATION_COLLAPSE_ID`.
  const { isToggled: isLocationCollapsed, toggleItem: toggleLocationCollapsed } = useToggledIds()

  // The accepted items and the suggested ones still waiting on the Kit tab. A
  // shot may plan either, and the server takes a dismissed or removed item off
  // every shot, so the form offers this whole list.
  const kitItems = planGear ?? []
  // While the schedule loads, every shot reads as unscheduled.
  const scheduleEntries = timelineEntries ?? []
  const shownShotList = displayedShotList ?? { locations: [], setups: [], shots: [] }
  const setups = shownShotList.setups
  const locations = shownShotList.locations
  const shotListLayout = buildShotListLayout(shownShotList)
  const suggestedShots = shownShotList.shots.filter((shot) => shot.shot_status === "suggested")
  const acceptedShots = shownShotList.shots.filter((shot) => shot.shot_status === "accepted")
  // A skipped shot is a decision not to take the picture, so it leaves the
  // progress total and the bar can reach full.
  const shotsToCapture = acceptedShots.filter((shot) => shot.capture_status !== "skipped")
  const capturedCount = shotsToCapture.filter((shot) => shot.capture_status === "captured").length
  const isShotBeingDragged = activeDragItem?.kind === "shot"
  // While a location is carried, every location closes, so each is one short
  // row that can be dropped above or below another.
  const isLocationBeingDragged = activeDragItem?.kind === "location"
  const isSetupBeingDragged = activeDragItem?.kind === "setup"

  // The kit items still on the plan that the shot names, in the order the shot
  // lists them. An id of an item that was removed from the kit is left out.
  function plannedKitItemsOf(shot: Shot): PlanGear[] {
    const plannedKitItems: PlanGear[] = []
    for (const planGearId of shot.plan_gear_ids) {
      const plannedKitItem = kitItems.find((kitItem) => kitItem.plan_gear_id === planGearId)
      if (plannedKitItem !== undefined) {
        plannedKitItems.push(plannedKitItem)
      }
    }
    return plannedKitItems
  }

  function scheduleSummaryOf(shot: Shot): ShotScheduleSummary {
    return summarizeShotSchedule(shot, scheduleEntries)
  }

  function dayTabHrefOf(timelineEntryId: string): string {
    return `/plans/${plan.plan_id}/day?entry=${timelineEntryId}`
  }

  // A shot with a block on the Shoot Day is deleted only after the person
  // confirms, because the block goes with it. Any other shot is deleted at once.
  function removeShotOrAskFirst(shot: Shot) {
    if (findOwnBlockOfShot(shot, scheduleEntries) === null) {
      void changeShotStatus(shot.shot_id, "removed")
      return
    }
    setShotAwaitingDeleteConfirmation(shot)
  }

  function confirmShotDeletion() {
    if (shotAwaitingDeleteConfirmation === null) {
      return
    }
    void changeShotStatus(shotAwaitingDeleteConfirmation.shot_id, "removed")
    setShotAwaitingDeleteConfirmation(null)
  }

  // Opens the form that adds a shot to the setup, and opens the setup if its
  // shots are hidden, so the new shot is visible once it is saved.
  function openAddShotFormOfSetup(shotSetupId: string) {
    if (isSetupCollapsed(shotSetupId)) {
      toggleSetupCollapsed(shotSetupId)
    }
    setSetupAddingShotId(shotSetupId)
  }

  function actionsOf(shot: Shot): ShotCardActions {
    return {
      onChangeCaptureStatus: (captureStatus) => void changeCaptureStatus(shot.shot_id, captureStatus),
      onToggleExpanded: () => toggleShotExpanded(shot.shot_id),
      onUploadImage: (imageFile) => uploadReferenceImage(shot.shot_id, imageFile),
      onSetImageFromPin: (pin) => setReferenceImageFromPin(shot.shot_id, pin),
      onRemoveImage: () => removeReferenceImage(shot.shot_id),
      onEdit: () => setEditedShotId(shot.shot_id),
      onDuplicate: () => void copyShot(shot.shot_id),
      onAccept: () => void changeShotStatus(shot.shot_id, "accepted"),
      onRemove: () => removeShotOrAskFirst(shot),
    }
  }

  // An open edit form, a suggestion (which is answered, not dragged), or an
  // accepted card with its grip.
  function renderShotCard(shot: Shot) {
    if (shot.shot_id === editedShotId) {
      return (
        <ShotForm
          key={shot.shot_id}
          editedShot={shot}
          setups={setups}
          locations={locations}
          kitItems={kitItems}
          onCreateSetup={createShotSetup}
          onSave={(editedFields) => editShot(shot.shot_id, editedFields)}
          onCancel={() => setEditedShotId(null)}
        />
      )
    }
    if (shot.shot_status === "suggested") {
      return (
        <ShotCard
          key={shot.shot_id}
          shot={shot}
          shotNumber={null}
          plannedKitItems={plannedKitItemsOf(shot)}
          isExpanded={isShotExpanded(shot.shot_id)}
          actions={actionsOf(shot)}
          scheduleSummary={scheduleSummaryOf(shot)}
          dayTabHref={dayTabHrefOf}
          dragHandle={null}
        />
      )
    }
    return (
      <SortableShotCard
        key={shot.shot_id}
        shot={shot}
        shotNumber={shotListLayout.shotNumberById.get(shot.shot_id) ?? null}
        plannedKitItems={plannedKitItemsOf(shot)}
        isExpanded={isShotExpanded(shot.shot_id)}
        actions={actionsOf(shot)}
        scheduleSummary={scheduleSummaryOf(shot)}
        dayTabHref={dayTabHrefOf}
      />
    )
  }

  // The grid of accepted shots of one group, which is also where a shot can be dropped.
  function renderGroupArea(shotSetupId: string | null, groupShots: Shot[], emptyMessage: string) {
    return (
      <ShotGroupArea
        shotSetupId={shotSetupId}
        shotIds={groupShots.filter((shot) => shot.shot_id !== editedShotId).map((shot) => shot.shot_id)}
        shownCardCount={groupShots.length}
        isShotBeingDragged={isShotBeingDragged}
        emptyMessage={emptyMessage}
      >
        {groupShots.map(renderShotCard)}
      </ShotGroupArea>
    )
  }

  function renderSetupGroup(setupGroup: SetupGroup) {
    const setup = setupGroup.setup
    if (setup === null || setupGroup.setupLetter === null) {
      return null
    }
    const setupLetter = setupGroup.setupLetter
    const isEditingThisSetup = setup.shot_setup_id === editedSetupId
    return (
      <SortableShotSetup key={setup.shot_setup_id} shotSetupId={setup.shot_setup_id} setupLetter={setupLetter}>
        {(dragHandle) => (
          <>
            {isEditingThisSetup ? (
              <ShotSetupForm
                initialDraft={draftOfExistingSetup(setup)}
                locations={locations}
                onSave={(editedFields) => editShotSetup(setup.shot_setup_id, editedFields)}
                onCancel={() => setEditedSetupId(null)}
              />
            ) : (
              <ShotSetupHeading
                setup={setup}
                setupLetter={setupLetter}
                dragHandle={dragHandle}
                shotCount={setupGroup.shots.length}
                isOnShootDaySchedule={findBlockOfSetup(setup.shot_setup_id, scheduleEntries) !== null}
                isCollapsed={isSetupCollapsed(setup.shot_setup_id)}
                onToggleCollapsed={() => toggleSetupCollapsed(setup.shot_setup_id)}
                onEdit={() => setEditedSetupId(setup.shot_setup_id)}
                onAddShot={() => openAddShotFormOfSetup(setup.shot_setup_id)}
                onDuplicate={() => copyShotSetup(setup.shot_setup_id)}
                onDelete={() => removeShotSetup(setup.shot_setup_id)}
              />
            )}
            {setup.shot_setup_id === setupAddingShotId ? (
              <div className={SHOTS_INDENT_CLASS_NAME}>
                <ShotForm
                  editedShot={null}
                  initialShotSetupId={setup.shot_setup_id}
                  setups={setups}
                  locations={locations}
                  kitItems={kitItems}
                  onCreateSetup={createShotSetup}
                  onSave={createShot}
                  onCancel={() => setSetupAddingShotId(null)}
                />
              </div>
            ) : null}
            <Collapsible isOpen={!isSetupCollapsed(setup.shot_setup_id)}>
              <div className={SHOTS_INDENT_CLASS_NAME}>
                {renderGroupArea(
                  setup.shot_setup_id,
                  setupGroup.shots,
                  isShotBeingDragged ? "Drop the shot here." : "No shots in this setup yet.",
                )}
              </div>
            </Collapsible>
          </>
        )}
      </SortableShotSetup>
    )
  }

  // One location: its heading, and its setups below it. A location with a name
  // has a grip and is dragged above or below the other locations; the setups with
  // no location come last and stay there.
  function renderLocationRun(locationRun: LocationRun) {
    const shotLocationId = locationRun.shotLocationId
    const locationCollapseId = shotLocationId ?? NO_LOCATION_COLLAPSE_ID
    const isThisLocationCollapsed = isLocationCollapsed(locationCollapseId) || isLocationBeingDragged
    function renderRunContent(dragHandle: ReactNode | null) {
      return (
        <>
          {shotListLayout.showsLocationHeadings ? (
            <ShotLocationHeading
              dragHandle={dragHandle}
              locationName={locationRun.locationName}
              locationNumber={locationRun.locationNumber}
              setupCount={locationRun.setupGroups.length}
              isCollapsed={isThisLocationCollapsed}
              onToggleCollapsed={() => toggleLocationCollapsed(locationCollapseId)}
              onRename={
                shotLocationId === null ? null : (locationName) => renameShotLocation(shotLocationId, locationName)
              }
              onAddSetup={shotLocationId === null ? null : () => setLocationAddingSetupId(shotLocationId)}
              onDelete={shotLocationId === null ? null : () => removeShotLocation(shotLocationId)}
            />
          ) : null}
          {shotLocationId !== null && shotLocationId === locationAddingSetupId ? (
            <div className={shotListLayout.showsLocationHeadings ? "page-medium:pl-6" : ""}>
              <ShotSetupForm
                initialDraft={{ ...EMPTY_SHOT_SETUP_DRAFT, shotLocationId }}
                locations={locations}
                onSave={async (newShotSetup) => (await createShotSetup(newShotSetup)) !== null}
                onCancel={() => setLocationAddingSetupId(null)}
              />
            </div>
          ) : null}
          <Collapsible isOpen={!isThisLocationCollapsed}>
            <div className={`flex flex-col gap-6 ${shotListLayout.showsLocationHeadings ? "page-medium:pl-6" : ""}`}>
              {locationRun.setupGroups.length === 0 ? (
                <EmptyListMessage>
                  {isSetupBeingDragged
                    ? "Drop the setup here."
                    : "No setups at this location yet. Press the plus next to its name to add one, or drag a setup here."}
                </EmptyListMessage>
              ) : null}
              <SortableContext
                items={locationRun.setupGroups.flatMap((setupGroup) =>
                  setupGroup.setup === null ? [] : [setupDragId(setupGroup.setup.shot_setup_id)],
                )}
                strategy={verticalListSortingStrategy}
              >
                {locationRun.setupGroups.map(renderSetupGroup)}
              </SortableContext>
            </div>
          </Collapsible>
        </>
      )
    }
    if (shotLocationId === null || locationRun.locationName === null) {
      return (
        <div key={locationCollapseId} className="flex flex-col gap-4">
          {renderRunContent(null)}
        </div>
      )
    }
    return (
      <SortableShotLocation key={locationCollapseId} shotLocationId={shotLocationId} locationName={locationRun.locationName}>
        {renderRunContent}
      </SortableShotLocation>
    )
  }

  // The copy of the dragged item that follows the pointer.
  function renderDragOverlay() {
    if (activeDragItem?.kind === "shot") {
      const draggedShot = shownShotList.shots.find((shot) => shot.shot_id === activeDragItem.shotId)
      if (draggedShot === undefined) {
        return null
      }
      return (
        <ShotCard
          shot={draggedShot}
          shotNumber={shotListLayout.shotNumberById.get(draggedShot.shot_id) ?? null}
          plannedKitItems={plannedKitItemsOf(draggedShot)}
          isExpanded={isShotExpanded(draggedShot.shot_id)}
          actions={NO_SHOT_CARD_ACTIONS}
          scheduleSummary={scheduleSummaryOf(draggedShot)}
          dayTabHref={dayTabHrefOf}
          dragHandle={null}
        />
      )
    }
    if (activeDragItem?.kind === "location") {
      const draggedLocationIndex = locations.findIndex(
        (location) => location.shot_location_id === activeDragItem.shotLocationId,
      )
      if (draggedLocationIndex === -1) {
        return null
      }
      return (
        <div className="flex items-center gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high px-4 py-3 text-title-lg font-semibold text-on-surface shadow-overlay">
          <MaterialIcon size="lg" name="folder_open" className="text-outline" />
          Location {formatShotNumber(draggedLocationIndex + 1)} — {locations[draggedLocationIndex].location_name}
        </div>
      )
    }
    if (activeDragItem?.kind === "setup") {
      const draggedSetupIndex = setups.findIndex((setup) => setup.shot_setup_id === activeDragItem.shotSetupId)
      if (draggedSetupIndex === -1) {
        return null
      }
      return (
        <div className="flex items-center gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high px-4 py-3 text-title-md font-semibold text-on-surface shadow-overlay">
          <MaterialIcon size="md" name="layers" className="text-outline" />
          Setup {letterForSetupPosition(draggedSetupIndex)} — {setups[draggedSetupIndex].setup_name}
        </div>
      )
    }
    return null
  }

  // The sentence of the delete dialog: where the shot is on the Shoot Day, and
  // that the block goes with it.
  function shootDayDeleteWarningOf(shot: Shot): string {
    const ownBlock = findOwnBlockOfShot(shot, scheduleEntries)
    const timeRangeText =
      ownBlock === null ? "" : formatMinuteRange(ownBlock.start_minute_of_shoot_day, ownBlock.end_minute_of_shoot_day)
    return `This shot is on the Timeline at ${timeRangeText}. Deleting it also removes that block.`
  }

  const hasSetups = setups.length > 0
  const nothingIsPlannedYet = acceptedShots.length === 0 && !hasSetups && locations.length === 0
  // The group of shots with no setup is also a place to drop a shot while one is
  // dragged, even when it holds none, so a shot can be taken out of its setup.
  const showsUnassignedGroup = shotListLayout.unassignedShots.length > 0 || (isShotBeingDragged && hasSetups)

  return (
    <div className="flex flex-col gap-6">
      <PlanSectionHeader
        description="The pictures you want to come home with, grouped by setup. Drag a shot, a setup, or a location by its grip to reorder it or move it into another setup or location, and mark each shot as you shoot it."
        askClaude={{
          buttonLabel: "Suggest shots",
          sessionName: "Shot list",
          message: ASK_CLAUDE_FOR_SHOTS_MESSAGE,
          unavailableReason: planHasApprovedLocation(plan)
            ? undefined
            : "Claude suggests shots for the light at your location. Approve a location first.",
        }}
        actions={
          <>
            <AddItemButton label="Add location" onPress={() => setIsAddingLocation(true)} />
            <AddItemButton label="Add shot" onPress={() => setIsAddingShot(true)} />
          </>
        }
      />
      {loadErrorMessage === null ? null : <ErrorMessage message={loadErrorMessage} />}
      {actionErrorMessage === null ? null : <ErrorMessage message={actionErrorMessage} />}
      {isAddingLocation ? (
        <ShotLocationForm
          existingLocationNames={locations.map((location) => location.location_name)}
          onSave={createShotLocation}
          onCancel={() => setIsAddingLocation(false)}
        />
      ) : null}
      {isAddingShot ? (
        <ShotForm
          editedShot={null}
          setups={setups}
          locations={locations}
          kitItems={kitItems}
          onCreateSetup={createShotSetup}
          onSave={createShot}
          onCancel={() => setIsAddingShot(false)}
        />
      ) : null}
      {suggestedShots.length > 0 ? (
        <ClaudeSuggestionsSection suggestionCount={suggestedShots.length}>
          <div className={SHOT_GRID_CLASS_NAME}>{suggestedShots.map(renderShotCard)}</div>
        </ClaudeSuggestionsSection>
      ) : null}
      <DndContext
        sensors={sensors}
        collisionDetection={collisionDetection}
        measuring={{ droppable: { strategy: MeasuringStrategy.Always } }}
        accessibility={{ announcements }}
        onDragStart={startDrag}
        onDragOver={moveItemIntoContainerItIsOver}
        onDragEnd={finishDrag}
        onDragCancel={cancelDrag}
      >
        <section className="flex flex-col gap-4" aria-label="Shot list">
          <div className="flex items-center justify-between gap-3">
            <h3 className="eyebrow-label">
              Shot List Progress
            </h3>
            {shotsToCapture.length === 0 ? null : (
              <span className="text-label-md text-on-surface-variant">
                {capturedCount} of {shotsToCapture.length} captured
              </span>
            )}
          </div>
          {shotsToCapture.length === 0 ? null : (
            <div
              role="progressbar"
              aria-label="Shots captured"
              aria-valuemin={0}
              aria-valuemax={shotsToCapture.length}
              aria-valuenow={capturedCount}
              className="h-2 w-full overflow-hidden rounded-full bg-surface-container-high"
            >
              <div
                className="h-full rounded-full bg-tertiary transition-[width] duration-long ease-standard"
                style={{ width: `${(capturedCount / shotsToCapture.length) * 100}%` }}
              />
            </div>
          )}
          {shotList === null && loadErrorMessage === null ? (
            <p className="text-body-md text-outline">Loading the shot list…</p>
          ) : null}
          {shotList !== null && nothingIsPlannedYet ? (
            <EmptyListMessage>
              No shots yet. Ask Claude to suggest a shot list for this shoot, or add a shot yourself.
            </EmptyListMessage>
          ) : null}
          <SortableContext
            items={locations.map((location) => locationDragId(location.shot_location_id))}
            strategy={verticalListSortingStrategy}
          >
            {shotListLayout.locationRuns.map(renderLocationRun)}
          </SortableContext>
          {showsUnassignedGroup ? (
            <div className="flex flex-col gap-3">
              {hasSetups ? (
                <h4 className="flex items-center gap-3 text-title-md font-semibold text-on-surface">
                  <MaterialIcon size="md" name="layers_clear" className="text-outline" />
                  No setup
                </h4>
              ) : null}
              <div className={hasSetups ? SHOTS_INDENT_CLASS_NAME : ""}>
                {renderGroupArea(
                  null,
                  shotListLayout.unassignedShots,
                  "Drop a shot here to take it out of its setup.",
                )}
              </div>
            </div>
          ) : null}
        </section>
        <DragOverlay>{renderDragOverlay()}</DragOverlay>
      </DndContext>
      {shotAwaitingDeleteConfirmation === null ? null : (
        <ConfirmDialog
          iconName="delete_forever"
          iconWellClassName="bg-error/15 text-error"
          heading="Delete this shot?"
          body={shootDayDeleteWarningOf(shotAwaitingDeleteConfirmation)}
          confirmLabel="Delete shot"
          confirmIconName="delete"
          confirmClassName={deleteConfirmButtonClassName}
          onCancel={() => setShotAwaitingDeleteConfirmation(null)}
          onConfirm={confirmShotDeletion}
        />
      )}
    </div>
  )
}
