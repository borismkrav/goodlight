import { formatInstantDate } from "../../../dateFormat.ts"
import type { PlanNote } from "../../../api/planNoteTypes.ts"
import { ReadOnlyRichText } from "../notes/ReadOnlyRichText.tsx"
import { PrintEmptyMessage } from "./PrintSectionParts.tsx"

function updatedDateLabelOf(updatedAt: string): string {
  return formatInstantDate(new Date(updatedAt), "date")
}

// The Notes tab on paper: every note, newest first, with its title, the day it
// was last changed, and its full text. A long note may run onto the next page,
// so a note is not kept on one page the way a shot card is.
export function NotesPrintSection({ planNotes }: { planNotes: PlanNote[] }) {
  if (planNotes.length === 0) {
    return <PrintEmptyMessage message="No notes on this plan yet." />
  }

  return (
    <div className="flex flex-col gap-10">
      {planNotes.map((planNote) => {
        const noteContentJson = planNote.content_json
        const hasContent = noteContentJson !== null && planNote.content_text.trim() !== ""
        return (
          <article key={planNote.plan_note_id} className="flex flex-col gap-4">
            <header className="flex items-baseline justify-between gap-4 border-b border-surface-container-high pb-3 break-after-avoid">
              <h3 className="text-title-lg text-on-surface">{planNote.title === "" ? "Untitled note" : planNote.title}</h3>
              <span className="shrink-0 text-body-sm text-outline">Updated {updatedDateLabelOf(planNote.updated_at)}</span>
            </header>
            {hasContent ? (
              <ReadOnlyRichText editorState={noteContentJson} ariaLabel="Note text" />
            ) : (
              <p className="text-body-lg text-outline">This note is empty.</p>
            )}
          </article>
        )
      })}
    </div>
  )
}
