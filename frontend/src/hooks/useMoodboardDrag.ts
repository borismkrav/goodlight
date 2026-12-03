import {
  closestCenter,
  closestCorners,
  KeyboardSensor,
  PointerSensor,
  pointerWithin,
  useSensor,
  useSensors,
  type Announcements,
  type CollisionDetection,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core"
import { useState } from "react"
import {
  findDropSideOnFolder,
  findDropSideOnReference,
  folderGroupsOf,
  folderIdOfGroup,
  isArrangementDifferent,
  moveFolderToPosition,
  moveReferencesOntoReference,
  moveReferencesToPosition,
  referenceIdsMovedWith,
  type BoardGroup,
  type DropSide,
} from "../moodboard/moodboardBoard.ts"
import { parseMoodboardDragId, type MoodboardDragItem } from "../moodboard/moodboardDragIds.ts"

// How far a pointer must move, in pixels, before a press on a grip becomes a
// drag. Without it, every click on the grip would start one.
const POINTER_DRAG_DISTANCE_PX = 6

// Decides what a dragged item is over. A folder is only ever over other
// folders (never the unsorted pictures, which cannot be moved), and the nearest
// one wins, so a drop between two folders still lands. A picture is over the
// picture under the pointer when there is one, otherwise over the folder
// section under the pointer, and when the pointer is over nothing (or the
// keyboard is moving the picture, which has no pointer) the nearest picture or
// folder section. A picture is never over itself, because its own tile stays in
// the board while it is dragged.
const detectMoodboardCollisions: CollisionDetection = (collisionArguments) => {
  const draggedItem = parseMoodboardDragId(collisionArguments.active.id)
  const containersOfKind = (kind: MoodboardDragItem["kind"], excludesUnsorted: boolean) =>
    collisionArguments.droppableContainers.filter((container) => {
      if (container.id === collisionArguments.active.id) {
        return false
      }
      const containerItem = parseMoodboardDragId(container.id)
      if (containerItem === null || containerItem.kind !== kind) {
        return false
      }
      return !(excludesUnsorted && containerItem.kind === "folder" && containerItem.planReferenceFolderId === null)
    })

  if (draggedItem?.kind === "folder") {
    return closestCenter({ ...collisionArguments, droppableContainers: containersOfKind("folder", true) })
  }
  const tileContainers = containersOfKind("reference", false)
  const folderContainers = containersOfKind("folder", false)
  const pointerCollisions = pointerWithin({
    ...collisionArguments,
    droppableContainers: [...tileContainers, ...folderContainers],
  })
  const tileCollisions = pointerCollisions.filter(
    (collision) => parseMoodboardDragId(collision.id)?.kind === "reference",
  )
  if (tileCollisions.length > 0) {
    return tileCollisions
  }
  if (pointerCollisions.length > 0) {
    return pointerCollisions
  }
  return closestCorners({
    ...collisionArguments,
    droppableContainers: [...tileContainers, ...folderContainers],
  })
}

// Where a line should be drawn to preview a drop: next to the picture with
// `planReferenceId`, on its `side`.
export type ReferenceDropIndicator = {
  planReferenceId: string
  side: DropSide
}

// Where a line should be drawn to preview moving a folder: next to the folder
// section with `planReferenceFolderId`, on its `side`.
export type FolderDropIndicator = {
  planReferenceFolderId: string
  side: DropSide
}

// Works out the line that previews moving a folder, or null when there is none
// to draw. A folder carried over another folder lands on one side of it, and
// `findDropSideOnFolder` is the rule the drop itself uses, so the line is where
// the folder ends up. A folder is never dropped inside another folder, so the
// target is not highlighted.
function findFolderDropIndicator(
  boardGroups: BoardGroup[],
  activeDragItem: MoodboardDragItem | null,
  overItem: MoodboardDragItem | null,
): FolderDropIndicator | null {
  if (activeDragItem?.kind !== "folder" || overItem?.kind !== "folder") {
    return null
  }
  if (activeDragItem.planReferenceFolderId === null || overItem.planReferenceFolderId === null) {
    return null
  }
  const side = findDropSideOnFolder(
    boardGroups,
    activeDragItem.planReferenceFolderId,
    overItem.planReferenceFolderId,
  )
  return side === null ? null : { planReferenceFolderId: overItem.planReferenceFolderId, side }
}

// Works out the line that previews a drop, or null when there is none to draw.
// A picture carried over another picture lands on one side of it, and
// `findDropSideOnReference` is the rule the drop itself uses, so the line is
// where the picture ends up. Nothing is drawn for a picture over a folder,
// which has its own highlight, or for a drop that would change nothing.
function findDropIndicator(
  boardGroups: BoardGroup[],
  selectedReferenceIds: string[],
  activeDragItem: MoodboardDragItem | null,
  overItem: MoodboardDragItem | null,
): ReferenceDropIndicator | null {
  if (activeDragItem?.kind !== "reference" || overItem?.kind !== "reference") {
    return null
  }
  const side = findDropSideOnReference(
    boardGroups,
    referenceIdsMovedWith(activeDragItem.planReferenceId, selectedReferenceIds),
    activeDragItem.planReferenceId,
    overItem.planReferenceId,
  )
  return side === null ? null : { planReferenceId: overItem.planReferenceId, side }
}

// Runs the drag and drop of the Moodboard tab: dragging a picture to another
// place in its folder, into another folder, or out of every folder, and
// dragging a whole folder above or below the others.
//
// Nothing moves while the item is carried: the drop target is only previewed
// (a folder under a dragged picture is highlighted through `overItem`, a picture
// gets the line of `dropIndicator` in the gap on the side where the dragged
// picture will land, and a folder gets the line of `folderDropIndicator` above
// or below it where the dragged folder will land),
// because the pictures sit in columns of different
// heights and a live reshuffle would make every picture jump under the
// pointer. The drop works out the board it leaves with the rules of
// `moodboardBoard.ts` and sends it through `arrangeBoard`, which shows it at
// once and saves it. A drop that leaves everything where it was, and a
// cancelled drag, send nothing. `arrangeErrorMessage` holds the sentence for a
// save the server refused until the next drop.
//
// `selectedReferenceIds` are the pictures selected in select mode (empty when it
// is off). Dragging one of them carries all of them to the drop target;
// dragging a picture that is not selected carries only that picture.
//
// While `isRearrangingBlocked` is true (the flat view of a board that has
// folders, where the pictures on screen are not the folders' own order), a drop
// that would have rearranged the board changes nothing and calls
// `onBlockedRearrange` so the tab can say why. A drop that would have changed
// nothing stays silent. No drop line is drawn either, because it would promise
// a move that does not happen.
export function useMoodboardDrag(
  boardGroups: BoardGroup[],
  selectedReferenceIds: string[],
  arrangeBoard: (arrangedGroups: BoardGroup[]) => Promise<string | null>,
  isRearrangingBlocked: boolean,
  onBlockedRearrange: () => void,
) {
  const [activeDragItem, setActiveDragItem] = useState<MoodboardDragItem | null>(null)
  const [overItem, setOverItem] = useState<MoodboardDragItem | null>(null)
  const [arrangeErrorMessage, setArrangeErrorMessage] = useState<string | null>(null)
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: POINTER_DRAG_DISTANCE_PX } }),
    useSensor(KeyboardSensor),
  )
  const dropIndicator = isRearrangingBlocked
    ? null
    : findDropIndicator(boardGroups, selectedReferenceIds, activeDragItem, overItem)
  const folderDropIndicator = isRearrangingBlocked
    ? null
    : findFolderDropIndicator(boardGroups, activeDragItem, overItem)

  function startDrag(dragStartEvent: DragStartEvent) {
    setArrangeErrorMessage(null)
    setActiveDragItem(parseMoodboardDragId(dragStartEvent.active.id))
  }

  function trackDropTarget(dragOverEvent: DragOverEvent) {
    setOverItem(dragOverEvent.over === null ? null : parseMoodboardDragId(dragOverEvent.over.id))
  }

  // Works out the board a drop leaves. It returns the board unchanged when the
  // item was dropped on nothing or on a target that does not apply, such as a
  // folder dropped on a picture.
  function boardAfterDrop(draggedItem: MoodboardDragItem, droppedOnItem: MoodboardDragItem | null): BoardGroup[] {
    if (droppedOnItem === null) {
      return boardGroups
    }
    if (draggedItem.kind === "folder" && droppedOnItem.kind === "folder") {
      if (draggedItem.planReferenceFolderId === null || droppedOnItem.planReferenceFolderId === null) {
        return boardGroups
      }
      const targetFolderIndex = folderGroupsOf(boardGroups).findIndex(
        (group) => folderIdOfGroup(group) === droppedOnItem.planReferenceFolderId,
      )
      return moveFolderToPosition(boardGroups, draggedItem.planReferenceFolderId, targetFolderIndex)
    }
    if (draggedItem.kind === "reference" && droppedOnItem.kind === "folder") {
      return moveReferencesToPosition(
        boardGroups,
        referenceIdsMovedWith(draggedItem.planReferenceId, selectedReferenceIds),
        droppedOnItem.planReferenceFolderId,
        Number.MAX_SAFE_INTEGER,
      )
    }
    if (draggedItem.kind === "reference" && droppedOnItem.kind === "reference") {
      return moveReferencesOntoReference(
        boardGroups,
        referenceIdsMovedWith(draggedItem.planReferenceId, selectedReferenceIds),
        draggedItem.planReferenceId,
        droppedOnItem.planReferenceId,
      )
    }
    return boardGroups
  }

  async function finishDrag(dragEndEvent: DragEndEvent) {
    const draggedItem = parseMoodboardDragId(dragEndEvent.active.id)
    const droppedOnItem = dragEndEvent.over === null ? null : parseMoodboardDragId(dragEndEvent.over.id)
    setActiveDragItem(null)
    setOverItem(null)
    if (draggedItem === null) {
      return
    }
    const arrangedGroups = boardAfterDrop(draggedItem, droppedOnItem)
    if (!isArrangementDifferent(boardGroups, arrangedGroups)) {
      return
    }
    if (isRearrangingBlocked) {
      onBlockedRearrange()
      return
    }
    setArrangeErrorMessage(await arrangeBoard(arrangedGroups))
  }

  function cancelDrag() {
    setActiveDragItem(null)
    setOverItem(null)
  }

  // What a screen reader says for a dragged item: a picture's caption or a
  // folder's name, where the library would otherwise read out the internal id.
  function describeDragId(dragId: string | number): string {
    const dragItem = parseMoodboardDragId(dragId)
    if (dragItem === null) {
      return "item"
    }
    if (dragItem.kind === "reference") {
      const allReferences = boardGroups.flatMap((group) => group.references)
      const reference = allReferences.find(
        (candidateReference) => candidateReference.plan_reference_id === dragItem.planReferenceId,
      )
      return reference === undefined || reference.caption === "" ? "picture" : `picture ${reference.caption}`
    }
    if (dragItem.planReferenceFolderId === null) {
      return "the unsorted pictures"
    }
    const folderGroup = boardGroups.find(
      (candidateGroup) => folderIdOfGroup(candidateGroup) === dragItem.planReferenceFolderId,
    )
    const folder = folderGroup?.folder
    return folder === null || folder === undefined ? "folder" : `folder ${folder.folder_name}`
  }

  // Like `describeDragId`, but for the item being carried: a selected picture
  // carries the whole selection, so it is described by how many pictures move.
  function describeCarriedDragId(dragId: string | number): string {
    const dragItem = parseMoodboardDragId(dragId)
    if (dragItem?.kind === "reference") {
      const carriedReferenceIds = referenceIdsMovedWith(dragItem.planReferenceId, selectedReferenceIds)
      if (carriedReferenceIds.length > 1) {
        return `${carriedReferenceIds.length} selected pictures`
      }
    }
    return describeDragId(dragId)
  }

  const announcements: Announcements = {
    onDragStart: ({ active }) => `Picked up ${describeCarriedDragId(active.id)}.`,
    onDragOver: ({ active, over }) =>
      over === null ? undefined : `${describeCarriedDragId(active.id)} is over ${describeDragId(over.id)}.`,
    onDragEnd: ({ active, over }) =>
      over === null
        ? `${describeCarriedDragId(active.id)} was dropped where it started.`
        : `${describeCarriedDragId(active.id)} was dropped on ${describeDragId(over.id)}.`,
    onDragCancel: ({ active }) => `Moving ${describeCarriedDragId(active.id)} was cancelled.`,
  }

  return {
    activeDragItem,
    overItem,
    dropIndicator,
    folderDropIndicator,
    arrangeErrorMessage,
    sensors,
    collisionDetection: detectMoodboardCollisions,
    announcements,
    startDrag,
    trackDropTarget,
    finishDrag,
    cancelDrag,
  }
}
