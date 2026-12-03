import {
  addShot,
  addShotLocation,
  addShotSetup,
  arrangeShots,
  deleteShotLocation,
  deleteShotSetup,
  downloadShotReferenceImageFile,
  duplicateShot,
  duplicateShotSetup,
  loadShotList,
  removeShotReferenceImage,
  setShotCaptureStatus,
  setShotReferenceImageFromPin,
  setShotStatus,
  updateShot,
  updateShotLocation,
  updateShotSetup,
  uploadShotReferenceImage,
} from "../api/shotClient.ts"
import { imageFileProblemOf } from "../api/imageUploadLimits.ts"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import type {
  NewShot,
  NewShotLocation,
  NewShotSetup,
  ShotCaptureStatus,
  ShotList,
  ShotSetup,
  ShotSetupUpdate,
  ShotStatus,
  ShotUpdate,
} from "../api/shotTypes.ts"
import { useShowSnackbar } from "../contexts/snackbarContext.ts"
import { shotListWithCaptureStatus, shotListWithFailedCaptureStatusUndone } from "../shots/shotCaptureChange.ts"
import { buildShotArrangement } from "../shots/shotListLayout.ts"
import { useLoadedPlanContent, usePlanContentChange } from "../planContentChanges.ts"

const LOAD_FAILURE_MESSAGE = "The shot list could not be loaded."

