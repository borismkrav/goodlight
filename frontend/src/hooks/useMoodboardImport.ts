import { useState } from "react"
import type { PlanReference } from "../api/planReferenceTypes.ts"
import type { SnackbarNotice } from "../contexts/snackbarContext.ts"
import {
  folderNameOfPickedFolder,
  isPictureInPickedFolder,
  splitFilesByExistingName,
  type DuplicateFile,
} from "../moodboard/moodboardImport.ts"

// What the person chooses for a picked file whose name is already on the board.
export type DuplicateChoice = "replace" | "keep-both" | "skip"

// The file the open question is about, and how many questions are waiting
// including this one, so the dialog can offer to answer them all at once.
export type DuplicatePrompt = DuplicateFile & { waitingCount: number }

// Where the new pictures of one import are filed. It is a function, and not an
// id, because "Add folder" makes its mood board folder only when a picture
// really goes into it: a folder whose files are all skipped or replaced would
// otherwise be left behind empty. The function runs the folder lookup once, and
// every later call returns the same answer. It resolves to the folder id (null
// for the unsorted pictures), or to null when the folder could not be made, in
// which case the person has already been told why.
type ImportDestination = () => Promise<{ planReferenceFolderId: string | null } | null>

type NewPicture = { imageFile: File; destination: ImportDestination }

type WaitingDuplicate = DuplicateFile & { destination: ImportDestination }

type MoodboardImportDependencies = {
  planReferences: PlanReference[]
  addFiles: (imageFiles: File[], planReferenceFolderId: string | null) => void
  replacePictures: (replacements: { imageFile: File; planReferenceId: string }[]) => void
  findOrCreateFolderNamed: (
    folderName: string,
  ) => Promise<{ planReferenceFolderId: string | null; failureMessage: string | null }>
  showSnackbar: (notice: SnackbarNotice) => void
}

function destinationInFolder(planReferenceFolderId: string | null): ImportDestination {
  return () => Promise.resolve({ planReferenceFolderId })
}

// How the person's file picks reach the board. Every way of adding pictures
// (the Add images button, files dropped on the board or on a folder, and the Add
// folder button) comes through here, so one rule decides what a picked file
// is:
//
// 1. A file whose name is already on the board (`splitFilesByExistingName`) is
//    not sent. It waits as a question for the person: replace the picture on the
//    board, keep both, or skip the new file. The questions are asked one at a
//    time, and "apply to all" answers every waiting question the same way.
// 2. Every other file is a new picture. A board has no limit on how many pictures
//    it holds.
// 3. The files that are sent go to the upload queue, which sends them one at a
//    time. A replacement keeps the old picture's folder, place, caption, and tags.
//
// `importPickedFolder` is the Add folder button: it keeps only the pictures of
// the chosen disk folder and files them in a board folder of the same name.
export function useMoodboardImport({
  planReferences,
  addFiles,
  replacePictures,
  findOrCreateFolderNamed,
  showSnackbar,
}: MoodboardImportDependencies) {
  const [waitingDuplicates, setWaitingDuplicates] = useState<WaitingDuplicate[]>([])

  // Files the new pictures, grouped by where they go. Each destination is
  // resolved once, so pictures for a folder that has to be made share it.
  async function addNewPictures(newPictures: NewPicture[]) {
    const filesByDestination = new Map<ImportDestination, File[]>()
    for (const newPicture of newPictures) {
      const filesOfDestination = filesByDestination.get(newPicture.destination) ?? []
      filesByDestination.set(newPicture.destination, [...filesOfDestination, newPicture.imageFile])
    }
    for (const [destination, filesOfDestination] of filesByDestination) {
      const resolvedDestination = await destination()
      if (resolvedDestination !== null) {
        addFiles(filesOfDestination, resolvedDestination.planReferenceFolderId)
      }
    }
  }

  function startImport(pickedFiles: File[], destination: ImportDestination) {
    const { newFiles, duplicateFiles } = splitFilesByExistingName(pickedFiles, planReferences)
    if (duplicateFiles.length > 0) {
      setWaitingDuplicates((currentDuplicates) => [
        ...currentDuplicates,
        ...duplicateFiles.map((duplicateFile) => ({ ...duplicateFile, destination })),
      ])
    }
    void addNewPictures(newFiles.map((imageFile) => ({ imageFile, destination })))
  }

  // Takes the files from the Add images button, or dropped on a folder
  // (`planReferenceFolderId`) or on the board (null). A cancelled picker gives an
  // empty list, which changes nothing.
  function importFiles(pickedFiles: File[], planReferenceFolderId: string | null = null) {
    if (pickedFiles.length === 0) {
      return
    }
    startImport(pickedFiles, destinationInFolder(planReferenceFolderId))
  }

  // Makes the destination of one folder import: the board folder named after the
  // chosen disk folder, looked up or created the first time a picture needs it.
  function destinationInFolderNamed(folderName: string): ImportDestination {
    let folderLookup: ReturnType<ImportDestination> | null = null
    async function lookUpFolder() {
      const { planReferenceFolderId, failureMessage } = await findOrCreateFolderNamed(folderName)
      if (planReferenceFolderId === null) {
        showSnackbar({ tone: "error", message: failureMessage ?? "The folder could not be created." })
        return null
      }
      return { planReferenceFolderId }
    }
    return () => {
      folderLookup ??= lookUpFolder()
      return folderLookup
    }
  }

  // Takes every file of the disk folder the person chose with Add folder. Files
  // that are not pictures are left out. The pictures go in a board folder with the
  // disk folder's name, which is reused when the board already has one.
  function importPickedFolder(pickedFiles: File[]) {
    if (pickedFiles.length === 0) {
      return
    }
    const folderName = folderNameOfPickedFolder(pickedFiles)
    const pictureFiles = pickedFiles.filter(isPictureInPickedFolder)
    if (pictureFiles.length === 0) {
      showSnackbar({ tone: "error", message: `${folderName ?? "That folder"} has no pictures in it.` })
      return
    }
    startImport(pictureFiles, folderName === null ? destinationInFolder(null) : destinationInFolderNamed(folderName))
  }

  // Answers the first waiting question, or every waiting one when
  // `shouldApplyToAll` is true. Replace swaps the pictures on the board. Keep both
  // adds the files as new pictures, like any new file. Skip drops them.
  function resolveDuplicates(choice: DuplicateChoice, shouldApplyToAll: boolean) {
    const answeredDuplicates = shouldApplyToAll ? waitingDuplicates : waitingDuplicates.slice(0, 1)
    setWaitingDuplicates(waitingDuplicates.slice(answeredDuplicates.length))
    if (choice === "replace") {
      replacePictures(
        answeredDuplicates.map(({ imageFile, existingReference }) => ({
          imageFile,
          planReferenceId: existingReference.plan_reference_id,
        })),
      )
    }
    if (choice === "keep-both") {
      void addNewPictures(answeredDuplicates.map(({ imageFile, destination }) => ({ imageFile, destination })))
    }
  }

  const firstWaitingDuplicate = waitingDuplicates[0]
  const duplicatePrompt: DuplicatePrompt | null =
    firstWaitingDuplicate === undefined
      ? null
      : {
          imageFile: firstWaitingDuplicate.imageFile,
          existingReference: firstWaitingDuplicate.existingReference,
          waitingCount: waitingDuplicates.length,
        }

  return { duplicatePrompt, importFiles, importPickedFolder, resolveDuplicates }
}
