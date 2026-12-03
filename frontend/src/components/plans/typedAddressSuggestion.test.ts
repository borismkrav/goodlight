import { describe, expect, it } from "vitest"
import type { AddressSuggestion } from "../../api/types.ts"
import { buildTypedAddressSuggestion } from "./typedAddressSuggestion.ts"

const bestMatch: AddressSuggestion = {
  place_name: "Elm Road",
  formatted_address: "Elm Road, Springfield, Illinois 62701, United States",
  latitude: 39.8,
  longitude: -89.6,
  provider_place_id: "W123",
  address: {
    country: "United States",
    country_code: "us",
    administrative_area_level_1: "Illinois",
    administrative_area_level_2: "Sangamon County",
    locality: "Springfield",
    sublocality: "Downtown",
    neighborhood: "Elm Park",
    route: "Elm Road",
    street_number: null,
    postal_code: "62701",
  },
}

const labelOf = (suggestion: AddressSuggestion) => suggestion.formatted_address

describe("buildTypedAddressSuggestion", () => {
  it("keeps the typed text and takes the point, city, and country from the best match", () => {
    const typedSuggestion = buildTypedAddressSuggestion("12 Elm Road, Springfield", [bestMatch], labelOf)
    expect(typedSuggestion).toEqual({
      place_name: "12 Elm Road",
      formatted_address: "12 Elm Road, Springfield",
      latitude: 39.8,
      longitude: -89.6,
      provider_place_id: null,
      address: {
        ...bestMatch.address,
        neighborhood: null,
        sublocality: null,
        route: null,
        postal_code: null,
      },
    })
  })

  it("offers nothing without a match to take a point from", () => {
    expect(buildTypedAddressSuggestion("12 Elm Road", [], labelOf)).toBeNull()
  })

  it("offers nothing when the typed text is the best match itself", () => {
    expect(buildTypedAddressSuggestion(bestMatch.formatted_address.toUpperCase(), [bestMatch], labelOf)).toBeNull()
  })
})
