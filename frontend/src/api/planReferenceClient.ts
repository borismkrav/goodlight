import { apiClient } from "./apiClient.ts"
import type {
  PlanReference,
  PlanReferenceFolder,
  ReferenceArrangement,
} from "./planReferenceTypes.ts"

// One function per plan reference route. The Moodboard tab calls these and never
// touches Axios. Pictures are not fetched here: a tile loads `image_url` in an
// `<img>` tag.

export async function listPlanReferences(planId: string, signal?: AbortSignal): Promise<PlanReference[]> {
  const response = await apiClient.get<PlanReference[]>(`/plans/${planId}/references`, { signal })
  return response.data
}

export async function listReferenceFolders(planId: string, signal?: AbortSignal): Promise<PlanReferenceFolder[]> {
  const response = await apiClient.get<PlanReferenceFolder[]>(`/plans/${planId}/references/folders`, { signal })
  return response.data
}

// Turns Axios's progress event into the fraction from 0 to 1 that the upload
// tiles show. A browser that does not know the total size reports nothing.
function toFractionUploaded(onUploadProgress: ((fractionUploaded: number) => void) | undefined) {
  return (progressEvent: { loaded: number; total?: number }) => {
    if (onUploadProgress !== undefined && progressEvent.total !== undefined && progressEvent.total > 0) {
      onUploadProgress(progressEvent.loaded / progressEvent.total)
    }
  }
}

// Sends the picked file as `multipart/form-data` in the field `image`. The
// route also takes a `caption` field, which this call leaves out: a caption is
// added after the upload, on the tile. A picture dropped on a folder also sends
// the field `plan_reference_folder_id`, so the server files it in that folder;
// with no folder the field is left out and the picture is unsorted. `postForm`
// sets that content type, which replaces the shared JSON one; with the JSON type
// Axios would turn the file into JSON text. `onUploadProgress` receives the
// fraction sent so far, from 0 to 1.
export async function uploadReference(
  planId: string,
  imageFile: File,
  planReferenceFolderId: string | null,
  onUploadProgress?: (fractionUploaded: number) => void,
): Promise<PlanReference> {
  const formFields: Record<string, File | string> = { image: imageFile }
  if (planReferenceFolderId !== null) {
    formFields.plan_reference_folder_id = planReferenceFolderId
  }
  const response = await apiClient.postForm<PlanReference>(
    `/plans/${planId}/references/upload`,
    formFields,
    { onUploadProgress: toFractionUploaded(onUploadProgress) },
  )
  return response.data
}

// Swaps the picture of a reference for the picked file. The route keeps the
// caption, tags, folder, and place, and the reference it returns has a new
// `image_url`, so a tile shows the new picture and not the one the browser
// cached. The file goes in the `image` field, like a first upload.
export async function replaceReferenceImage(
  planId: string,
  planReferenceId: string,
  imageFile: File,
  onUploadProgress?: (fractionUploaded: number) => void,
): Promise<PlanReference> {
  const response = await apiClient.putForm<PlanReference>(
    `/plans/${planId}/references/${planReferenceId}/image`,
    { image: imageFile },
    { onUploadProgress: toFractionUploaded(onUploadProgress) },
  )
  return response.data
}

export async function updateReferenceCaption(
  planId: string,
  planReferenceId: string,
  caption: string,
): Promise<PlanReference> {
  const response = await apiClient.patch<PlanReference>(`/plans/${planId}/references/${planReferenceId}`, { caption })
  return response.data
}

// Replaces the tags of one picture. The API cleans them (lowercase, no
// leading `#`, no repeats) and returns the picture with the cleaned tags.
export async function updateReferenceTags(
  planId: string,
  planReferenceId: string,
  tags: string[],
): Promise<PlanReference> {
  const response = await apiClient.put<PlanReference>(`/plans/${planId}/references/${planReferenceId}/tags`, { tags })
  return response.data
}

export async function deleteReference(planId: string, planReferenceId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/references/${planReferenceId}`)
}

export async function createReferenceFolder(planId: string, folderName: string): Promise<PlanReferenceFolder> {
  const response = await apiClient.post<PlanReferenceFolder>(`/plans/${planId}/references/folders`, {
    folder_name: folderName,
  })
  return response.data
}

export async function renameReferenceFolder(
  planId: string,
  planReferenceFolderId: string,
  folderName: string,
): Promise<PlanReferenceFolder> {
  const response = await apiClient.patch<PlanReferenceFolder>(
    `/plans/${planId}/references/folders/${planReferenceFolderId}`,
    { folder_name: folderName },
  )
  return response.data
}

// Deletes a folder. Its pictures are not deleted: the API files them under
// the unsorted pictures.
export async function deleteReferenceFolder(planId: string, planReferenceFolderId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/references/folders/${planReferenceFolderId}`)
}

// Saves a drag: the order of the folders, and the folder and place of every
// picture. It names the whole board, and the API refuses it when the board
// changed elsewhere in the meantime.
export async function arrangeReferenceBoard(
  planId: string,
  referenceArrangement: ReferenceArrangement,
): Promise<PlanReference[]> {
  const response = await apiClient.put<PlanReference[]>(`/plans/${planId}/references/arrangement`, referenceArrangement)
  return response.data
}

// Downloads a mood board picture as a `File`, so it can go through an upload
// route that expects one, such as a shot's reference image. The picture is read
// from `image_url`, the same address a tile's `<img>` loads, so the browser's
// cache usually answers. It uses `fetch` and not Axios because `image_url`
// already starts with `/api`, which Axios's `baseURL` would add a second time.
// The API stores every mood board picture as a JPEG, so the file is named
// and typed as one.
export async function downloadReferenceImageFile(planReference: PlanReference): Promise<File> {
  const response = await fetch(planReference.image_url)
  if (!response.ok) {
    throw new Error("The mood board picture could not be loaded.")
  }
  const imageBlob = await response.blob()
  return new File([imageBlob], `${planReference.plan_reference_id}.jpg`, { type: "image/jpeg" })
}
