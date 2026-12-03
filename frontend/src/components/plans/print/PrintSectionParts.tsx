import type { ReactNode } from "react"
import { MaterialIcon } from "../../MaterialIcon.tsx"

type PrintSectionProps = {
  sectionNumber: number
  label: string
  iconName: string
  summary: string
  children: ReactNode
}

// One printed tab. It starts on a new page, so a reader can find a tab by its
// first page, and its heading is kept on the page with the content below it.
export function PrintSection({ sectionNumber, label, iconName, summary, children }: PrintSectionProps) {
  return (
    <section className="mt-16 break-before-page print:mt-0">
      <header className="mb-8 flex items-end justify-between gap-6 border-b border-outline-variant/50 pb-5 break-after-avoid">
        <div className="flex items-center gap-4">
          <span className="flex size-12 items-center justify-center rounded-shape-md bg-primary-container/15 text-primary">
            <MaterialIcon size="lg" name={iconName} />
          </span>
          <div className="flex flex-col gap-1">
            <span className="text-label-md tracking-widest text-primary uppercase">
              Section {String(sectionNumber).padStart(2, "0")}
            </span>
            <h2 className="text-headline-md text-on-surface">{label}</h2>
          </div>
        </div>
        <span className="text-body-md text-on-surface-variant">{summary}</span>
      </header>
      {children}
    </section>
  )
}

// The heading of a group inside a section, such as one location of the shot list.
export function PrintGroupHeading({ children, detail }: { children: ReactNode; detail?: string }) {
  return (
    <div className="mb-4 flex items-baseline justify-between gap-4 break-after-avoid">
      <h3 className="text-title-lg text-on-surface">{children}</h3>
      {detail === undefined ? null : <span className="text-body-sm text-outline">{detail}</span>}
    </div>
  )
}

// What a section prints when the tab has nothing in it yet, so the reader
// knows the tab is empty and the page did not fail to print.
export function PrintEmptyMessage({ message }: { message: string }) {
  return (
    <p className="rounded-shape-md border border-dashed border-outline-variant px-6 py-8 text-center text-body-lg text-on-surface-variant">
      {message}
    </p>
  )
}

// A small rounded label, such as a shot's framing or a kit item's source.
export function PrintChip({
  iconName,
  label,
  className = "bg-surface-container-high text-on-surface-variant",
}: {
  iconName?: string
  label: string
  className?: string
}) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-label-md ${className}`}>
      {iconName === undefined ? null : <MaterialIcon size="xs" name={iconName} />}
      {label}
    </span>
  )
}
