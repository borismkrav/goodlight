import {
  closestCenter,
  closestCorners,
  KeyboardSensor,
  PointerSensor,
  pointerWithin,
  useSensor,
  useSensors,
  type Announcements,
  type Collision,
  type CollisionDetection,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core"
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable"
import { useState } from "react"
import type { Shot, ShotList, ShotSetup } from "../api/shotTypes.ts"
import { parseShotDragId, type ShotDragItem } from "../shots/shotDragIds.ts"
import {
  acceptedShotsOfGroup,
  isArrangementDifferent,
  moveLocationToPosition,
  moveSetupToPosition,
  moveShotToPosition,
  setupsOfLocation,
} from "../shots/shotListLayout.ts"

// How far a pointer must move, in pixels, before a press on a grip becomes a
// drag. Without it, every click on the grip would start one.
const POINTER_DRAG_DISTANCE_PX = 6

// Where a setup sits among the setups of its own location, counting from 0.
function indexOfSetupInItsLocation(shotList: ShotList, setup: ShotSetup): number {
  return setupsOfLocation(shotList, setup.shot_location_id).findIndex(
    (locationSetup) => locationSetup.shot_setup_id === setup.shot_setup_id,
  )
}

// Where a shot sits among the accepted shots of its own group (its setup, or
// the shots with no setup), counting from 0. A drop puts the dragged shot at
// this index.
function indexOfShotInItsGroup(shotList: ShotList, shot: Shot): number {
  return acceptedShotsOfGroup(shotList, shot.shot_setup_id).findIndex((groupShot) => groupShot.shot_id === shot.shot_id)
}

// The list while a shot is carried over `overItem`, or the same list when the
// shot is already where the item says. A shot is carried into a setup it is
// over (its grid, its heading, or the collapsed setup), and into the last setup
// of a location it is over (the location's heading or the gap between its
// setups), because a shot is never in a location without a setup. A location
// with no setup takes nothing. Moves inside the same group are left to the
// sortable list, which slides the neighbors aside, and are saved on the drop.
function listAfterShotIsCarriedOver(shotList: ShotList, draggedShotId: string, overItem: ShotDragItem): ShotList {
  const draggedShot = shotList.shots.find((shot) => shot.shot_id === draggedShotId)
  if (draggedShot === undefined) {
    return shotList
  }
  if (overItem.kind === "group" || overItem.kind === "setup") {
    if (overItem.shotSetupId === draggedShot.shot_setup_id) {
      return shotList
    }
    const endOfSetupIndex = acceptedShotsOfGroup(shotList, overItem.shotSetupId).length
    return moveShotToPosition(shotList, draggedShotId, overItem.shotSetupId, endOfSetupIndex)
  }
  if (overItem.kind === "shot") {
    const overShot = shotList.shots.find((shot) => shot.shot_id === overItem.shotId)
    if (overShot === undefined || overShot.shot_setup_id === draggedShot.shot_setup_id) {
      return shotList
    }
    const overShotIndex = indexOfShotInItsGroup(shotList, overShot)
    return moveShotToPosition(shotList, draggedShotId, overShot.shot_setup_id, overShotIndex)
  }
  const setupsOfOverLocation = setupsOfLocation(shotList, overItem.shotLocationId)
  const lastSetupOfOverLocation = setupsOfOverLocation[setupsOfOverLocation.length - 1]
  const isShotAlreadyInOverLocation = setupsOfOverLocation.some(
    (setup) => setup.shot_setup_id === draggedShot.shot_setup_id,
  )
  if (lastSetupOfOverLocation === undefined || isShotAlreadyInOverLocation) {
    return shotList
  }
  const endOfLastSetupIndex = acceptedShotsOfGroup(shotList, lastSetupOfOverLocation.shot_setup_id).length
  return moveShotToPosition(shotList, draggedShotId, lastSetupOfOverLocation.shot_setup_id, endOfLastSetupIndex)
}

// The list while a setup is carried over `overItem`, or the same list when the
// setup is already under the location the item says. Over a setup of another
// location, the dragged setup takes that setup's place, so it can be put between
// two setups. Over a location (its heading, its gap, or the whole location when
// it has no setup), it goes to the end of that location. Moves inside the same
// location are left to the sortable list and are saved on the drop.
function listAfterSetupIsCarriedOver(shotList: ShotList, draggedSetupId: string, overItem: ShotDragItem): ShotList {
  const draggedSetup = shotList.setups.find((setup) => setup.shot_setup_id === draggedSetupId)
  if (draggedSetup === undefined) {
    return shotList
  }
  if (overItem.kind === "setup") {
    const overSetup = shotList.setups.find((setup) => setup.shot_setup_id === overItem.shotSetupId)
    if (overSetup === undefined || overSetup.shot_location_id === draggedSetup.shot_location_id) {
      return shotList
    }
    const overSetupIndex = indexOfSetupInItsLocation(shotList, overSetup)
    return moveSetupToPosition(shotList, draggedSetupId, overSetup.shot_location_id, overSetupIndex)
  }
  if (overItem.kind === "location" && overItem.shotLocationId !== draggedSetup.shot_location_id) {
    const endOfLocationIndex = setupsOfLocation(shotList, overItem.shotLocationId).length
    return moveSetupToPosition(shotList, draggedSetupId, overItem.shotLocationId, endOfLocationIndex)
  }
  return shotList
}

// Runs the drag and drop of the Shots tab: dragging a shot inside its setup or
// into another setup (or out of every setup), dragging a setup above or below the
// other setups of its location or into another location, and dragging a whole
// location above or below the other locations.
//
// While something is dragged, the tab shows `displayedShotList`, a working copy
// that changes as the item moves, so the shot numbers and setup letters change
// under the person's hand. Nothing is sent until the item is dropped. A drop sends
// the finished list through `arrangeShotList` (which shows it at once and saves
// it), and a cancelled drag throws the copy away. A drop that leaves everything
// where it was sends nothing.
export function useShotListDrag(shotList: ShotList | null, arrangeShotList: (arrangedShotList: ShotList) => Promise<boolean>) {
  const [draftShotList, setDraftShotList] = useState<ShotList | null>(null)
  const [activeDragItem, setActiveDragItem] = useState<ShotDragItem | null>(null)
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: POINTER_DRAG_DISTANCE_PX } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  )

  // The list the screen is drawing right now, which the collision rules read to
  // tell which location a dragged setup is under.
  const currentShotList = draftShotList ?? shotList

  // Decides what a dragged item is over, most specific first, so that dropping
  // on a part of an item never swallows the drop on a smaller item inside it.
  // - A location is only ever over other locations, and the nearest one wins.
  // - A setup is over the other setup under the pointer, otherwise over the
  //   location under the pointer when that is not its own location, otherwise
  //   over the nearest setup (which is how it is put at the end of its own
  //   location, and what the keyboard, which has no pointer, uses).
  // - A shot is over the shot under the pointer, otherwise the group of shots,
  //   otherwise the setup, otherwise the location under the pointer. When the
  //   pointer is over nothing (or the keyboard is moving the shot) it is over
  //   the nearest shot or group.
  const detectShotListCollisions: CollisionDetection = (collisionArguments) => {
    const draggedItem = parseShotDragId(collisionArguments.active.id)
    const containersOfKinds = (kinds: ShotDragItem["kind"][]) =>
      collisionArguments.droppableContainers.filter((container) => {
        const containerItem = parseShotDragId(container.id)
        return containerItem !== null && kinds.includes(containerItem.kind)
      })
    const collisionsOfKind = (collisions: Collision[], kind: ShotDragItem["kind"]) =>
      collisions.filter((collision) => parseShotDragId(collision.id)?.kind === kind)

    if (draggedItem?.kind === "location") {
      return closestCenter({ ...collisionArguments, droppableContainers: containersOfKinds(["location"]) })
    }
    if (draggedItem?.kind === "setup") {
      const draggedSetup = currentShotList?.setups.find((setup) => setup.shot_setup_id === draggedItem.shotSetupId)
      const otherSetupContainers = containersOfKinds(["setup"]).filter(
        (container) => container.id !== collisionArguments.active.id,
      )
      const otherLocationContainers = containersOfKinds(["location"]).filter((container) => {
        const containerItem = parseShotDragId(container.id)
        return containerItem?.kind === "location" && containerItem.shotLocationId !== draggedSetup?.shot_location_id
      })
      const pointerCollisions = pointerWithin({
        ...collisionArguments,
        droppableContainers: [...otherSetupContainers, ...otherLocationContainers],
      })
      const setupCollisions = collisionsOfKind(pointerCollisions, "setup")
      if (setupCollisions.length > 0) {
        return setupCollisions
      }
      if (pointerCollisions.length > 0) {
        return pointerCollisions
      }
      return closestCenter({ ...collisionArguments, droppableContainers: containersOfKinds(["setup"]) })
    }
    const pointerCollisions = pointerWithin({
      ...collisionArguments,
      droppableContainers: containersOfKinds(["shot", "group", "setup", "location"]),
    })
    for (const kind of ["shot", "group", "setup", "location"] as const) {
      const collisionsOfThisKind = collisionsOfKind(pointerCollisions, kind)
      if (collisionsOfThisKind.length > 0) {
        return collisionsOfThisKind
      }
    }
    return closestCorners({ ...collisionArguments, droppableContainers: containersOfKinds(["shot", "group"]) })
  }

  function startDrag(dragStartEvent: DragStartEvent) {
    setActiveDragItem(parseShotDragId(dragStartEvent.active.id))
    setDraftShotList(shotList)
  }

  // Moves the dragged shot or setup into the group or location it is over as
  // soon as it is over one (`listAfterShotIsCarriedOver` and
  // `listAfterSetupIsCarriedOver` hold the rules), so the cards make room under
  // the person's hand. A location is never moved while it is carried, because it
  // only changes places with another location, which the sortable list shows.
  function moveItemIntoContainerItIsOver(dragOverEvent: DragOverEvent) {
    const draggedItem = parseShotDragId(dragOverEvent.active.id)
    const overItem = dragOverEvent.over === null ? null : parseShotDragId(dragOverEvent.over.id)
    if (draggedItem === null || overItem === null || draftShotList === null) {
      return
    }
    if (draggedItem.kind === "shot") {
      setDraftShotList(listAfterShotIsCarriedOver(draftShotList, draggedItem.shotId, overItem))
    } else if (draggedItem.kind === "setup") {
      setDraftShotList(listAfterSetupIsCarriedOver(draftShotList, draggedItem.shotSetupId, overItem))
    }
  }

  // Works out the list the drop leaves: the working copy, with the dragged item
  // put in the place of the item it was dropped on.
  function listAfterDrop(dragEndEvent: DragEndEvent, workingShotList: ShotList): ShotList {
    const draggedItem = parseShotDragId(dragEndEvent.active.id)
    const overItem = dragEndEvent.over === null ? null : parseShotDragId(dragEndEvent.over.id)
    if (draggedItem === null || overItem === null) {
      return workingShotList
    }
    if (draggedItem.kind === "location" && overItem.kind === "location") {
      const overLocationIndex = workingShotList.locations.findIndex(
        (location) => location.shot_location_id === overItem.shotLocationId,
      )
      return moveLocationToPosition(workingShotList, draggedItem.shotLocationId, overLocationIndex)
    }
    if (draggedItem.kind === "setup" && overItem.kind === "setup") {
      const overSetup = workingShotList.setups.find((setup) => setup.shot_setup_id === overItem.shotSetupId)
      if (overSetup === undefined) {
        return workingShotList
      }
      // Over a setup of another location, the working copy already holds the
      // dragged setup under that location, so this puts it at that setup's place.
      const overSetupIndex = indexOfSetupInItsLocation(workingShotList, overSetup)
      return moveSetupToPosition(workingShotList, draggedItem.shotSetupId, overSetup.shot_location_id, overSetupIndex)
    }
    if (draggedItem.kind === "shot" && overItem.kind === "shot" && draggedItem.shotId !== overItem.shotId) {
      const draggedShot = workingShotList.shots.find((shot) => shot.shot_id === draggedItem.shotId)
      const overShot = workingShotList.shots.find((shot) => shot.shot_id === overItem.shotId)
      if (draggedShot === undefined || overShot === undefined || draggedShot.shot_setup_id !== overShot.shot_setup_id) {
        return workingShotList
      }
      const overShotIndex = indexOfShotInItsGroup(workingShotList, overShot)
      return moveShotToPosition(workingShotList, draggedItem.shotId, overShot.shot_setup_id, overShotIndex)
    }
    return workingShotList
  }

  function finishDrag(dragEndEvent: DragEndEvent) {
    const workingShotList = draftShotList
    setActiveDragItem(null)
    setDraftShotList(null)
    if (workingShotList === null || shotList === null) {
      return
    }
    const finalShotList = listAfterDrop(dragEndEvent, workingShotList)
    if (isArrangementDifferent(shotList, finalShotList)) {
      void arrangeShotList(finalShotList)
    }
  }

  function cancelDrag() {
    setActiveDragItem(null)
    setDraftShotList(null)
  }

  // What a screen reader says for a dragged item: its title or its name, where
  // the library would otherwise read out the internal id.
  function describeDragId(dragId: string | number): string {
    const dragItem = parseShotDragId(dragId)
    if (dragItem === null || currentShotList === null) {
      return "item"
    }
    if (dragItem.kind === "shot") {
      const shot = currentShotList.shots.find((candidateShot) => candidateShot.shot_id === dragItem.shotId)
      return shot === undefined ? "shot" : `shot ${shot.title}`
    }
    if (dragItem.kind === "setup") {
      const setup = currentShotList.setups.find((candidateSetup) => candidateSetup.shot_setup_id === dragItem.shotSetupId)
      return setup === undefined ? "setup" : `setup ${setup.setup_name}`
    }
    if (dragItem.kind === "location") {
      const location = currentShotList.locations.find(
        (candidateLocation) => candidateLocation.shot_location_id === dragItem.shotLocationId,
      )
      return location === undefined ? "location" : `location ${location.location_name}`
    }
    return dragItem.shotSetupId === null ? "the shots with no setup" : "a setup"
  }

  const announcements: Announcements = {
    onDragStart: ({ active }) => `Picked up ${describeDragId(active.id)}.`,
    onDragOver: ({ active, over }) =>
      over === null ? undefined : `${describeDragId(active.id)} is over ${describeDragId(over.id)}.`,
    onDragEnd: ({ active, over }) =>
      over === null
        ? `${describeDragId(active.id)} was dropped where it started.`
        : `${describeDragId(active.id)} was dropped on ${describeDragId(over.id)}.`,
    onDragCancel: ({ active }) => `Moving ${describeDragId(active.id)} was cancelled.`,
  }

  return {
    // The list to draw: the working copy during a drag, otherwise the saved list.
    displayedShotList: currentShotList,
    activeDragItem,
    sensors,
    collisionDetection: detectShotListCollisions,
    announcements,
    startDrag,
    moveItemIntoContainerItIsOver,
    finishDrag,
    cancelDrag,
  }
}
