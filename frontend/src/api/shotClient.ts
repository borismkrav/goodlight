import { apiClient } from "./apiClient.ts"
import type { PinterestPin } from "./pinterestTypes.ts"
import type {
  NewShot,
  NewShotLocation,
  NewShotSetup,
  Shot,
  ShotArrangement,
  ShotCaptureStatus,
  ShotList,
  ShotLocation,
  ShotLocationUpdate,
  ShotSetup,
  ShotSetupUpdate,
  ShotStatus,
  ShotUpdate,
} from "./shotTypes.ts"

// One function per shot route. The Shots tab calls these and never touches
// Axios. The list leaves out removed shots. A shot's picture is not fetched
// here: a card loads `reference_image_url` in an `<img>` tag.

export async function loadShotList(planId: string, signal?: AbortSignal): Promise<ShotList> {
  const response = await apiClient.get<ShotList>(`/plans/${planId}/shots`, { signal })
  return response.data
}

export async function addShot(planId: string, newShot: NewShot): Promise<Shot> {
  const response = await apiClient.post<Shot>(`/plans/${planId}/shots`, newShot)
  return response.data
}

export async function updateShot(planId: string, shotId: string, shotUpdate: ShotUpdate): Promise<Shot> {
  const response = await apiClient.patch<Shot>(`/plans/${planId}/shots/${shotId}`, shotUpdate)
  return response.data
}

// Copy an accepted shot, with its picture, to the place right below it in the
// same setup. Returns the copy.
export async function duplicateShot(planId: string, shotId: string): Promise<Shot> {
  const response = await apiClient.post<Shot>(`/plans/${planId}/shots/${shotId}/duplicate`)
  return response.data
}

// Accept a suggested shot, or remove one from the list.
export async function setShotStatus(planId: string, shotId: string, shotStatus: ShotStatus): Promise<Shot> {
  const response = await apiClient.post<Shot>(`/plans/${planId}/shots/${shotId}/status`, {
    shot_status: shotStatus,
  })
  return response.data
}

// Set how far a shot has got on the shoot day.
export async function setShotCaptureStatus(
  planId: string,
  shotId: string,
  captureStatus: ShotCaptureStatus,
): Promise<Shot> {
  const response = await apiClient.post<Shot>(`/plans/${planId}/shots/${shotId}/capture-status`, {
    capture_status: captureStatus,
  })
  return response.data
}

export async function addShotLocation(planId: string, newShotLocation: NewShotLocation): Promise<ShotLocation> {
  const response = await apiClient.post<ShotLocation>(`/plans/${planId}/shots/locations`, newShotLocation)
  return response.data
}

export async function updateShotLocation(
  planId: string,
  shotLocationId: string,
  shotLocationUpdate: ShotLocationUpdate,
): Promise<ShotLocation> {
  const response = await apiClient.patch<ShotLocation>(
    `/plans/${planId}/shots/locations/${shotLocationId}`,
    shotLocationUpdate,
  )
  return response.data
}

// Deletes the location. Its setups stay on the list as setups with no location.
export async function deleteShotLocation(planId: string, shotLocationId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/shots/locations/${shotLocationId}`)
}

export async function addShotSetup(planId: string, newShotSetup: NewShotSetup): Promise<ShotSetup> {
  const response = await apiClient.post<ShotSetup>(`/plans/${planId}/shots/setups`, newShotSetup)
  return response.data
}

export async function updateShotSetup(
  planId: string,
  shotSetupId: string,
  shotSetupUpdate: ShotSetupUpdate,
): Promise<ShotSetup> {
  const response = await apiClient.patch<ShotSetup>(`/plans/${planId}/shots/setups/${shotSetupId}`, shotSetupUpdate)
  return response.data
}

// Copy a setup and its accepted shots to the place right below it, under the
// same location. Returns the copied setup.
export async function duplicateShotSetup(planId: string, shotSetupId: string): Promise<ShotSetup> {
  const response = await apiClient.post<ShotSetup>(`/plans/${planId}/shots/setups/${shotSetupId}/duplicate`)
  return response.data
}

// Deletes the setup. Its shots stay on the list as shots with no setup.
export async function deleteShotSetup(planId: string, shotSetupId: string): Promise<void> {
  await apiClient.delete(`/plans/${planId}/shots/setups/${shotSetupId}`)
}

// Saves the order of the setups and which setup each shot is in. Returns the
// list in the new order.
export async function arrangeShots(planId: string, shotArrangement: ShotArrangement): Promise<ShotList> {
  const response = await apiClient.put<ShotList>(`/plans/${planId}/shots/arrangement`, shotArrangement)
  return response.data
}

// Sends the picked file as `multipart/form-data` in the field `image`. `putForm`
// sets that content type, which replaces the shared JSON one; with the JSON type
// Axios would turn the file into JSON text. A second upload replaces the first.
export async function uploadShotReferenceImage(planId: string, shotId: string, imageFile: File): Promise<Shot> {
  const response = await apiClient.putForm<Shot>(`/plans/${planId}/shots/${shotId}/reference-image`, {
    image: imageFile,
  })
  return response.data
}

// Asks the server to download a Pinterest pin's picture and set it as the shot's
// reference picture, like an upload. The server does the download because the
// browser cannot read the bytes of a picture on another site. Nothing is added to
// the mood board.
export async function setShotReferenceImageFromPin(planId: string, shotId: string, pin: PinterestPin): Promise<Shot> {
  const response = await apiClient.put<Shot>(`/plans/${planId}/shots/${shotId}/reference-image/pinterest`, {
    image_url: pin.image_url,
  })
  return response.data
}

// Reads a shot's current picture into a file, so it can be uploaded again after
// something replaces it (the Undo of a pin dropped on the shot). It uses `fetch`
// and not Axios because `reference_image_url` already starts with `/api`, which
// Axios's `baseURL` would add a second time. The API stores every shot picture
// as a JPEG, so the file is named and typed as one.
export async function downloadShotReferenceImageFile(shot: Shot): Promise<File> {
  if (shot.reference_image_url === null) {
    throw new Error("The shot has no picture to load.")
  }
  const response = await fetch(shot.reference_image_url)
  if (!response.ok) {
    throw new Error("The shot's picture could not be loaded.")
  }
  const imageBlob = await response.blob()
  return new File([imageBlob], `${shot.shot_id}.jpg`, { type: "image/jpeg" })
}

export async function removeShotReferenceImage(planId: string, shotId: string): Promise<Shot> {
  const response = await apiClient.delete<Shot>(`/plans/${planId}/shots/${shotId}/reference-image`)
  return response.data
}
