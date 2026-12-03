import type { ReactNode } from "react"

type SettingsPageFrameProps = {
  title: string
  description: string
  // A panel for the right edge of the window, such as a setup guide. The
  // panel sizes and positions itself; the frame only places it beside the page.
  sidePanel?: ReactNode
  children: ReactNode
}

// The width, padding, and heading every settings page shares, so the title
// sits in the same place when the person moves between My Profile,
// Appearance, Agent, and API in the settings sidebar. A page that passes
// `sidePanel` gets it at the right edge, and the page's column shrinks to make room for it
// instead of sliding under it. The column is also the page container
// (`@container/page`): the `page-*` variants and `layout-grid` inside it pick
// 4, 8 or 12 columns from the column's width, so a side panel that narrows the
// column gives the page fewer columns.
export function SettingsPageFrame({ title, description, sidePanel, children }: SettingsPageFrameProps) {
  return (
    <div className="flex w-full items-start">
      <main className="min-w-0 flex-1 pt-6 window-expanded:pt-16">
        <div className="@container/page mx-auto flex w-full max-w-page-narrow flex-col gap-10 px-layout-margin py-6">
          <header className="flex flex-col gap-2 pb-4">
            <h1 className="text-display-sm tracking-tight text-on-surface">{title}</h1>
            <p className="max-w-xl text-body-lg text-on-surface-variant">{description}</p>
          </header>
          {children}
        </div>
      </main>
      {sidePanel}
    </div>
  )
}
