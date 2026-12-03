import type { SessionListFilter } from "../../api/types.ts"
import { HoverTooltip } from "../HoverTooltip.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { TruncatedText } from "../TruncatedText.tsx"

type SessionFilterOption = {
  sessionListFilter: SessionListFilter
  iconName: string
  label: string
  description: string
  isDisabled: boolean
}

type SessionFilterSelectorProps = {
  sessionListFilter: SessionListFilter
  // The name of the plan on screen, or null when no plan is on screen. "This
  // Plan" is greyed out without one.
  routePlanName: string | null
  isRoutePlanOnScreen: boolean
  onSelectSessionListFilter: (sessionListFilter: SessionListFilter) => void
}

// The three cards above the session rail that pick which sessions it lists: the
// sessions of the plan on screen, the sessions with no plan, or every session. They are
// radio buttons, so exactly one is picked and the arrow keys move between them.
// Each card shows only its icon and name, so the three fit side by side even in a
// narrow drawer; the picked card is marked by its color and border. The
// description of each filter appears in a tooltip while the pointer or keyboard
// focus is on its card.
export function SessionFilterSelector({
  sessionListFilter,
  routePlanName,
  isRoutePlanOnScreen,
  onSelectSessionListFilter,
}: SessionFilterSelectorProps) {
  const filterOptions: SessionFilterOption[] = [
    {
      sessionListFilter: "this_plan",
      iconName: "photo_camera",
      label: "This Plan",
      description: isRoutePlanOnScreen ? `Scoped to ${routePlanName ?? "this plan"}` : "Open a plan to use this filter",
      isDisabled: !isRoutePlanOnScreen,
    },
    {
      sessionListFilter: "general",
      iconName: "auto_awesome",
      label: "General",
      description: "Sessions that are not associated with a plan",
      isDisabled: false,
    },
    {
      sessionListFilter: "all",
      iconName: "forum",
      label: "All Sessions",
      description: "Displays all sessions",
      isDisabled: false,
    },
  ]
  return (
    <div className="shrink-0 space-y-2 border-b border-surface-container-high/60 bg-surface-container-lowest/70 p-3">
      <div className="flex items-center gap-2">
        <span className="text-label-md font-semibold tracking-wider text-outline uppercase">Filter</span>
        <HoverTooltip label="Filter sessions based on one of these options">
          <MaterialIcon size="xs" name="info" className="text-outline/60 transition-colors hover:text-outline" />
        </HoverTooltip>
      </div>
      <div role="radiogroup" aria-label="Session filter" className="grid grid-cols-3 gap-2">
        {filterOptions.map((filterOption) => {
          const isSelected = filterOption.sessionListFilter === sessionListFilter
          const cardClassName = filterOption.isDisabled
            ? "cursor-not-allowed border-surface-container-high/60 bg-surface-container-low/40 opacity-50"
            : isSelected
              ? "cursor-pointer border-primary/60 bg-primary-container/15 ring-1 ring-primary-container/25"
              : "cursor-pointer border-surface-container-high bg-surface-container-low hover:border-outline/40 hover:bg-surface-container"
          return (
            <HoverTooltip key={filterOption.sessionListFilter} label={filterOption.description} className="flex min-w-0">
              <label
                className={`group flex min-w-0 flex-1 items-center gap-2 rounded-shape-md border p-3 transition-all has-[:focus-visible]:ring-1 has-[:focus-visible]:ring-primary/60 ${cardClassName}`}
              >
                <input
                  type="radio"
                  name="session-list-filter"
                  className="sr-only"
                  value={filterOption.sessionListFilter}
                  checked={isSelected}
                  disabled={filterOption.isDisabled}
                  onChange={() => onSelectSessionListFilter(filterOption.sessionListFilter)}
                />
                <MaterialIcon
                  size="sm"
                  name={filterOption.iconName}
                  className={isSelected ? "text-primary" : "text-outline group-hover:text-on-surface"}
                />
                <TruncatedText
                  text={filterOption.label}
                  className={`text-label-md ${isSelected ? "font-semibold text-primary" : "font-medium text-on-surface/90"}`}
                />
              </label>
            </HoverTooltip>
          )
        })}
      </div>
    </div>
  )
}
