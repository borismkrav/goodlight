import type { Shot, ShotArrangement, ShotList, ShotLocation, ShotSetup } from "../api/shotTypes.ts"

// The pure rules of how the Shots tab arranges a `ShotList` on screen. The
// headings, the cards, and the drag code all read them from here, so the letter
// of a setup and the number of a shot are the same everywhere.
//
// Nothing here is stored. The API returns the locations, the setups, and the
// shots in display order, and the letters and numbers are worked out from that
// order each time the list is drawn. That is why dragging a shot changes its
// number and never its `shot_id`.

// The letter of the setup at a place in the list, counted from 0: A, B, ... Z,
// then AA, AB, ... so a plan with more than 26 setups still has distinct labels.
export function letterForSetupPosition(setupPosition: number): string {
  let letters = ""
  let remainingPosition = setupPosition
  do {
    letters = String.fromCharCode(65 + (remainingPosition % 26)) + letters
    remainingPosition = Math.floor(remainingPosition / 26) - 1
  } while (remainingPosition >= 0)
  return letters
}

// The text a shot's number is drawn as: "01", "02", ... "10", ... "100".
export function formatShotNumber(shotNumber: number): string {
  return String(shotNumber).padStart(2, "0")
}

// The shots of one setup that are on the list, in order. `setup` is null for
// the shots that are not in a setup.
export type SetupGroup = {
  setup: ShotSetup | null
  setupLetter: string | null
  shots: Shot[]
}

// The setups of one location, in order. `shotLocationId` and `locationName` are
// null for the setups that have no location, which come last. A location is
// numbered by its place in the list: the first is `Location 01`. The setups with
// no location have no number. A location with no setup has an empty
// `setupGroups`.
export type LocationRun = {
  shotLocationId: string | null
  locationName: string | null
  locationNumber: number | null
  setupGroups: SetupGroup[]
}

export type ShotListLayout = {
  // True when the plan has at least one location. Then every run gets a
  // heading, so a setup with no location is not shown under the previous one.
  showsLocationHeadings: boolean
  locationRuns: LocationRun[]
  // The accepted shots that are not in any setup, in order.
  unassignedShots: Shot[]
  // The number of each accepted shot, counted from 1 through the whole list.
  shotNumberById: Map<string, number>
}

// Works out the groups the tab draws from the list the API returned. Only
// accepted shots are on the list: a suggestion waits in its own section, and it
// has no number until the person accepts it. The API sends the setups location
// by location, so the letter of a setup is its place in `shotList.setups`.
export function buildShotListLayout(shotList: ShotList): ShotListLayout {
  const acceptedShots = shotList.shots.filter((shot) => shot.shot_status === "accepted")

  // The numbers follow the display order the API sent: setup by setup, with the
  // unassigned shots last.
  const shotNumberById = new Map<string, number>()
  acceptedShots.forEach((shot, shotIndex) => {
    shotNumberById.set(shot.shot_id, shotIndex + 1)
  })

  const setupGroups: SetupGroup[] = shotList.setups.map((setup, setupPosition) => ({
    setup,
    setupLetter: letterForSetupPosition(setupPosition),
    shots: acceptedShots.filter((shot) => shot.shot_setup_id === setup.shot_setup_id),
  }))

  const locationRuns: LocationRun[] = shotList.locations.map((location, locationPosition) => ({
    shotLocationId: location.shot_location_id,
    locationName: location.location_name,
    locationNumber: locationPosition + 1,
    setupGroups: setupGroups.filter((setupGroup) => setupGroup.setup?.shot_location_id === location.shot_location_id),
  }))
  const setupGroupsWithoutLocation = setupGroups.filter((setupGroup) => setupGroup.setup?.shot_location_id === null)
  if (setupGroupsWithoutLocation.length > 0) {
    locationRuns.push({
      shotLocationId: null,
      locationName: null,
      locationNumber: null,
      setupGroups: setupGroupsWithoutLocation,
    })
  }

  return {
    showsLocationHeadings: shotList.locations.length > 0,
    locationRuns,
    unassignedShots: acceptedShots.filter((shot) => shot.shot_setup_id === null),
    shotNumberById,
  }
}

