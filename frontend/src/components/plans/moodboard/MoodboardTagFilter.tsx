import type { TagCount } from "../../../moodboard/moodboardTags.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"

type MoodboardTagFilterProps = {
  tagCounts: TagCount[]
  selectedTags: string[]
  onToggleTag: (tag: string) => void
  onClear: () => void
}

// The row of tag chips above the board. Pressing a chip selects the tag, and
// the board then shows only the pictures that carry every selected tag, so each
// extra tag narrows it. Each chip shows how many pictures carry its tag. The
// chips are toggle buttons (`aria-pressed`), so a screen reader says which
// tags are on, and a selected chip is also filled and has a check mark, so the
// state never depends on color alone. Dragging is off while a filter is
// applied, and the row says so.
export function MoodboardTagFilter({ tagCounts, selectedTags, onToggleTag, onClear }: MoodboardTagFilterProps) {
  if (tagCounts.length === 0) {
    return null
  }
  const isFilterActive = selectedTags.length > 0
  return (
    <div className="flex flex-col gap-2">
      <div role="group" aria-label="Filter by tag" className="flex flex-wrap items-center gap-2">
        <MaterialIcon size="md" name="sell" className="text-outline" />
        {tagCounts.map(({ tag, pictureCount }) => {
          const isSelected = selectedTags.includes(tag)
          const chipStateClassName = isSelected
            ? "bg-primary-container text-on-primary-container"
            : "bg-surface-container-high text-on-surface-variant hover:bg-surface-bright hover:text-on-surface"
          return (
            <Button
              key={tag}
              type="button"
              aria-pressed={isSelected}
              className={`flex h-control-sm cursor-pointer items-center gap-1 rounded-full px-3 text-label-lg transition-colors duration-short ease-standard ${chipStateClassName}`}
              onClick={() => onToggleTag(tag)}
            >
              {isSelected ? <MaterialIcon size="sm" name="check" /> : null}
              {tag}
              <span className="text-label-md opacity-70">{pictureCount}</span>
            </Button>
          )
        })}
        {isFilterActive ? (
          <Button
            type="button"
            className="flex h-control-sm cursor-pointer items-center gap-1 rounded-full px-3 text-label-lg text-primary transition-colors duration-short ease-standard hover:bg-primary/10"
            onClick={onClear}
          >
            <MaterialIcon size="sm" name="filter_alt_off" />
            Clear filter
          </Button>
        ) : null}
      </div>
      {isFilterActive ? (
        <p className="text-label-md text-outline">Clear the filter to rearrange pictures and folders.</p>
      ) : null}
    </div>
  )
}
