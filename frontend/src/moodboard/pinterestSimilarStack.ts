import { PINTEREST_QUERY_MAX_LENGTH, type PinterestPin } from "../api/pinterestTypes.ts"

// The most similar-picture panels that can be open on top of each other. Each one
// keeps its pictures and its place in the scroll, so the number is limited.
export const MAXIMUM_SIMILAR_PANEL_COUNT = 10

// The pins whose "similar pictures" panels are open, from the one directly above the
// search (first) to the one on top (last). It is a list of the pins, not of their
// pictures: each panel loads its own pictures when it appears.
export type SimilarPanelStack = readonly PinterestPin[]

// True while another panel can be opened on top of the stack.
export function canOpenAnotherSimilarPanel(stack: SimilarPanelStack): boolean {
  return stack.length < MAXIMUM_SIMILAR_PANEL_COUNT
}

// The stack with a panel for `pin` on top. At the limit the stack is returned as it
// is, so a call that slips past the disabled menu item cannot open an 11th panel.
export function openSimilarPanelOn(stack: SimilarPanelStack, pin: PinterestPin): SimilarPanelStack {
  return canOpenAnotherSimilarPanel(stack) ? [...stack, pin] : stack
}

// The stack without its top panel, which shows the panel directly beneath it (or the
// search, when the stack becomes empty).
export function closeTopSimilarPanelOf(stack: SimilarPanelStack): SimilarPanelStack {
  return stack.slice(0, -1)
}

// The words that stand for "pictures like this one": the pin's description with its
// spaces made single, cut to the longest search the server accepts at a word boundary
// (or in the middle of one word when the first word alone is too long). Pinterest gives
// a pin no way to ask for its visually similar pins without logging in, so "similar" is
// the pins Pinterest's search finds for these words. A pin with no description gives
// an empty string, and "Find similar" is not offered for it.
export function buildSimilarSearchQuery(pin: PinterestPin): string {
  const description = pin.alt_text.trim().replace(/\s+/g, " ")
  if (description.length <= PINTEREST_QUERY_MAX_LENGTH) {
    return description
  }
  const cutDescription = description.slice(0, PINTEREST_QUERY_MAX_LENGTH)
  const lastSpaceIndex = cutDescription.lastIndexOf(" ")
  return lastSpaceIndex > 0 ? cutDescription.slice(0, lastSpaceIndex) : cutDescription
}
