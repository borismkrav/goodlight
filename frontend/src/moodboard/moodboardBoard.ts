import type {
  PlanReference,
  PlanReferenceFolder,
  ReferenceArrangement,
} from "../api/planReferenceTypes.ts"

// The pure rules of how the Moodboard tab arranges folders and pictures.
// The tab, the drag code, and the saving code all read them from here, so a
// drop produces the same order on screen as the one sent to the API.
//
// A board is a list of groups. The first group is the unsorted pictures
// (`folder` is null); the others are the folders from the top of the board
// down. Every picture is in exactly one group. The place of a picture is its
// index inside its group, and the place of a folder is its index among the
// folders, so nothing here stores a number: `applyArrangement` writes the
// `sort_position` values from the indexes when a drop is shown or saved.

export type BoardGroup = {
  folder: PlanReferenceFolder | null
  references: PlanReference[]
}

function compareBySortPosition(first: { sort_position: number }, second: { sort_position: number }): number {
  return first.sort_position - second.sort_position
}

// Builds the groups from the two lists the API returns. A picture whose folder
// is not in `folders` (the folder list and the picture list load separately,
// so one can be a moment older than the other) is shown with the unsorted
// pictures rather than dropped from the screen.
export function buildBoardGroups(folders: PlanReferenceFolder[], references: PlanReference[]): BoardGroup[] {
  const orderedFolders = [...folders].sort(compareBySortPosition)
  const knownFolderIds = new Set(orderedFolders.map((folder) => folder.plan_reference_folder_id))
  const orderedReferences = [...references].sort(compareBySortPosition)

  const unsortedReferences = orderedReferences.filter(
    (reference) =>
      reference.plan_reference_folder_id === null || !knownFolderIds.has(reference.plan_reference_folder_id),
  )
  const folderGroups = orderedFolders.map((folder) => ({
    folder,
    references: orderedReferences.filter(
      (reference) => reference.plan_reference_folder_id === folder.plan_reference_folder_id,
    ),
  }))
  return [{ folder: null, references: unsortedReferences }, ...folderGroups]
}

// Joins every picture of the board into one group that has no folder, in board
// order: the unsorted pictures first, then each folder's pictures from the top
// folder down. The flat view of the Moodboard tab draws this group, so the
// pictures run one after another with no folder headings. The result is for
// drawing only; it is never saved, because it would drop the folders.
export function flattenBoardGroups(groups: BoardGroup[]): BoardGroup {
  return { folder: null, references: groups.flatMap((group) => group.references) }
}

export function folderIdOfGroup(group: BoardGroup): string | null {
  return group.folder === null ? null : group.folder.plan_reference_folder_id
}

function findGroupIndexOfFolder(groups: BoardGroup[], folderId: string | null): number {
  return groups.findIndex((group) => folderIdOfGroup(group) === folderId)
}

export function findGroupIndexOfReference(groups: BoardGroup[], planReferenceId: string): number {
  return groups.findIndex((group) =>
    group.references.some((reference) => reference.plan_reference_id === planReferenceId),
  )
}

// Puts a picture in a folder (or among the unsorted ones when
// `destinationFolderId` is null) so that it ends at `destinationIndex` of that
// group. The index counts the group after the picture was taken out of it, which
// is the rule of moving an item inside a list: dragging the first picture onto
// the third makes it the third. An index past the end puts it last. The
// groups are returned unchanged when the picture or the folder is not found.
export function moveReferenceToPosition(
  groups: BoardGroup[],
  planReferenceId: string,
  destinationFolderId: string | null,
  destinationIndex: number,
): BoardGroup[] {
  return moveReferencesToPosition(groups, [planReferenceId], destinationFolderId, destinationIndex)
}

// The pictures that travel when `draggedReferenceId` is dragged: the whole
// selection when the dragged picture is one of the selected pictures, and
// only the dragged picture otherwise. Dragging a picture that is not selected
// therefore never carries the selection along with it by surprise.
export function referenceIdsMovedWith(draggedReferenceId: string, selectedReferenceIds: string[]): string[] {
  return selectedReferenceIds.includes(draggedReferenceId) ? selectedReferenceIds : [draggedReferenceId]
}

