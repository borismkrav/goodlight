import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

// The search box in a page's header, with a magnifier icon inside it. The Plans
// page and the Gear page both use it, so the two boxes look and behave the same.
// The page owns the text and decides what the text matches.
//
// The browser's own clear button for a search input is hidden, because it is
// drawn by the browser and cannot take the app's primary color. A clear button
// drawn here replaces it, and shows only while there is text to clear.
export function SearchInput({
  searchText,
  onSearchTextChange,
  placeholder,
  ariaLabel,
  isFullWidth = false,
}: {
  searchText: string
  onSearchTextChange: (searchText: string) => void
  placeholder: string
  ariaLabel: string
  // A page header keeps the 14rem box. The Pinterest panel stretches it across the drawer.
  isFullWidth?: boolean
}) {
  const hasSearchText = searchText !== ""
  const widthClassName = isFullWidth ? "w-full" : "w-56"

  return (
    <div className={`relative ${isFullWidth ? "w-full" : ""}`}>
      <MaterialIcon size="md" name="search" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-outline" />
      <input
        type="search"
        value={searchText}
        onChange={(changeEvent) => onSearchTextChange(changeEvent.target.value)}
        placeholder={placeholder}
        aria-label={ariaLabel}
        className={`h-control-md ${widthClassName} rounded-shape-sm border border-surface-container-high bg-surface-container-low px-9 text-body-md text-on-surface placeholder:text-outline focus:border-primary focus:outline-none [&::-webkit-search-cancel-button]:appearance-none`}
      />
      {hasSearchText && (
        <Button
          type="button"
          aria-label="Clear search"
          className="absolute top-2 right-2 rounded-shape-sm p-1 text-primary transition-colors hover:bg-primary/10"
          onClick={() => onSearchTextChange("")}
        >
          <MaterialIcon size="sm" name="close" />
        </Button>
      )}
    </div>
  )
}
