import {
  formatLocationWithFullAddress,
  formatPlaceArea,
  formatShootWindowLabel,
  splitAddressIntoLines,
  splitNameAndAddress,
} from "../../api/shootScheduleLabel.ts"
import type { Plan, ShootSchedule } from "../../api/types.ts"
import { isPlanGreyedOut } from "./planStatusLabels.ts"

// The text of the shoot's place: the name on its own line, and the lines of its
// address under it, such as "701 South Miami Avenue", "Miami, Florida". The list
// is empty when the place has no address to show.
export type ShootPlaceLines = {
  name: string
  addressLines: string[]
}

// The shoot window as one label, such as "06:40 – 09:00" or "00:02 (next day) –
// 00:32 (next day)", or just the start when the schedule has no end. Null while
// the schedule has no start time.
export function timeWindowLabelOf(plan: Plan): string | null {
  const shootSchedule = plan.shoot_schedule
  return shootSchedule === null ? null : formatShootWindowLabel(shootSchedule)
}

// The approved location as two lines. A place with a known address shows its
// name, then its address on the next line, such as "Vizcaya Museum" and "3251
// South Miami Avenue, Miami, Florida". A place without one shows its name, then
// its neighborhood and borough, such as "Pier 1" and "Dumbo, Brooklyn". Null
// before a location is approved.
function approvedPlaceLinesOf(plan: Plan): ShootPlaceLines | null {
  if (plan.location_approved_at === null || plan.shoot_location === null) {
    return null
  }
  const locationName = plan.shoot_location.location_name
  if (plan.shoot_location.formatted_address !== null) {
    const { placeName, addressWithoutName } = splitNameAndAddress(locationName, plan.shoot_location.formatted_address)
    return { name: placeName, addressLines: splitAddressIntoLines(addressWithoutName) }
  }
  const placeArea = formatPlaceArea(plan.shoot_location, locationName)
  return { name: locationName, addressLines: placeArea === null ? [] : [placeArea] }
}

const PLACE_NOT_FOUND_LINE = "Not found. Use Set location to pick it."

// The place of a schedule whose location is not approved yet. A landmark with a
// known address shows its name, then its address. Any other place stays one line
// listing every level the schedule has, such as "Dumbo, Brooklyn, New York".
function scheduledPlaceLinesOf(plan: Plan, shootSchedule: ShootSchedule): ShootPlaceLines | null {
  if (shootSchedule.place_name && plan.place_formatted_address) {
    const { placeName, addressWithoutName } = splitNameAndAddress(shootSchedule.place_name, plan.place_formatted_address)
    return { name: placeName, addressLines: splitAddressIntoLines(addressWithoutName) }
  }
  const fullAddressLabel = formatLocationWithFullAddress(shootSchedule, plan.place_formatted_address)
  if (fullAddressLabel === null) {
    return null
  }
  // A place the search did not find has no stored city. The session says so, so the
  // card says it too, and points at the way to pick the place by hand.
  const placeWasNotFound = plan.locality_id === null
  return { name: fullAddressLabel, addressLines: placeWasNotFound ? [PLACE_NOT_FOUND_LINE] : [] }
}

// The place the shoot is at, as the Overview's card shows it: the approved
// location when there is one, otherwise the place the schedule names. Null when
// neither names a place.
export function shootPlaceLinesOf(plan: Plan, shootSchedule: ShootSchedule): ShootPlaceLines | null {
  return approvedPlaceLinesOf(plan) ?? scheduledPlaceLinesOf(plan, shootSchedule)
}

// True when the person can pick a location by hand. That is every case where the
// pencils are shown, and also while the schedule is still collected in the session,
// because the search can fail to find the place that was typed and the session would
// otherwise ask for it again and again. A failed plan, an archived or past plan,
// and a running location search stay refused, as the server does.
export function canEnterLocation(plan: Plan, isSearchingForLocations: boolean): boolean {
  const scheduleIsBeingCollected = plan.plan_status === "shoot_schedule"
  if (scheduleIsBeingCollected) {
    return !isPlanGreyedOut(plan)
  }
  return canEditShootSchedule(plan, isSearchingForLocations)
}

// True when the pencils are shown. The server refuses a schedule change in each
// other case: a plan that is archived or over (it is read-only), a failed plan,
// a plan still collecting its schedule in the session, and a plan whose location
// search is running (the cards being built belong to the current schedule).
export function canEditShootSchedule(plan: Plan, isSearchingForLocations: boolean): boolean {
  const scheduleIsConfirmed = plan.plan_status !== "shoot_schedule" && plan.shoot_schedule_status === "confirmed"
  return scheduleIsConfirmed && plan.plan_status !== "failed" && !isPlanGreyedOut(plan) && !isSearchingForLocations
}
