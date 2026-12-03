import type { ShotCaptureStatus, ShotList } from "../api/shotTypes.ts"

// The shot list with one shot's capture status replaced, and every other shot
// left as it was. A null list stays null, because a tab that has not loaded
// has nothing to change.
export function shotListWithCaptureStatus({
  shotList,
  shotId,
  captureStatus,
}: {
  shotList: ShotList | null
  shotId: string
  captureStatus: ShotCaptureStatus
}): ShotList | null {
  if (shotList === null) {
    return shotList
  }
  return {
    ...shotList,
    shots: shotList.shots.map((shot) => (shot.shot_id === shotId ? { ...shot, capture_status: captureStatus } : shot)),
  }
}

// Puts a shot back to the status it had before a change that did not reach the
// server. It does so only while the shot still shows the status that was tried:
// if the person has since picked a different status, that newer pick is theirs
// and is left alone. Without this undo a mark that was never saved would stay on
// screen and in the progress bar, and only a page reload would show the truth.
export function shotListWithFailedCaptureStatusUndone({
  shotList,
  shotId,
  attemptedStatus,
  previousStatus,
}: {
  shotList: ShotList | null
  shotId: string
  attemptedStatus: ShotCaptureStatus
  previousStatus: ShotCaptureStatus
}): ShotList | null {
  const shot = shotList?.shots.find((candidateShot) => candidateShot.shot_id === shotId)
  if (shot === undefined || shot.capture_status !== attemptedStatus) {
    return shotList
  }
  return shotListWithCaptureStatus({ shotList, shotId, captureStatus: previousStatus })
}