// The shots of one group (a setup, or no setup when the id is null) in the order
// the list holds them, suggestions included, because the API needs every shot.
function shotsOfGroup(shotList: ShotList, shotSetupId: string | null): Shot[] {
  return shotList.shots.filter((shot) => shot.shot_setup_id === shotSetupId)
}

// The ids of the locations in order, then null for the setups with no location,
// so a loop over it visits every setup group once.
function locationIdsInOrder(locations: ShotLocation[]): (string | null)[] {
  return [...locations.map((location) => location.shot_location_id), null]
}

// The setups of one location in the order the list holds them, or the setups
// with no location when the id is null.
export function setupsOfLocation(shotList: ShotList, shotLocationId: string | null): ShotSetup[] {
  return shotList.setups.filter((setup) => setup.shot_location_id === shotLocationId)
}

// Builds what a drag sends: the locations in order, for each location (and for
// the setups with no location) the setup ids in order, and for each setup and
// for the shots with no setup, the shot ids in order. It names every location,
// setup, and shot on the list, which is what the API checks before it saves.
export function buildShotArrangement(shotList: ShotList): ShotArrangement {
  const locationIds = locationIdsInOrder(shotList.locations)
  const locationGroups = locationIds.map((locationId) => ({
    shot_location_id: locationId,
    setup_ids: setupsOfLocation(shotList, locationId).map((setup) => setup.shot_setup_id),
  }))
  const setupGroups = shotList.setups.map((setup) => ({
    shot_setup_id: setup.shot_setup_id,
    shot_ids: shotsOfGroup(shotList, setup.shot_setup_id).map((shot) => shot.shot_id),
  }))
  return {
    location_groups: locationGroups,
    shot_groups: [
      ...setupGroups,
      { shot_setup_id: null, shot_ids: shotsOfGroup(shotList, null).map((shot) => shot.shot_id) },
    ],
  }
}

// Puts the shots in display order again after a change: setup by setup, in the
// order of `setups`, with the shots that have no setup last, and each group
// numbered from 1 so `sequence` matches what the API will store.
export function arrangeShotsInDisplayOrder(setups: ShotSetup[], shotsInAnyOrder: Shot[]): Shot[] {
  const groupIds: (string | null)[] = [...setups.map((setup) => setup.shot_setup_id), null]
  return groupIds.flatMap((groupId) =>
    shotsInAnyOrder
      .filter((shot) => shot.shot_setup_id === groupId)
      .sort((firstShot, secondShot) => firstShot.sequence - secondShot.sequence)
      .map((shot, shotIndex) => ({ ...shot, sequence: shotIndex + 1 })),
  )
}

// The accepted shots of one group (a setup, or no setup when the id is null), in
// order. These are the cards the person sees and drags in the group.
export function acceptedShotsOfGroup(shotList: ShotList, shotSetupId: string | null): Shot[] {
  return shotsOfGroup(shotList, shotSetupId).filter((shot) => shot.shot_status === "accepted")
}

// Puts a shot at a place in a group and returns the whole list in display order.
// `targetIndex` counts the group's accepted shots as the person sees them, after
// the moved shot is taken out of wherever it was. It works for a move inside a
// setup, a move into another setup, and a move out of every setup (`targetSetupId`
// null). Suggestions are never dragged, so they stay at the end of the group they
// are in. Each group is numbered from 1 again, to match what the API will store.
export function moveShotToPosition(
  shotList: ShotList,
  shotId: string,
  targetSetupId: string | null,
  targetIndex: number,
): ShotList {
  const movedShot = shotList.shots.find((shot) => shot.shot_id === shotId)
  if (movedShot === undefined) {
    return shotList
  }
  const shotsLeftBehind = shotList.shots.filter((shot) => shot.shot_id !== shotId)
  const groupIds: (string | null)[] = [...shotList.setups.map((setup) => setup.shot_setup_id), null]
  const arrangedShots = groupIds.flatMap((groupId) => {
    const groupShots = shotsLeftBehind.filter((shot) => shot.shot_setup_id === groupId)
    const acceptedGroupShots = groupShots.filter((shot) => shot.shot_status === "accepted")
    const otherGroupShots = groupShots.filter((shot) => shot.shot_status !== "accepted")
    if (groupId === targetSetupId) {
      const insertIndex = Math.max(0, Math.min(targetIndex, acceptedGroupShots.length))
      acceptedGroupShots.splice(insertIndex, 0, { ...movedShot, shot_setup_id: targetSetupId })
    }
    return [...acceptedGroupShots, ...otherGroupShots].map((shot, shotIndex) => ({ ...shot, sequence: shotIndex + 1 }))
  })
  return { locations: shotList.locations, setups: shotList.setups, shots: arrangedShots }
}

