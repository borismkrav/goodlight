import { useEffect, useRef, useState } from "react"
import { imageFileProblemOf } from "../api/imageUploadLimits.ts"

// One picture on its way to the mood board, shown as a tile in the grid until
// the server confirms it. It is either a new picture or the replacement of one
// already on the board (`replacedReferenceId`). `previewUrl` is a browser-made address of the local
// file, so the tile can show the picture before it is stored; it is null for a
// file that was refused before any upload.
export type PendingReferenceUpload = {
  pendingUploadId: string
  imageFile: File
  // The folder the picture was dropped on, or null for the unsorted pictures.
  planReferenceFolderId: string | null
  // The id of the picture on the board this file replaces, or null for a new
  // picture. A replacement keeps that picture's folder and place, so
  // `planReferenceFolderId` is null for it and not used.
  replacedReferenceId: string | null
  previewUrl: string | null
  // "waiting" files queue behind the one being sent. "failed" stays on screen
  // with its sentence until the person retries or removes it.
  status: "waiting" | "uploading" | "failed"
  fractionUploaded: number
  failureMessage: string | null
  // False for a refused file (not an image, too large, a repeat): sending it
  // again would be refused again, so the tile offers Remove only.
  canRetry: boolean
}

type WaitingUpload = {
  pendingUploadId: string
  imageFile: File
  planReferenceFolderId: string | null
  replacedReferenceId: string | null
}

// The file to send and where it goes: a new picture in a folder (or unsorted),
// or the replacement of the picture `replacedReferenceId`.
type UploadRequest = {
  imageFile: File
  planReferenceFolderId: string | null
  replacedReferenceId: string | null
}

type AddReferenceUpload = (
  imageFile: File,
  planReferenceFolderId: string | null,
  onUploadProgress: (fractionUploaded: number) => void,
) => Promise<string | null>

type ReplaceReferenceUpload = (
  planReferenceId: string,
  imageFile: File,
  onUploadProgress: (fractionUploaded: number) => void,
) => Promise<string | null>

const REPEATED_FILE_MESSAGE = "This picture is already in the list above."

function isSameLocalFile(firstFile: File, secondFile: File): boolean {
  return (
    firstFile.name === secondFile.name &&
    firstFile.size === secondFile.size &&
    firstFile.lastModified === secondFile.lastModified
  )
}

function describeBatchResult(addedCount: number, replacedCount: number, failedCount: number): string {
  const resultSentences: string[] = []
  if (addedCount > 0) {
    resultSentences.push(`${addedCount} ${addedCount === 1 ? "picture" : "pictures"} added to the mood board.`)
  }
  if (replacedCount > 0) {
    resultSentences.push(`${replacedCount} ${replacedCount === 1 ? "picture" : "pictures"} replaced on the mood board.`)
  }
  if (failedCount > 0) {
    resultSentences.push(`${failedCount} could not be uploaded.`)
  }
  return resultSentences.join(" ")
}