// The shot list of one plan (its locations, setups, and shots), loaded again whenever
// Claude or the page changes it. `shotList` is null while it loads, and `shots`
// is its shots, which the Day tab reads. `loadErrorMessage` is set when the
// list could not be read, and `actionErrorMessage` when an add, edit, move, or
// upload failed.
export function useShots(planId: string) {
  const {
    content: shotList,
    setContent: setShotList,
    loadErrorMessage,
  } = useLoadedPlanContent(planId, "shots", loadShotList, LOAD_FAILURE_MESSAGE)
  const { actionErrorMessage, runChange } = usePlanContentChange(planId, "shots")
  const showSnackbar = useShowSnackbar()

  function createShot(newShot: NewShot): Promise<boolean> {
    return runChange(() => addShot(planId, newShot), "The shot could not be added.")
  }

  function editShot(shotId: string, shotUpdate: ShotUpdate): Promise<boolean> {
    return runChange(() => updateShot(planId, shotId, shotUpdate), "The shot could not be saved.")
  }

  function copyShot(shotId: string): Promise<boolean> {
    return runChange(() => duplicateShot(planId, shotId), "The shot could not be duplicated.")
  }

  function changeShotStatus(shotId: string, shotStatus: ShotStatus): Promise<boolean> {
    return runChange(() => setShotStatus(planId, shotId, shotStatus), "The shot could not be changed.")
  }

  // The status chip answers at once and sends the change after. If the save
  // fails, the shot goes back to the status it had and an error notice says so.
  // Reloading the list is not enough to undo it: with the connection down the
  // reload fails too, and the unsaved tick would stay on screen and in the
  // progress bar. The notice is a snackbar and not the tab's error line, because
  // the shot can be far down a long list, out of sight of that line. A failed
  // tick is not queued for a later retry: the person marks it again when the
  // notice says it is safe, so the screen never claims what the server lacks.
  async function changeCaptureStatus(shotId: string, captureStatus: ShotCaptureStatus): Promise<boolean> {
    const previousStatus = shotList?.shots.find((shot) => shot.shot_id === shotId)?.capture_status
    setShotList((currentShotList) =>
      shotListWithCaptureStatus({ shotList: currentShotList, shotId, captureStatus }),
    )
    const wasSaved = await runChange(
      () => setShotCaptureStatus(planId, shotId, captureStatus),
      "The shot's status could not be changed.",
      (failureMessage) =>
        showSnackbar({ tone: "error", message: `${failureMessage} The shot is back to how it was. Not saved.` }),
    )
    if (!wasSaved && previousStatus !== undefined) {
      setShotList((currentShotList) =>
        shotListWithFailedCaptureStatusUndone({
          shotList: currentShotList,
          shotId,
          attemptedStatus: captureStatus,
          previousStatus,
        }),
      )
    }
    return wasSaved
  }

  function createShotLocation(newShotLocation: NewShotLocation): Promise<boolean> {
    return runChange(() => addShotLocation(planId, newShotLocation), "The location could not be added.")
  }

  function renameShotLocation(shotLocationId: string, locationName: string): Promise<boolean> {
    return runChange(
      () => updateShotLocation(planId, shotLocationId, { location_name: locationName }),
      "The location could not be renamed.",
    )
  }

  // The location's setups stay on the list, with no location.
  function removeShotLocation(shotLocationId: string): Promise<boolean> {
    return runChange(() => deleteShotLocation(planId, shotLocationId), "The location could not be deleted.")
  }

  // Resolves to the new setup, or null when it could not be added. The Add shot
  // form needs the new setup's id to put the shot in it.
  async function createShotSetup(newShotSetup: NewShotSetup): Promise<ShotSetup | null> {
    let createdShotSetup: ShotSetup | null = null
    await runChange(async () => {
      createdShotSetup = await addShotSetup(planId, newShotSetup)
    }, "The setup could not be added.")
    return createdShotSetup
  }

  function editShotSetup(shotSetupId: string, shotSetupUpdate: ShotSetupUpdate): Promise<boolean> {
    return runChange(() => updateShotSetup(planId, shotSetupId, shotSetupUpdate), "The setup could not be saved.")
  }

  // The copy has the same name and location as the setup and a copy of each of
  // its accepted shots.
  function copyShotSetup(shotSetupId: string): Promise<boolean> {
    return runChange(() => duplicateShotSetup(planId, shotSetupId), "The setup could not be duplicated.")
  }

  function removeShotSetup(shotSetupId: string): Promise<boolean> {
    return runChange(() => deleteShotSetup(planId, shotSetupId), "The setup could not be deleted.")
  }

  // Shows the new arrangement at once, so the numbers and letters change under
  // the person's hand, and sends it after. `arrangedShotList` is the whole list
  // as it should look. If the API refuses it (the list changed in another tab),
  // `runChange` loads the list again and the old order comes back.
  function arrangeShotList(arrangedShotList: ShotList): Promise<boolean> {
    setShotList(arrangedShotList)
    return runChange(
      () => arrangeShots(planId, buildShotArrangement(arrangedShotList)),
      "The shots could not be moved.",
    )
  }

  // Checks the file before sending it, so the person hears about a wrong type
  // or a file over 25 MB before the upload starts. The check throws inside
  // `runChange`, so its sentence is shown like any other failure.
  function uploadReferenceImage(shotId: string, imageFile: File): Promise<boolean> {
    return runChange(async () => {
      const fileProblem = imageFileProblemOf(imageFile)
      if (fileProblem !== null) {
        throw new Error(fileProblem)
      }
      await uploadShotReferenceImage(planId, shotId, imageFile)
    }, "The picture could not be uploaded.")
  }

  // Sets a Pinterest pin dragged from the Pinterest panel as the shot's picture.
  // The server downloads the picture and checks its size and type, so there is
  // no file to check here.
  //
  // The drop replaces the shot's picture with one the person cannot see before
  // it lands, so a notice confirms it and carries Undo. The old picture is read
  // into a file before the pin is sent, because after the replacement the
  // server no longer has it. Undo uploads that file again, or removes the new
  // picture when the shot had none. If the old picture cannot be read, the
  // notice has no Undo, since Undo could not bring it back.
  async function setReferenceImageFromPin(shotId: string, pin: PinterestPin): Promise<boolean> {
    const shot = shotList?.shots.find((candidateShot) => candidateShot.shot_id === shotId)
    const hadPicture = shot?.reference_image_url != null
    let previousImageFile: File | null = null
    if (shot !== undefined && hadPicture) {
      previousImageFile = await downloadShotReferenceImageFile(shot).catch(() => null)
    }
    const wasSet = await runChange(
      () => setShotReferenceImageFromPin(planId, shotId, pin),
      "The picture could not be set from Pinterest.",
    )
    if (!wasSet || shot === undefined) {
      return wasSet
    }
    const canUndo = !hadPicture || previousImageFile !== null
    async function undoPinPicture() {
      const wasUndone = await runChange(
        () =>
          previousImageFile === null
            ? removeShotReferenceImage(planId, shotId)
            : uploadShotReferenceImage(planId, shotId, previousImageFile),
        "The picture could not be put back.",
        (failureMessage) => showSnackbar({ tone: "error", message: failureMessage }),
      )
      if (wasUndone) {
        showSnackbar({ tone: "success", message: `The picture of ${shot?.title} is back to how it was.` })
      }
    }
    showSnackbar({
      tone: "success",
      message: `Picture set on ${shot.title}.`,
      action: canUndo ? { label: "Undo", onClick: () => void undoPinPicture() } : undefined,
    })
    return true
  }

  function removeReferenceImage(shotId: string): Promise<boolean> {
    return runChange(() => removeShotReferenceImage(planId, shotId), "The picture could not be removed.")
  }

  return {
    shotList,
    shots: shotList === null ? null : shotList.shots,
    loadErrorMessage,
    actionErrorMessage,
    createShot,
    editShot,
    copyShot,
    changeShotStatus,
    changeCaptureStatus,
    createShotLocation,
    renameShotLocation,
    removeShotLocation,
    createShotSetup,
    editShotSetup,
    copyShotSetup,
    removeShotSetup,
    arrangeShotList,
    uploadReferenceImage,
    setReferenceImageFromPin,
    removeReferenceImage,
  }
}

// The number the Shots tab's chip shows: the shots on the list, not the
// suggestions still waiting for an answer. Null while it loads, so the chip is
// not drawn with a wrong number.
export function useAcceptedShotCount(planId: string): number | null {
  const { content: shotList } = useLoadedPlanContent(planId, "shots", loadShotList, LOAD_FAILURE_MESSAGE)
  if (shotList === null) {
    return null
  }
  return shotList.shots.filter((shot) => shot.shot_status === "accepted").length
}
