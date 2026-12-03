import type { ReactNode } from "react"

type ParticipantDialogSectionProps = {
  title: string
  children: ReactNode
}

// A titled block inside the contact form and the contact details dialog, such as
// "Contact details" or "Notes".
export function ParticipantDialogSection({ title, children }: ParticipantDialogSectionProps) {
  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-label-lg font-semibold text-on-surface-variant">{title}</h3>
      {children}
    </section>
  )
}
