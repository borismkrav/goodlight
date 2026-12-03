// How many tags are shown before the chips say how many more there are.
const MAXIMUM_VISIBLE_TAG_CHIPS = 3

type ReferenceTagChipsProps = {
  tags: string[]
}

// The first tags of a picture as small chips, followed by a "+2" chip when the
// picture has more. A tile and a list row both show tags this way, so they sit
// in one component and a picture's tags look the same in both views. It draws
// nothing for a picture with no tags.
export function ReferenceTagChips({ tags }: ReferenceTagChipsProps) {
  if (tags.length === 0) {
    return null
  }
  const visibleTags = tags.slice(0, MAXIMUM_VISIBLE_TAG_CHIPS)
  const hiddenTagCount = tags.length - visibleTags.length
  return (
    <ul className="flex flex-wrap gap-1" aria-label="Tags">
      {visibleTags.map((tag) => (
        <li key={tag} className="rounded-full bg-primary-container/25 px-2 py-1 text-label-md leading-none text-on-surface">
          {tag}
        </li>
      ))}
      {hiddenTagCount > 0 ? (
        <li className="rounded-full bg-surface-container-high px-2 py-1 text-label-md leading-none text-on-surface-variant">
          +{hiddenTagCount}
        </li>
      ) : null}
    </ul>
  )
}
