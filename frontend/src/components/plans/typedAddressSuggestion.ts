import type { AddressSuggestion } from "../../api/types.ts"

// Builds the "use the address as I typed it" choice for the Enter Location box.
// The geocoder does not know every real address, so the person may keep their
// own text. The server needs a point, a city, and a country to store a place and
// to work out the sun and the weather, and typed text has none of them, so they
// are taken from the best match, the first suggestion. The street, house number,
// and postal code describe that match and not the typed address, so they are left
// empty, and so is the geocoder id, so the stored landmark is not mixed up with
// the match. Returns null when there is no match to take a point from, or when
// the typed text is already the best match's own label.
export function buildTypedAddressSuggestion(
  typedAddress: string,
  foundSuggestions: AddressSuggestion[],
  suggestionLabelOf: (suggestion: AddressSuggestion) => string,
): AddressSuggestion | null {
  const bestMatch = foundSuggestions.at(0)
  if (bestMatch === undefined) {
    return null
  }
  const isBestMatchLabel = suggestionLabelOf(bestMatch).toLowerCase() === typedAddress.toLowerCase()
  if (isBestMatchLabel) {
    return null
  }
  // "12 Elm Road, Springfield" is named "12 Elm Road", the way a geocoder names
  // a street address, and the whole text is its address.
  const placeName = typedAddress.split(",")[0].trim()
  return {
    place_name: placeName,
    formatted_address: typedAddress,
    latitude: bestMatch.latitude,
    longitude: bestMatch.longitude,
    provider_place_id: null,
    address: {
      ...bestMatch.address,
      neighborhood: null,
      sublocality: null,
      route: null,
      street_number: null,
      postal_code: null,
    },
  }
}