// Puts several pictures in a folder (or among the unsorted ones when
// `destinationFolderId` is null) so that they sit together from
// `destinationIndex` of that group. The index counts the group after all of the
// moved pictures were taken out of it, the same rule as for one picture. The
// pictures keep the order they have on the board (the unsorted pictures first,
// then each folder from the top, each from its first picture), whatever order
// they were selected in. An index past the end puts them last. The groups are
// returned unchanged when none of the pictures or the folder is found.
export function moveReferencesToPosition(
  groups: BoardGroup[],
  planReferenceIds: string[],
  destinationFolderId: string | null,
  destinationIndex: number,
): BoardGroup[] {
  const destinationGroupIndex = findGroupIndexOfFolder(groups, destinationFolderId)
  if (destinationGroupIndex === -1) {
    return groups
  }
  const movedReferences = groups.flatMap((group) =>
    group.references.filter((reference) => planReferenceIds.includes(reference.plan_reference_id)),
  )
  if (movedReferences.length === 0) {
    return groups
  }

  const groupsWithoutMovedReferences = groups.map((group) => ({
    ...group,
    references: group.references.filter((reference) => !planReferenceIds.includes(reference.plan_reference_id)),
  }))
  const destinationReferences = [...groupsWithoutMovedReferences[destinationGroupIndex].references]
  const clampedIndex = Math.max(0, Math.min(destinationIndex, destinationReferences.length))
  destinationReferences.splice(clampedIndex, 0, ...movedReferences)
  groupsWithoutMovedReferences[destinationGroupIndex] = {
    ...groupsWithoutMovedReferences[destinationGroupIndex],
    references: destinationReferences,
  }
  return groupsWithoutMovedReferences
}

// The side of the target picture on which dropped pictures end up.
export type DropSide = "before" | "after"

// Says on which side of `targetReferenceId` the pictures in `planReferenceIds`
// end up when they are dropped on it. A picture dragged from earlier in the
// same group ends after the target, and one dragged from later (or from another
// group) ends before it, so the dragged picture lands exactly on the target's
// place. It returns null when a drop on the target changes nothing: the target
// is not on the board, or it is itself being moved, so it has no place to give.
// The drop and the line that previews it both read this, so the line is always
// drawn where the pictures will land.
export function findDropSideOnReference(
  groups: BoardGroup[],
  planReferenceIds: string[],
  draggedReferenceId: string,
  targetReferenceId: string,
): DropSide | null {
  const targetGroupIndex = findGroupIndexOfReference(groups, targetReferenceId)
  if (targetGroupIndex === -1 || planReferenceIds.includes(targetReferenceId)) {
    return null
  }
  const targetGroupReferences = groups[targetGroupIndex].references
  const draggedIndexInTargetGroup = targetGroupReferences.findIndex(
    (reference) => reference.plan_reference_id === draggedReferenceId,
  )
  const targetIndexInTargetGroup = targetGroupReferences.findIndex(
    (reference) => reference.plan_reference_id === targetReferenceId,
  )
  const isDraggedFromEarlierInTargetGroup =
    draggedIndexInTargetGroup !== -1 && draggedIndexInTargetGroup < targetIndexInTargetGroup
  return isDraggedFromEarlierInTargetGroup ? "after" : "before"
}

// Drops the pictures in `planReferenceIds` on another picture, which they take
// the place of: the group of that picture receives them, and they end up on the
// side of it that `findDropSideOnReference` gives. The groups are returned
// unchanged when that function finds nothing to change.
export function moveReferencesOntoReference(
  groups: BoardGroup[],
  planReferenceIds: string[],
  draggedReferenceId: string,
  targetReferenceId: string,
): BoardGroup[] {
  const dropSide = findDropSideOnReference(groups, planReferenceIds, draggedReferenceId, targetReferenceId)
  if (dropSide === null) {
    return groups
  }
  const targetGroup = groups[findGroupIndexOfReference(groups, targetReferenceId)]
  const staysInTargetGroup = targetGroup.references.filter(
    (reference) => !planReferenceIds.includes(reference.plan_reference_id),
  )
  const targetIndexAmongStaying = staysInTargetGroup.findIndex(
    (reference) => reference.plan_reference_id === targetReferenceId,
  )
  const destinationIndex = targetIndexAmongStaying + (dropSide === "after" ? 1 : 0)
  return moveReferencesToPosition(groups, planReferenceIds, folderIdOfGroup(targetGroup), destinationIndex)
}

