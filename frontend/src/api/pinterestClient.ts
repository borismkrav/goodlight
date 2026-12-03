import { apiClient } from "./apiClient.ts"
import { apiErrorWithReadableDetail } from "./blobErrorDetail.ts"
import type { PinterestPin, PinterestPinPage } from "./pinterestTypes.ts"
import type { PlanReference } from "./planReferenceTypes.ts"

// One function per Pinterest route. The Pinterest panel and the Moodboard tab
// call these and never touch Axios.

// Reads one batch of a search. `offset` is how many pins the panel already shows:
// 0 starts a new search, and a larger number asks for the pins after those, which
// the server continues from where it stopped.
export async function searchPinterestPins(
  query: string,
  offset: number,
  pinCount: number,
  signal?: AbortSignal,
): Promise<PinterestPinPage> {
  const response = await apiClient.get<PinterestPinPage>("/pinterest/pins", {
    params: { query, offset, pin_count: pinCount },
    signal,
  })
  return response.data
}

// Asks the server to download the pin's picture and store it on the plan's mood
// board, in a folder or among the unsorted pictures (`planReferenceFolderId` is
// null). The server does the download because the browser cannot read the bytes
// of a picture on another site. The pin's description becomes the caption and
// its page is kept as the reference's `source_url`.
export async function savePinterestPin(
  planId: string,
  pin: PinterestPin,
  planReferenceFolderId: string | null,
): Promise<PlanReference> {
  const response = await apiClient.post<PlanReference>(`/plans/${planId}/references/pinterest`, {
    image_url: pin.image_url,
    pin_url: pin.pin_url,
    alt_text: pin.alt_text,
    plan_reference_folder_id: planReferenceFolderId,
  })
  return response.data
}

// Downloads a pin's full-size picture from the server as a file the browser can
// save. The server fetches it because the browser cannot read the bytes of a picture
// on Pinterest's host, and the file keeps the format Pinterest served.
export async function downloadPinterestPinImage(pin: PinterestPin): Promise<Blob> {
  try {
    const response = await apiClient.get<Blob>("/pinterest/image", {
      params: { image_url: pin.image_url },
      responseType: "blob",
    })
    return response.data
  } catch (error: unknown) {
    throw await apiErrorWithReadableDetail(error)
  }
}
