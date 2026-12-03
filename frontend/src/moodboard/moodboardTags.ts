import { MAX_TAG_LENGTH, MAX_TAGS_PER_REFERENCE, type PlanReference } from "../api/planReferenceTypes.ts"

// The pure rules of the Moodboard tab's tags: how typed text becomes a tag,
// which tags the board offers as filters, and which pictures a filter keeps.

// Turns what the person typed into a tag the way the API will store it:
// trimmed, lowercase, without a leading `#`, with runs of spaces made one
// space. Returns an empty string when nothing is left. Doing the same
// cleaning here means the chip shows the tag as it will be saved, and a
// repeat such as "Golden Hour" after "golden hour" is recognised.
export function cleanTypedTag(typedText: string): string {
  const withoutHashes = typedText.trim().replace(/^#+/, "")
  return withoutHashes.trim().replace(/\s+/g, " ").toLowerCase()
}

export type TagAdditionResult =
  | { kind: "added"; tags: string[] }
  | { kind: "ignored"; tags: string[] }
  | { kind: "refused"; tags: string[]; message: string }

// Adds the typed text to a picture's tags. Empty text and a repeat are ignored
// (the tags come back unchanged), and a tag that is too long, or a ninth tag, is
// refused with a sentence, because the API would refuse it and the person
// should learn why before the request is sent.
export function addTypedTag(currentTags: string[], typedText: string): TagAdditionResult {
  const newTag = cleanTypedTag(typedText)
  if (newTag === "" || currentTags.includes(newTag)) {
    return { kind: "ignored", tags: currentTags }
  }
  if (newTag.length > MAX_TAG_LENGTH) {
    return { kind: "refused", tags: currentTags, message: `A tag can have at most ${MAX_TAG_LENGTH} characters.` }
  }
  if (currentTags.length >= MAX_TAGS_PER_REFERENCE) {
    return {
      kind: "refused",
      tags: currentTags,
      message: `A picture can have at most ${MAX_TAGS_PER_REFERENCE} tags.`,
    }
  }
  return { kind: "added", tags: [...currentTags, newTag] }
}

// The tags to offer under the "Add tag" field: tags already used on the board
// that the picture does not carry yet, and whose text contains what has been
// typed so far. Typed text is cleaned the same way as a saved tag, so "#Gold"
// finds "golden hour". With nothing typed every unused tag is offered. The order
// of `boardTags` is kept, so the most used tags stay at the top.
export function filterTagSuggestions(boardTags: string[], pictureTags: string[], typedText: string): string[] {
  const cleanedText = cleanTypedTag(typedText)
  const unusedTags = boardTags.filter((boardTag) => !pictureTags.includes(boardTag))
  return unusedTags.filter((unusedTag) => unusedTag.includes(cleanedText))
}

// The tags every one of the pictures carries, in the order the first picture has
// them. The bulk tag editor shows these, because they are the tags that are
// true of the whole selection: adding a tag there gives it to all of the
// pictures, and removing one takes it from all of them.
export function commonTagsOf(references: PlanReference[]): string[] {
  if (references.length === 0) {
    return []
  }
  return references[0].tags.filter((tag) => references.every((reference) => reference.tags.includes(tag)))
}

export type PictureTagUpdate = {
  planReferenceId: string
  tags: string[]
}

export type BulkTagChange = {
  // The pictures whose tags change, each with its whole new list of tags.
  updates: PictureTagUpdate[]
  // The pictures left as they are because the change would give them more tags
  // than a picture may have.
  skippedCount: number
}

// Works out what each picture's tags become when the tags shown for the
// selection (`commonTags`) are edited into `nextCommonTags`. A tag that is new
// is added to every picture that lacks it, and a tag that is gone is removed from
// every picture that has it, while a picture's other tags stay. A picture that
// would end with more than `MAX_TAGS_PER_REFERENCE` tags is skipped and counted,
// because the API would refuse it, and a picture whose tags would not change is
// left out so no request is sent for it.
export function buildBulkTagChange(
  references: PlanReference[],
  commonTags: string[],
  nextCommonTags: string[],
): BulkTagChange {
  const addedTags = nextCommonTags.filter((tag) => !commonTags.includes(tag))
  const removedTags = commonTags.filter((tag) => !nextCommonTags.includes(tag))
  const updates: PictureTagUpdate[] = []
  let skippedCount = 0
  for (const reference of references) {
    const keptTags = reference.tags.filter((tag) => !removedTags.includes(tag))
    const tagsToAdd = addedTags.filter((tag) => !keptTags.includes(tag))
    const newTags = [...keptTags, ...tagsToAdd]
    const hasNothingToChange = tagsToAdd.length === 0 && keptTags.length === reference.tags.length
    if (hasNothingToChange) {
      continue
    }
    if (newTags.length > MAX_TAGS_PER_REFERENCE) {
      skippedCount += 1
      continue
    }
    updates.push({ planReferenceId: reference.plan_reference_id, tags: newTags })
  }
  return { updates, skippedCount }
}

export type TagCount = {
  tag: string
  pictureCount: number
}

// Every tag used on the board with the number of pictures that carry it, most
// used first and alphabetical among equals, so the filter bar lists the tags
// the person reaches for most at the left.
export function countTagsOfReferences(references: PlanReference[]): TagCount[] {
  const pictureCountByTag = new Map<string, number>()
  for (const reference of references) {
    for (const tag of reference.tags) {
      pictureCountByTag.set(tag, (pictureCountByTag.get(tag) ?? 0) + 1)
    }
  }
  const tagCounts = Array.from(pictureCountByTag, ([tag, pictureCount]) => ({ tag, pictureCount }))
  tagCounts.sort((first, second) => second.pictureCount - first.pictureCount || first.tag.localeCompare(second.tag))
  return tagCounts
}

// Keeps the pictures that carry every selected tag. With no tag selected every
// picture stays. Requiring all of the tags (and not any of them) means each
// extra tag the person picks narrows the board, which is what a filter is for.
export function filterReferencesByTags(references: PlanReference[], selectedTags: string[]): PlanReference[] {
  if (selectedTags.length === 0) {
    return references
  }
  return references.filter((reference) => selectedTags.every((selectedTag) => reference.tags.includes(selectedTag)))
}

// Selects the tag, or deselects it when it is already selected.
export function toggleSelectedTag(selectedTags: string[], tag: string): string[] {
  return selectedTags.includes(tag)
    ? selectedTags.filter((selectedTag) => selectedTag !== tag)
    : [...selectedTags, tag]
}

// The selected tags that some picture still carries. After a tag is removed
// from its last picture, the filter must not keep requiring a tag that
// nothing has, because the board would show nothing and no chip would be left
// to click to undo it.
export function keepSelectedTagsInUse(selectedTags: string[], references: PlanReference[]): string[] {
  const tagsInUse = new Set(references.flatMap((reference) => reference.tags))
  return selectedTags.filter((selectedTag) => tagsInUse.has(selectedTag))
}
