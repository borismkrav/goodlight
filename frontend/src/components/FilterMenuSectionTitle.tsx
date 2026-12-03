import type { ReactNode } from "react"

// The small upper-case title above a section of a Filters menu, such as "Status"
// or "Sort by". `action` is an optional button on the right, such as "Select all".
export function FilterMenuSectionTitle({ title, action }: { title: string; action?: ReactNode }) {
  return (
    <div className="flex items-center justify-between px-4 pt-2 pb-1">
      <span className="eyebrow-label">{title}</span>
      {action}
    </div>
  )
}
