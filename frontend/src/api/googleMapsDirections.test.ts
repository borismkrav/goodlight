import { describe, expect, it } from "vitest"
import { googleMapsDirectionsUrlOf, type PlanDirectionsDestination } from "./googleMapsDirections.ts"
import type { ShootLocation, ShootSchedule } from "./types.ts"

function buildShootLocation(overrides: Partial<ShootLocation>): ShootLocation {
  return {
    shoot_location_id: "location-1",
    plan_id: "plan-1",
    location_name: "Brickell City Centre",
    sublocality: null,
    neighborhood: null,
    formatted_address: null,
    label: null,
    photo_url: null,
    poi_id: "poi-1",
    created_at: "2026-10-20T00:00:00Z",
    ...overrides,
  }
}

function buildShootSchedule(overrides: Partial<ShootSchedule>): ShootSchedule {
  return {
    subject: null,
    place_name: null,
    neighborhood: null,
    sublocality: null,
    locality: "Miami",
    administrative_area_level_1: null,
    country: null,
    shoot_date: null,
    relative_day: null,
    window_start_local: null,
    window_end_local: null,
    window_starts_next_day: false,
    time_of_day: null,
    sun_window: null,
    ...overrides,
  }
}

function buildDestination(overrides: Partial<PlanDirectionsDestination>): PlanDirectionsDestination {
  return {
    shoot_location: null,
    location_approved_at: null,
    shoot_schedule: buildShootSchedule({}),
    place_formatted_address: null,
    ...overrides,
  }
}

function destinationOf(directionsUrl: string | null): string | null {
  return directionsUrl === null ? null : new URL(directionsUrl).searchParams.get("destination")
}

describe("googleMapsDirectionsUrlOf", () => {
  it("points at the approved location's name and address, with no origin", () => {
    const directionsUrl = googleMapsDirectionsUrlOf(
      buildDestination({
        shoot_location: buildShootLocation({ formatted_address: "701 S Miami Ave, Miami, FL 33131" }),
        location_approved_at: "2026-10-21T00:00:00Z",
      }),
    )

    expect(directionsUrl).not.toBeNull()
    const parsedUrl = new URL(directionsUrl as string)
    expect(parsedUrl.origin + parsedUrl.pathname).toBe("https://www.google.com/maps/dir/")
    expect(parsedUrl.searchParams.get("api")).toBe("1")
    expect(parsedUrl.searchParams.get("destination")).toBe("Brickell City Centre, 701 S Miami Ave, Miami, FL 33131")
    expect(parsedUrl.searchParams.has("origin")).toBe(false)
  })

  it("does not repeat the name when the address already starts with it", () => {
    const directionsUrl = googleMapsDirectionsUrlOf(
      buildDestination({
        shoot_location: buildShootLocation({ formatted_address: "Brickell City Centre, 701 S Miami Ave, Miami" }),
        location_approved_at: "2026-10-21T00:00:00Z",
      }),
    )

    expect(destinationOf(directionsUrl)).toBe("Brickell City Centre, 701 S Miami Ave, Miami")
  })

  it("uses the name and the city when the approved location has no address", () => {
    const directionsUrl = googleMapsDirectionsUrlOf(
      buildDestination({
        shoot_location: buildShootLocation({}),
        location_approved_at: "2026-10-21T00:00:00Z",
      }),
    )

    expect(destinationOf(directionsUrl)).toBe("Brickell City Centre, Miami")
  })

  it("points at the landmark the schedule names before a location is approved", () => {
    const directionsUrl = googleMapsDirectionsUrlOf(
      buildDestination({
        shoot_schedule: buildShootSchedule({ place_name: "Vizcaya Museum" }),
        place_formatted_address: "3251 S Miami Ave, Miami, FL 33129",
      }),
    )

    expect(destinationOf(directionsUrl)).toBe("Vizcaya Museum, 3251 S Miami Ave, Miami, FL 33129")
  })

  it("returns null when the plan names no place", () => {
    expect(googleMapsDirectionsUrlOf(buildDestination({}))).toBeNull()
  })
})
