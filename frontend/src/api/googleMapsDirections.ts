import { formatNameWithAddress } from "./shootScheduleLabel.ts"
import type { Plan } from "./types.ts"

// The parts of a plan that name where the shoot is. A narrow type, so a test
// builds only these four fields.
export type PlanDirectionsDestination = Pick<
  Plan,
  "shoot_location" | "location_approved_at" | "shoot_schedule" | "place_formatted_address"
>

// The text Google Maps searches for as the end of the route, or null when the
// plan names no place that Maps could find.
//
// An approved location with a known address is its name followed by the address,
// so Maps finds the landmark itself and not only the street. An approved location
// with no address is its name followed by the shoot's city. Before a location is
// approved, the only place the plan can point at is the landmark its schedule
// names, which has `place_formatted_address`.
function directionsDestinationTextOf(plan: PlanDirectionsDestination): string | null {
  const approvedLocation = plan.location_approved_at === null ? null : plan.shoot_location
  if (approvedLocation !== null) {
    if (approvedLocation.formatted_address !== null) {
      return formatNameWithAddress(approvedLocation.location_name, approvedLocation.formatted_address)
    }
    const cityName = plan.shoot_schedule?.locality ?? null
    return cityName === null ? approvedLocation.location_name : `${approvedLocation.location_name}, ${cityName}`
  }
  const landmarkName = plan.shoot_schedule?.place_name ?? null
  if (plan.place_formatted_address !== null && landmarkName !== null) {
    return formatNameWithAddress(landmarkName, plan.place_formatted_address)
  }
  return plan.place_formatted_address
}

// The Google Maps address that opens driving directions to the shoot's place,
// or null when the plan has no place yet.
//
// The address has a `destination` and no `origin`. Maps then starts the route at
// the person's current location, after the browser asks for permission. If the
// person refuses, Maps shows its own empty "from" box. Building the address here,
// in one place, keeps the Overview and any later screen on the same rule.
export function googleMapsDirectionsUrlOf(plan: PlanDirectionsDestination): string | null {
  const destinationText = directionsDestinationTextOf(plan)
  if (destinationText === null || destinationText === "") {
    return null
  }
  const queryParameters = new URLSearchParams({ api: "1", destination: destinationText })
  return `https://www.google.com/maps/dir/?${queryParameters.toString()}`
}