// The pictures being added to the mood board, and the steps from a picked file
// to a saved one. `addFiles` takes every file from the picker or a drop,
// checks each one with `imageFileProblemOf`, and sends the good ones to the
// server one after another. `replacePictures` does the same for files that
// swap the picture of a reference already on the board: it sends each file to
// `replaceUpload` and not to `addUpload`, and the same queue keeps the order,
// the progress, and the failures. Deciding which files are new and which are
// replacements is not done here: the caller passes in what it has decided. They go one at a time because the server gives
// each new reference the next place on the board; sent together, the order
// would depend on which request arrived first. One failing file never stops the
// rest, and a saved picture is removed from this list only after `addUpload`
// reports that the server stored it. `statusAnnouncement` is a sentence for a screen reader, set when
// files are refused and when a batch ends.
//
// Closing the tab while pictures are still going up asks the browser to warn
// the person. Leaving the Moodboard tab does not stop the queue: the files
// keep uploading and appear on the board when it is opened again, but a
// failure that happens after leaving is not shown.
export function useReferenceUploadQueue(addUpload: AddReferenceUpload, replaceUpload: ReplaceReferenceUpload) {
  const [pendingUploads, setPendingUploads] = useState<PendingReferenceUpload[]>([])
  const [statusAnnouncement, setStatusAnnouncement] = useState("")
  const waitingUploadsRef = useRef<WaitingUpload[]>([])
  const isSendingRef = useRef(false)
  // Every preview address still alive, so unmounting can free them all.
  const livePreviewUrlsRef = useRef(new Set<string>())

  const hasUnfinishedUploads = pendingUploads.some((pendingUpload) => pendingUpload.status !== "failed")

  // A preview address made with `URL.createObjectURL` keeps the file in memory
  // until it is revoked.
  useEffect(() => {
    const livePreviewUrls = livePreviewUrlsRef.current
    return () => {
      for (const previewUrl of livePreviewUrls) {
        URL.revokeObjectURL(previewUrl)
      }
      livePreviewUrls.clear()
    }
  }, [])

  useEffect(() => {
    if (!hasUnfinishedUploads) {
      return
    }
    function warnBeforeLeavingPage(beforeUnloadEvent: BeforeUnloadEvent) {
      beforeUnloadEvent.preventDefault()
    }
    window.addEventListener("beforeunload", warnBeforeLeavingPage)
    return () => {
      window.removeEventListener("beforeunload", warnBeforeLeavingPage)
    }
  }, [hasUnfinishedUploads])

  function updatePendingUpload(pendingUploadId: string, changes: Partial<PendingReferenceUpload>) {
    setPendingUploads((currentUploads) =>
      currentUploads.map((pendingUpload) =>
        pendingUpload.pendingUploadId === pendingUploadId ? { ...pendingUpload, ...changes } : pendingUpload,
      ),
    )
  }

  function removePendingUpload(pendingUploadId: string) {
    setPendingUploads((currentUploads) => {
      const removedUpload = currentUploads.find((pendingUpload) => pendingUpload.pendingUploadId === pendingUploadId)
      if (removedUpload?.previewUrl) {
        URL.revokeObjectURL(removedUpload.previewUrl)
        livePreviewUrlsRef.current.delete(removedUpload.previewUrl)
      }
      return currentUploads.filter((pendingUpload) => pendingUpload.pendingUploadId !== pendingUploadId)
    })
    waitingUploadsRef.current = waitingUploadsRef.current.filter(
      (waitingUpload) => waitingUpload.pendingUploadId !== pendingUploadId,
    )
  }

  // Sends the waiting files one at a time until none is left. A second call
  // while this one runs returns at once: the running loop picks up the files
  // that were added in the meantime.
  async function sendWaitingUploads() {
    if (isSendingRef.current) {
      return
    }
    isSendingRef.current = true
    let addedCount = 0
    let replacedCount = 0
    let failedCount = 0
    try {
      let nextUpload = waitingUploadsRef.current.shift()
      while (nextUpload !== undefined) {
        const { pendingUploadId, imageFile, planReferenceFolderId, replacedReferenceId } = nextUpload
        updatePendingUpload(pendingUploadId, { status: "uploading", fractionUploaded: 0 })
        function showProgress(fractionUploaded: number) {
          updatePendingUpload(pendingUploadId, { fractionUploaded })
        }
        const failureMessage =
          replacedReferenceId === null
            ? await addUpload(imageFile, planReferenceFolderId, showProgress)
            : await replaceUpload(replacedReferenceId, imageFile, showProgress)
        if (failureMessage === null) {
          if (replacedReferenceId === null) {
            addedCount += 1
          } else {
            replacedCount += 1
          }
          removePendingUpload(pendingUploadId)
        } else {
          failedCount += 1
          updatePendingUpload(pendingUploadId, { status: "failed", failureMessage, canRetry: true })
        }
        nextUpload = waitingUploadsRef.current.shift()
      }
    } finally {
      isSendingRef.current = false
    }
    setStatusAnnouncement(describeBatchResult(addedCount, replacedCount, failedCount))
  }

  function buildPendingUpload(
    { imageFile, planReferenceFolderId, replacedReferenceId }: UploadRequest,
    earlierUploads: PendingReferenceUpload[],
  ): PendingReferenceUpload {
    const pendingUploadId = crypto.randomUUID()
    const isRepeatedFile = earlierUploads.some((earlierUpload) => isSameLocalFile(earlierUpload.imageFile, imageFile))
    const refusalMessage = isRepeatedFile ? REPEATED_FILE_MESSAGE : imageFileProblemOf(imageFile)
    if (refusalMessage !== null) {
      return {
        pendingUploadId,
        imageFile,
        planReferenceFolderId,
        replacedReferenceId,
        previewUrl: null,
        status: "failed",
        fractionUploaded: 0,
        failureMessage: refusalMessage,
        canRetry: false,
      }
    }
    const previewUrl = URL.createObjectURL(imageFile)
    livePreviewUrlsRef.current.add(previewUrl)
    return {
      pendingUploadId,
      imageFile,
      planReferenceFolderId,
      replacedReferenceId,
      previewUrl,
      status: "waiting",
      fractionUploaded: 0,
      failureMessage: null,
      canRetry: true,
    }
  }

  // Puts the requests in the queue, one tile each, and starts sending. A request
  // that is refused before any upload (not an image, too large, a repeat) gets a
  // failed tile at once, and the sentence for each refusal is announced.
  function enqueueUploads(uploadRequests: UploadRequest[]) {
    const newUploads: PendingReferenceUpload[] = []
    for (const uploadRequest of uploadRequests) {
      newUploads.push(buildPendingUpload(uploadRequest, [...pendingUploads, ...newUploads]))
    }
    const refusedUploads = newUploads.filter((newUpload) => newUpload.status === "failed")
    if (refusedUploads.length > 0) {
      setStatusAnnouncement(
        refusedUploads
          .map((refusedUpload) => `${refusedUpload.imageFile.name}: ${refusedUpload.failureMessage}`)
          .join(" "),
      )
    }
    const uploadsToSend = newUploads.filter((newUpload) => newUpload.status === "waiting")
    waitingUploadsRef.current.push(
      ...uploadsToSend.map(({ pendingUploadId, imageFile, planReferenceFolderId, replacedReferenceId }) => ({
        pendingUploadId,
        imageFile,
        planReferenceFolderId,
        replacedReferenceId,
      })),
    )
    setPendingUploads((currentUploads) => [...currentUploads, ...newUploads])
    void sendWaitingUploads()
  }

  // Takes the files from the picker or a drop as new pictures.
  // `planReferenceFolderId` is the folder they go in, or null for the unsorted
  // pictures. An empty list, which is what a cancelled picker gives, changes
  // nothing.
  function addFiles(pickedFiles: File[], planReferenceFolderId: string | null = null) {
    if (pickedFiles.length === 0) {
      return
    }
    enqueueUploads(
      pickedFiles.map((pickedFile) => ({ imageFile: pickedFile, planReferenceFolderId, replacedReferenceId: null })),
    )
  }

  // Takes files that each swap the picture of one reference already on the board.
  // The reference keeps its folder, place, caption, and tags.
  function replacePictures(replacements: { imageFile: File; planReferenceId: string }[]) {
    if (replacements.length === 0) {
      return
    }
    enqueueUploads(
      replacements.map(({ imageFile, planReferenceId }) => ({
        imageFile,
        planReferenceFolderId: null,
        replacedReferenceId: planReferenceId,
      })),
    )
  }

  // Puts a failed upload back at the end of the queue. The files that already
  // saved are not sent again.
  function retryUpload(pendingUploadId: string) {
    const failedUpload = pendingUploads.find((pendingUpload) => pendingUpload.pendingUploadId === pendingUploadId)
    if (failedUpload === undefined || !failedUpload.canRetry) {
      return
    }
    updatePendingUpload(pendingUploadId, { status: "waiting", failureMessage: null, fractionUploaded: 0 })
    waitingUploadsRef.current.push({
      pendingUploadId,
      imageFile: failedUpload.imageFile,
      planReferenceFolderId: failedUpload.planReferenceFolderId,
      replacedReferenceId: failedUpload.replacedReferenceId,
    })
    void sendWaitingUploads()
  }

  return { pendingUploads, statusAnnouncement, addFiles, replacePictures, retryUpload, removePendingUpload }
}
