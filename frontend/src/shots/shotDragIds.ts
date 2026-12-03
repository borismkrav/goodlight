// The ids the drag library (dnd-kit) is given for the four kinds of thing on the
// Shots tab. A shot card, a setup, a location, and a group of shots (a setup's
// grid, or the grid of shots with no setup) are all draggable or droppable in
// one drag context, and their database ids could not tell them apart, so each id
// starts with its kind. Parsing the id back tells a drop handler what was dragged and
// what it was dropped on.

export type ShotDragItem =
  | { kind: "shot"; shotId: string }
  | { kind: "setup"; shotSetupId: string }
  // A location with a name. The setups that have no location are not a draggable
  // or droppable location, so they have no id of this kind.
  | { kind: "location"; shotLocationId: string }
  // The group of shots of one setup, or of no setup when `shotSetupId` is null.
  | { kind: "group"; shotSetupId: string | null }

const NO_SETUP_GROUP_TEXT = "none"

export function shotDragId(shotId: string): string {
  return `shot:${shotId}`
}

export function setupDragId(shotSetupId: string): string {
  return `setup:${shotSetupId}`
}

export function locationDragId(shotLocationId: string): string {
  return `location:${shotLocationId}`
}

export function groupDragId(shotSetupId: string | null): string {
  return `group:${shotSetupId ?? NO_SETUP_GROUP_TEXT}`
}

// Reads an id made by one of the functions above, or null for any other id.
export function parseShotDragId(dragId: string | number): ShotDragItem | null {
  const [kind, value] = String(dragId).split(":")
  if (value === undefined) {
    return null
  }
  if (kind === "shot") {
    return { kind: "shot", shotId: value }
  }
  if (kind === "setup") {
    return { kind: "setup", shotSetupId: value }
  }
  if (kind === "location") {
    return { kind: "location", shotLocationId: value }
  }
  if (kind === "group") {
    return { kind: "group", shotSetupId: value === NO_SETUP_GROUP_TEXT ? null : value }
  }
  return null
}
