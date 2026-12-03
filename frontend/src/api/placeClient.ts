import { apiClient } from "./apiClient.ts"
import type { AddressSuggestion, CitySuggestion } from "./types.ts"

// The city search route. The settings page calls it while the person types a
// home city, and saves the suggestion they pick, so the stored locality, state,
// and country always come from one search result and never from loose text.
// The API returns no suggestions for under two characters.
export async function searchCities(query: string, signal?: AbortSignal): Promise<CitySuggestion[]> {
  const response = await apiClient.get<CitySuggestion[]>("/places/cities", {
    params: { query },
    signal,
  })
  return response.data
}

// The address search route. The Enter Location box calls it while the person
// types the address of a shoot, and sends the suggestion they pick to
// `enterShootLocation`. The API returns no suggestions for under two characters.
export async function searchAddresses(query: string, signal?: AbortSignal): Promise<AddressSuggestion[]> {
  const response = await apiClient.get<AddressSuggestion[]>("/places/addresses", {
    params: { query },
    signal,
  })
  return response.data
}
