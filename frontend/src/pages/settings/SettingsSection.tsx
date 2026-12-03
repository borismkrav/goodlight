import type { ReactNode } from "react"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"

type SettingsSectionProps = {
  iconName: string
  title: string
  description: string
  // Shown on the right of the header, such as the genre count.
  aside?: ReactNode
  // The Profile card holds two groups (photo, then fields) and the Stitch
  // screen spaces it wider than the single-group cards.
  hasWideSpacing?: boolean
  children: ReactNode
}

// One card on a settings page: an icon, a title with a one-line description,
// `aside` on the right when one is given, then the controls. Every settings
// page uses it, so the cards look the same wherever the person is.
export function SettingsSection({
  iconName,
  title,
  description,
  aside,
  hasWideSpacing = false,
  children,
}: SettingsSectionProps) {
  return (
    <section
      className={`flex flex-col rounded-shape-md bg-surface-container-low p-6 shadow-raised ${hasWideSpacing ? "gap-8" : "gap-6"}`}
    >
      <div className="flex flex-col justify-between gap-2 page-medium:flex-row page-medium:items-center">
        <div className="flex items-center gap-3">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-shape-sm bg-surface-container-high text-primary-container">
            <MaterialIcon size="lg" name={iconName} />
          </span>
          <div>
            <h2 className="text-title-lg text-on-surface">{title}</h2>
            <p className="text-body-md text-on-surface-variant">{description}</p>
          </div>
        </div>
        {aside}
      </div>
      {children}
    </section>
  )
}