// Moves a folder so that it ends at `destinationFolderIndex` among the folders
// (counted from 0, the unsorted group not counted). The unsorted group always
// stays first. The groups are returned unchanged when the folder is not found.
export function moveFolderToPosition(
  groups: BoardGroup[],
  folderId: string,
  destinationFolderIndex: number,
): BoardGroup[] {
  const folderGroups = groups.filter((group) => group.folder !== null)
  const movedGroup = folderGroups.find((group) => folderIdOfGroup(group) === folderId)
  if (movedGroup === undefined) {
    return groups
  }
  const otherFolderGroups = folderGroups.filter((group) => group !== movedGroup)
  const clampedIndex = Math.max(0, Math.min(destinationFolderIndex, otherFolderGroups.length))
  otherFolderGroups.splice(clampedIndex, 0, movedGroup)
  return [groups[0], ...otherFolderGroups]
}

// Says on which side of the folder `targetFolderId` the folder `draggedFolderId`
// ends up when it is dropped on it. The drop puts the dragged folder at the
// target's place, so a folder dragged from above ends below the target and one
// dragged from below ends above it. It returns null when a drop changes
// nothing: either folder is not on the board (the unsorted group is not a
// folder and cannot be a target), or the target is the dragged folder itself.
// The drop and the line that previews it both read this, so the line is always
// drawn where the folder will land.
export function findDropSideOnFolder(
  groups: BoardGroup[],
  draggedFolderId: string,
  targetFolderId: string,
): DropSide | null {
  const folderIds = folderGroupsOf(groups).map((group) => folderIdOfGroup(group))
  const draggedFolderIndex = folderIds.indexOf(draggedFolderId)
  const targetFolderIndex = folderIds.indexOf(targetFolderId)
  if (draggedFolderIndex === -1 || targetFolderIndex === -1 || draggedFolderIndex === targetFolderIndex) {
    return null
  }
  return draggedFolderIndex < targetFolderIndex ? "after" : "before"
}

// The folder groups from the top of the board down, without the unsorted group.
export function folderGroupsOf(groups: BoardGroup[]): BoardGroup[] {
  return groups.filter((group) => group.folder !== null)
}

// The folders of the groups, from the top of the board down.
export function foldersOfGroups(groups: BoardGroup[]): PlanReferenceFolder[] {
  return groups.flatMap((group) => (group.folder === null ? [] : [group.folder]))
}

// The body of the request that saves the board as it is arranged here.
export function toReferenceArrangement(groups: BoardGroup[]): ReferenceArrangement {
  return {
    folder_ids: foldersOfGroups(groups).map((folder) => folder.plan_reference_folder_id),
    reference_groups: groups.map((group) => ({
      plan_reference_folder_id: folderIdOfGroup(group),
      plan_reference_ids: group.references.map((reference) => reference.plan_reference_id),
    })),
  }
}

// True when the two arrangements differ in the order of the folders, or in the
// folder or place of any picture. A drop that leaves everything where it was
// sends nothing.
export function isArrangementDifferent(firstGroups: BoardGroup[], secondGroups: BoardGroup[]): boolean {
  const firstArrangement = toReferenceArrangement(firstGroups)
  const secondArrangement = toReferenceArrangement(secondGroups)
  return JSON.stringify(firstArrangement) !== JSON.stringify(secondArrangement)
}

// The two lists the API would return after saving `groups`: every folder and
// picture gets the folder and the `sort_position` (counted from 1) its place in
// `groups` gives it. The tab shows this at once, before the server answers, so
// a dropped picture does not jump back while the request is on its way.
export function applyArrangement(
  groups: BoardGroup[],
): { folders: PlanReferenceFolder[]; references: PlanReference[] } {
  const folders = foldersOfGroups(groups).map((folder, folderIndex) => ({
    ...folder,
    sort_position: folderIndex + 1,
  }))
  const references = groups.flatMap((group) =>
    group.references.map((reference, referenceIndex) => ({
      ...reference,
      plan_reference_folder_id: folderIdOfGroup(group),
      sort_position: referenceIndex + 1,
    })),
  )
  return { folders, references }
}