// Puts the setups in display order again after a change: location by location,
// in the order of `locations`, with the setups that have no location last. A
// setup keeps its place among the other setups of its location, and each
// location's setups are numbered from 1 so `sequence` matches what the API will
// store.
function arrangeSetupsInDisplayOrder(locations: ShotLocation[], setupsInAnyOrder: ShotSetup[]): ShotSetup[] {
  const locationIds = locationIdsInOrder(locations)
  return locationIds.flatMap((locationId) =>
    setupsInAnyOrder
      .filter((setup) => setup.shot_location_id === locationId)
      .map((setup, setupIndex) => ({ ...setup, sequence: setupIndex + 1 })),
  )
}

// Puts a setup at a place under a location, with its shots going along, and
// returns the whole list in display order. `targetIndex` counts the location's
// setups after the moved setup is taken out of wherever it was. It works for a
// move inside a location, a move into another location, and a move out of every
// location (`targetLocationId` null). The setups of each location are numbered
// from 1 again, so the letters (A, B, ...) follow the new order.
export function moveSetupToPosition(
  shotList: ShotList,
  shotSetupId: string,
  targetLocationId: string | null,
  targetIndex: number,
): ShotList {
  const movedSetup = shotList.setups.find((setup) => setup.shot_setup_id === shotSetupId)
  if (movedSetup === undefined) {
    return shotList
  }
  const setupsLeftBehind = shotList.setups.filter((setup) => setup.shot_setup_id !== shotSetupId)
  const locationIds = locationIdsInOrder(shotList.locations)
  const arrangedSetups = locationIds.flatMap((locationId) => {
    const locationSetups = setupsLeftBehind.filter((setup) => setup.shot_location_id === locationId)
    if (locationId === targetLocationId) {
      const insertIndex = Math.max(0, Math.min(targetIndex, locationSetups.length))
      locationSetups.splice(insertIndex, 0, { ...movedSetup, shot_location_id: targetLocationId })
    }
    return locationSetups.map((setup, setupIndex) => ({ ...setup, sequence: setupIndex + 1 }))
  })
  return {
    locations: shotList.locations,
    setups: arrangedSetups,
    shots: arrangeShotsInDisplayOrder(arrangedSetups, shotList.shots),
  }
}

// Puts a location at a place in the list of locations, with its setups and their
// shots going along, and returns the whole list in display order. The locations
// are numbered from 1 again, so "Location 01", "Location 02", ... follow the
// new order.
export function moveLocationToPosition(shotList: ShotList, shotLocationId: string, targetIndex: number): ShotList {
  const movedLocation = shotList.locations.find((location) => location.shot_location_id === shotLocationId)
  if (movedLocation === undefined) {
    return shotList
  }
  const locationsLeftBehind = shotList.locations.filter((location) => location.shot_location_id !== shotLocationId)
  const insertIndex = Math.max(0, Math.min(targetIndex, locationsLeftBehind.length))
  locationsLeftBehind.splice(insertIndex, 0, movedLocation)
  const renumberedLocations = locationsLeftBehind.map((location, locationIndex) => ({
    ...location,
    sequence: locationIndex + 1,
  }))
  const arrangedSetups = arrangeSetupsInDisplayOrder(renumberedLocations, shotList.setups)
  return {
    locations: renumberedLocations,
    setups: arrangedSetups,
    shots: arrangeShotsInDisplayOrder(arrangedSetups, shotList.shots),
  }
}

// True when the two lists would be saved differently: the locations or the
// setups are in another order, a setup is under another location, or a shot is in
// another setup or another place. A drag that ends where
// it began changes nothing, so the tab sends no request for it.
export function isArrangementDifferent(firstShotList: ShotList, secondShotList: ShotList): boolean {
  return (
    JSON.stringify(buildShotArrangement(firstShotList)) !== JSON.stringify(buildShotArrangement(secondShotList))
  )
}
