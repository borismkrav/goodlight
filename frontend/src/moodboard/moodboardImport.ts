import { MAX_FOLDER_NAME_LENGTH, type PlanReference, type PlanReferenceFolder } from "../api/planReferenceTypes.ts"
import { normalizeNameForComparison } from "../duplicateName.ts"

// The rules that decide what happens to files the person picks for the mood
// board, before any of them is sent: which picked files are pictures, which of
// them are a second copy of a picture already on the board, and how many fit.
// They are plain functions with no React in them, so each rule can be tested on
// its own.

// A picked file that has the same name as a picture already on the board.
export type DuplicateFile = {
  imageFile: File
  existingReference: PlanReference
}

// The picture on the board that came from a file with the same name as
// `imageFile`, or undefined when there is none. A reference whose name is
// empty (stored before the app kept names) never matches, because an empty name
// says nothing about which file it came from. When several pictures share the
// name, the first in board order is returned.
export function findReferenceWithSameFileName(
  imageFile: File,
  references: PlanReference[],
): PlanReference | undefined {
  const pickedName = normalizeNameForComparison(imageFile.name)
  if (pickedName === "") {
    return undefined
  }
  return references.find(
    (reference) =>
      reference.original_file_name !== "" && normalizeNameForComparison(reference.original_file_name) === pickedName,
  )
}

// Sorts picked files into the ones with a new name, which are added as new
// pictures, and the ones whose name is already on the board, which wait for the
// person to choose. Each list keeps the order the files were picked in.
export function splitFilesByExistingName(
  imageFiles: File[],
  references: PlanReference[],
): { newFiles: File[]; duplicateFiles: DuplicateFile[] } {
  const newFiles: File[] = []
  const duplicateFiles: DuplicateFile[] = []
  for (const imageFile of imageFiles) {
    const existingReference = findReferenceWithSameFileName(imageFile, references)
    if (existingReference === undefined) {
      newFiles.push(imageFile)
    } else {
      duplicateFiles.push({ imageFile, existingReference })
    }
  }
  return { newFiles, duplicateFiles }
}

// True for a file in a picked folder that is worth sending. A folder holds
// other things next to its pictures (`.DS_Store`, notes, videos), and the picker
// ignores `accept` for folders, so each file is checked here. A name that starts
// with a dot is a hidden file: macOS leaves `._IMG_1.jpg` copies beside
// pictures on some drives, and they look like images by name but cannot be opened.
export function isPictureInPickedFolder(pickedFile: File): boolean {
  return pickedFile.type.startsWith("image/") && !pickedFile.name.startsWith(".")
}

// The mood board folder name for a picked folder: the folder's own name,
// cut to the longest name the API stores. The browser gives every file of a
// folder pick a path that starts with the picked folder (`Shoot day/IMG_1.jpg`,
// or `Shoot day/Day 2/IMG_9.jpg` for a file in a subfolder), so the first part
// of any file's path is the folder's name. Returns null when the browser gave no
// path, in which case the pictures are left unsorted.
export function folderNameOfPickedFolder(pickedFiles: File[]): string | null {
  const firstRelativePath = pickedFiles.find((pickedFile) => pickedFile.webkitRelativePath !== "")?.webkitRelativePath
  if (firstRelativePath === undefined) {
    return null
  }
  const folderName = firstRelativePath.split("/")[0].trim().slice(0, MAX_FOLDER_NAME_LENGTH).trim()
  return folderName === "" ? null : folderName
}

// The board folder with the given name, ignoring case, or undefined. Choosing
// the same disk folder again fills the folder it made the first time, so a
// folder re-imported after some pictures changed lands where the old ones are.
export function findFolderNamed(
  folders: PlanReferenceFolder[],
  folderName: string,
): PlanReferenceFolder | undefined {
  const wantedName = normalizeNameForComparison(folderName)
  return folders.find((folder) => normalizeNameForComparison(folder.folder_name) === wantedName)
}
