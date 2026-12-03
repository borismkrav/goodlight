import { errorText } from "../api/apiClient.ts"
import {
  arrangeReferenceBoard,
  createReferenceFolder,
  deleteReference,
  deleteReferenceFolder,
  listPlanReferences,
  listReferenceFolders,
  renameReferenceFolder,
  replaceReferenceImage,
  updateReferenceCaption,
  updateReferenceTags,
  uploadReference,
} from "../api/planReferenceClient.ts"
import type { PlanReference, PlanReferenceFolder } from "../api/planReferenceTypes.ts"
import {
  applyArrangement,
  buildBoardGroups,
  moveReferencesToPosition,
  toReferenceArrangement,
  type BoardGroup,
} from "../moodboard/moodboardBoard.ts"
import type { PictureTagUpdate } from "../moodboard/moodboardTags.ts"
import { findFolderNamed } from "../moodboard/moodboardImport.ts"
import { notifyPlanContentChanged, useLoadedPlanContent } from "../planContentChanges.ts"

const LOAD_FAILURE_MESSAGE = "The mood board could not be loaded."
const FOLDER_LOAD_FAILURE_MESSAGE = "The mood board folders could not be loaded."

// The mood board of one plan (its pictures and its folders) and the changes
// the Moodboard tab makes. Each change resolves to the error sentence to show
// beside the control that made it, or null when it worked. The sentence is
// returned, and not held here, because an upload tile, a caption field, a tag
// editor, and a delete dialog each show their own failure in their own place.
// After most changes, failed or not, the notifier loads both lists again, so the
// tab and the tab bar's count agree and a refused change shows the board the
// server holds. A caption or tag save is the exception: its answer is the
// stored picture, so a save that worked puts that answer on the board and
// loads nothing again (`showStoredReferences`).
export function usePlanReferences(planId: string) {
  const {
    content: planReferences,
    setContent: setPlanReferences,
    loadErrorMessage: referenceLoadErrorMessage,
  } = useLoadedPlanContent(planId, "references", listPlanReferences, LOAD_FAILURE_MESSAGE)
  const {
    content: folders,
    setContent: setFolders,
    loadErrorMessage: folderLoadErrorMessage,
  } = useLoadedPlanContent(planId, "references", listReferenceFolders, FOLDER_LOAD_FAILURE_MESSAGE)

  function notifyMoodboardChanged() {
    notifyPlanContentChanged({ planId, changedContentKinds: ["references"] })
  }

  async function runChange(change: () => Promise<unknown>, fallbackMessage: string): Promise<string | null> {
    try {
      await change()
      return null
    } catch (error: unknown) {
      return errorText(error, fallbackMessage)
    } finally {
      notifyMoodboardChanged()
    }
  }

  // Puts pictures as the server stored them in place of their copies on the
  // board. The other pictures stay as they are.
  function showStoredReferences(storedReferences: PlanReference[]) {
    const storedReferencesById = new Map(
      storedReferences.map((storedReference) => [storedReference.plan_reference_id, storedReference]),
    )
    setPlanReferences((currentReferences) =>
      currentReferences === null
        ? currentReferences
        : currentReferences.map(
            (reference) => storedReferencesById.get(reference.plan_reference_id) ?? reference,
          ),
    )
  }

  // Runs a caption or tag save. The save resolves to the pictures as the
  // server stored them, which go on the board, and nothing loads again: a
  // caption or tags do not change the tab bar's count or any other tab. A save
  // that failed, in part or in full, loads the board again, so it shows what
  // the server holds.
  async function runPictureFieldSave(
    savePictureFields: () => Promise<PlanReference[]>,
    fallbackMessage: string,
  ): Promise<string | null> {
    try {
      showStoredReferences(await savePictureFields())
      return null
    } catch (error: unknown) {
      notifyMoodboardChanged()
      return errorText(error, fallbackMessage)
    }
  }

  // The new reference is added to the list on screen the moment the server
  // returns it, and the reload that follows confirms it. Without this, the
  // upload tile would vanish and the picture would appear only after the
  // reload, leaving a gap in the board between the two.
  // `planReferenceFolderId` is the folder the picture was dropped on, or null for
  // the unsorted pictures.
  function addUpload(
    imageFile: File,
    planReferenceFolderId: string | null,
    onUploadProgress: (fractionUploaded: number) => void,
  ): Promise<string | null> {
    return runChange(async () => {
      const addedReference = await uploadReference(planId, imageFile, planReferenceFolderId, onUploadProgress)
      setPlanReferences((currentReferences) =>
        currentReferences === null ? currentReferences : [...currentReferences, addedReference],
      )
    }, "The picture could not be uploaded.")
  }

  // Swaps the picture of a reference that is already on the board. The server
  // keeps the caption, tags, folder, and place, and returns the reference with
  // its new size and picture address; it replaces the old copy on screen at once,
  // so the tile shows the new picture and not the one the browser cached.
  function replaceUpload(
    planReferenceId: string,
    imageFile: File,
    onUploadProgress: (fractionUploaded: number) => void,
  ): Promise<string | null> {
    return runChange(async () => {
      const replacedReference = await replaceReferenceImage(planId, planReferenceId, imageFile, onUploadProgress)
      setPlanReferences((currentReferences) =>
        currentReferences === null
          ? currentReferences
          : currentReferences.map((reference) =>
              reference.plan_reference_id === replacedReference.plan_reference_id ? replacedReference : reference,
            ),
      )
    }, "The picture could not be replaced.")
  }

  function changeCaption(planReferenceId: string, caption: string): Promise<string | null> {
    return runPictureFieldSave(
      async () => [await updateReferenceCaption(planId, planReferenceId, caption)],
      "The caption could not be saved.",
    )
  }

  // The new tags are shown on the picture at once, so a chip appears the moment
  // Enter is pressed and not after the round trip. The server's answer then
  // replaces them with the tags as the API cleaned and stored them.
  function changeTags(planReferenceId: string, tags: string[]): Promise<string | null> {
    setPlanReferences((currentReferences) =>
      currentReferences === null
        ? currentReferences
        : currentReferences.map((reference) =>
            reference.plan_reference_id === planReferenceId ? { ...reference, tags } : reference,
          ),
    )
    return runPictureFieldSave(
      async () => [await updateReferenceTags(planId, planReferenceId, tags)],
      "The tags could not be saved.",
    )
  }

  // Saves new tags on several pictures at once, one request each, sent together.
  // Like `changeTags`, the new tags are shown at once and the server's answers
  // replace them. If some requests fail, the sentence says how many, and the
  // board loads again to show the tags the server holds.
  function changeTagsOfReferences(tagUpdates: PictureTagUpdate[]): Promise<string | null> {
    const newTagsByReferenceId = new Map(tagUpdates.map((tagUpdate) => [tagUpdate.planReferenceId, tagUpdate.tags]))
    setPlanReferences((currentReferences) =>
      currentReferences === null
        ? currentReferences
        : currentReferences.map((reference) => {
            const newTags = newTagsByReferenceId.get(reference.plan_reference_id)
            return newTags === undefined ? reference : { ...reference, tags: newTags }
          }),
    )
    return runPictureFieldSave(async () => {
      const saveResults = await Promise.allSettled(
        tagUpdates.map((tagUpdate) => updateReferenceTags(planId, tagUpdate.planReferenceId, tagUpdate.tags)),
      )
      const storedReferences: PlanReference[] = []
      for (const saveResult of saveResults) {
        if (saveResult.status === "fulfilled") {
          storedReferences.push(saveResult.value)
        }
      }
      const failedCount = tagUpdates.length - storedReferences.length
      if (failedCount > 0) {
        throw new Error(`${failedCount} of ${tagUpdates.length} pictures could not be tagged.`)
      }
      return storedReferences
    }, "The tags could not be saved.")
  }

  function removeReference(planReferenceId: string): Promise<string | null> {
    return runChange(() => deleteReference(planId, planReferenceId), "The reference could not be deleted.")
  }

  // Deletes every picture in `planReferenceIds` with one request each, sent
  // together. The pictures that were deleted leave the screen at once, and if
  // some requests failed the sentence says how many, while the reload that
  // follows brings back the pictures that are still on the server.
  function removeReferences(planReferenceIds: string[]): Promise<string | null> {
    return runChange(async () => {
      const deletionResults = await Promise.allSettled(
        planReferenceIds.map((planReferenceId) => deleteReference(planId, planReferenceId)),
      )
      const deletedReferenceIds = planReferenceIds.filter(
        (_planReferenceId, index) => deletionResults[index].status === "fulfilled",
      )
      setPlanReferences((currentReferences) =>
        currentReferences === null
          ? currentReferences
          : currentReferences.filter((reference) => !deletedReferenceIds.includes(reference.plan_reference_id)),
      )
      const failedCount = planReferenceIds.length - deletedReferenceIds.length
      if (failedCount > 0) {
        throw new Error(`${failedCount} of ${planReferenceIds.length} pictures could not be deleted.`)
      }
    }, "The pictures could not be deleted.")
  }

  function addFolder(folderName: string): Promise<string | null> {
    return runChange(() => createReferenceFolder(planId, folderName), "The folder could not be created.")
  }

  // Creates a folder from a picture's details dialog, or from the selection, and
  // files the picture or pictures in it, so the person does not create the folder
  // and then find it in the folder list. The two requests are separate routes:
  // the folder is created first because the arrangement route needs its id. The
  // pictures are shown in the new folder at once, like any other move. If the
  // second request fails the folder already exists, so the sentence says that the
  // folder was made and only the move failed.
  async function addFolderForReferences(planReferenceIds: string[], folderName: string): Promise<string | null> {
    let createdFolder: PlanReferenceFolder
    try {
      createdFolder = await createReferenceFolder(planId, folderName)
    } catch (error: unknown) {
      notifyMoodboardChanged()
      return errorText(error, "The folder could not be created.")
    }
    return runChange(async () => {
      const groupsWithNewFolder = buildBoardGroups([createdFolder, ...(folders ?? [])], planReferences ?? [])
      const arrangedGroups = moveReferencesToPosition(
        groupsWithNewFolder,
        planReferenceIds,
        createdFolder.plan_reference_folder_id,
        Number.MAX_SAFE_INTEGER,
      )
      const arrangedBoard = applyArrangement(arrangedGroups)
      setFolders(arrangedBoard.folders)
      setPlanReferences(arrangedBoard.references)
      await arrangeReferenceBoard(planId, toReferenceArrangement(arrangedGroups))
    }, "The folder was created, but the picture could not be moved into it.")
  }

  // Returns the id of the board folder called `folderName` (ignoring letter
  // case), and makes the folder first when there is none. "Add folder" uses it so
  // that choosing the same disk folder twice fills one board folder and does not
  // make a second one with the same name. The folder is shown at once, and the
  // reload that follows confirms it. If it cannot be made (for example, the board
  // already has the most folders), `planReferenceFolderId` is null and
  // `failureMessage` says why.
  async function findOrCreateFolderNamed(
    folderName: string,
  ): Promise<{ planReferenceFolderId: string | null; failureMessage: string | null }> {
    const existingFolder = findFolderNamed(folders ?? [], folderName)
    if (existingFolder !== undefined) {
      return { planReferenceFolderId: existingFolder.plan_reference_folder_id, failureMessage: null }
    }
    try {
      const createdFolder = await createReferenceFolder(planId, folderName)
      setFolders((currentFolders) => (currentFolders === null ? currentFolders : [createdFolder, ...currentFolders]))
      return { planReferenceFolderId: createdFolder.plan_reference_folder_id, failureMessage: null }
    } catch (error: unknown) {
      return { planReferenceFolderId: null, failureMessage: errorText(error, "The folder could not be created.") }
    } finally {
      notifyMoodboardChanged()
    }
  }

  function renameFolder(planReferenceFolderId: string, folderName: string): Promise<string | null> {
    return runChange(
      () => renameReferenceFolder(planId, planReferenceFolderId, folderName),
      "The folder could not be renamed.",
    )
  }

  function removeFolder(planReferenceFolderId: string): Promise<string | null> {
    return runChange(
      () => deleteReferenceFolder(planId, planReferenceFolderId),
      "The folder could not be deleted.",
    )
  }

  // Shows the dropped arrangement at once and then saves it. Showing it first
  // keeps a dropped picture where the person put it while the request is on its
  // way; if the server refuses the arrangement, the reload that follows puts
  // the board back as the server holds it.
  function arrangeBoard(arrangedGroups: BoardGroup[]): Promise<string | null> {
    const arrangedBoard = applyArrangement(arrangedGroups)
    setFolders(arrangedBoard.folders)
    setPlanReferences(arrangedBoard.references)
    return runChange(
      () => arrangeReferenceBoard(planId, toReferenceArrangement(arrangedGroups)),
      "The mood board could not be rearranged.",
    )
  }

  return {
    planReferences,
    folders,
    loadErrorMessage: referenceLoadErrorMessage ?? folderLoadErrorMessage,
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
  }
}

// The number the Moodboard tab's chip shows: every reference on the board. Null
// while it loads, so the chip is not drawn with a wrong number.
export function usePlanReferenceCount(planId: string): number | null {
  const { content: planReferences } = useLoadedPlanContent(planId, "references", listPlanReferences, LOAD_FAILURE_MESSAGE)
  return planReferences === null ? null : planReferences.length
}
