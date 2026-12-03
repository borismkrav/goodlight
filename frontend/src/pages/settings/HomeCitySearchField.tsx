import { searchCities } from "../../api/placeClient.ts"
import type { CitySuggestion } from "../../api/types.ts"
import { PlaceSearchCombobox } from "../../components/PlaceSearchCombobox.tsx"

type HomeCitySearchFieldProps = {
  inputId: string
  selectedCity: CitySuggestion | null
  onSelectedCityChange: (selectedCity: CitySuggestion | null) => void
}

// "Miami, Florida, United States", skipping a state the city does not have.
function cityLabelOf(city: CitySuggestion): string {
  const labelParts = [city.locality, city.administrative_area_level_1, city.country].filter(
    (labelPart) => labelPart !== "",
  )
  return labelParts.join(", ")
}

// The home city box on the settings page. Typing searches
// `GET /api/places/cities`, and only a picked match becomes the home city,
// because the table stores city, region, and country as separate columns and
// only a search result has all three split correctly. The typing, the list,
// and the keys are `PlaceSearchCombobox`, which the Enter Location box shares.
export function HomeCitySearchField({ inputId, selectedCity, onSelectedCityChange }: HomeCitySearchFieldProps) {
  return (
    <PlaceSearchCombobox
      inputId={inputId}
      placeholder="Search for your city"
      selectedSuggestion={selectedCity}
      onSelectedSuggestionChange={onSelectedCityChange}
      searchSuggestions={searchCities}
      suggestionLabelOf={cityLabelOf}
      clearButtonLabel="Clear home city"
      noMatchesText="No cities match."
      searchFailedText="Cities could not be loaded."
    />
  )
}
