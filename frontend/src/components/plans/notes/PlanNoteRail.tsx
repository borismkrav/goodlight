import { MAX_NOTE_TITLE_LENGTH, type PlanNoteSummary } from "../../../api/planNoteTypes.ts"
import { formatInstantDate } from "../../../dateFormat.ts"
import type { PlanNoteNameEditor } from "../../../hooks/usePlanNoteNameEditor.ts"
import { Button } from "../../Button.tsx"
import { ErrorMessage } from "../../ErrorMessage.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { InlineNameInput } from "../../PlanTitle.tsx"
import { ScrollArea } from "../../ScrollArea.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"

// What the rail shows for a note nobody has named.
const UNTITLED_NOTE_LABEL = "Untitled note"

// The look of the pencil and the bin on a row. They are hidden until the row is
// hovered or one of them has keyboard focus.
const ROW_ACTION_BUTTON_CLASS_NAME =
  "shrink-0 cursor-pointer rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"

// Whether the New note button is waiting for the server, and why the last
// attempt failed.
export type PlanNoteCreation = {
  isCreating: boolean
  errorMessage: string | null
}

type PlanNoteRailProps = {
  // The plan's notes, newest first, or null while the first list loads.
  planNotes: PlanNoteSummary[] | null
  listErrorMessage: string | null
  selectedNoteId: string | null
  nameEditor: PlanNoteNameEditor
  creation: PlanNoteCreation
  onSelectNote: (planNoteId: string) => void
  onCreateNote: () => void
  // Asks the tab to open the "Delete note?" dialog for this note.
  onRequestDeleteNote: (planNote: PlanNoteSummary) => void
}

type PlanNoteRailItemProps = {
  planNote: PlanNoteSummary
  isSelected: boolean
  nameEditor: PlanNoteNameEditor
  onSelect: () => void
  onRequestDelete: () => void
}

type PlanNoteRailItemTitleProps = {
  planNote: PlanNoteSummary
  isSelected: boolean
  nameEditor: PlanNoteNameEditor
  onSelect: () => void
  onRequestDelete: () => void
}

function updatedDayLabelOf(updatedAt: string): string {
  return formatInstantDate(new Date(updatedAt), "monthDay")
}

// The text field a row shows while its note is being renamed, with the reason a
// rename failed under it. Clicks inside it must not select the row.
function PlanNoteNameField({ nameEditor }: { nameEditor: PlanNoteNameEditor }) {
  return (
    <>
      <InlineNameInput
        ariaLabel="Note name"
        className="text-body-md"
        maxLength={MAX_NOTE_TITLE_LENGTH}
        draftName={nameEditor.draftName}
        onDraftNameChange={nameEditor.setDraftName}
        onSave={() => void nameEditor.save()}
        onCancel={nameEditor.cancel}
      />
      {nameEditor.nameSaveError ? (
        <span className="block" onClick={(clickEvent) => clickEvent.stopPropagation()}>
          <ErrorMessage message={nameEditor.nameSaveError} onRetry={() => void nameEditor.save()} />
        </span>
      ) : null}
    </>
  )
}

// The first line of a row: the note's name, and on hover the pencil that renames
// it and the bin that asks to delete it. A long name is cut off, and hovering it
// shows all of it. The name is the button that opens the note, so a keyboard
// user reaches it with Tab and opens it with Enter or Space, and the pencil and
// the bin sit beside it, not inside it: a control inside another control is not
// announced by a screen reader. Both stop their click, so using one does not
// also select the row.
function PlanNoteRailItemTitle({
  planNote,
  isSelected,
  nameEditor,
  onSelect,
  onRequestDelete,
}: PlanNoteRailItemTitleProps) {
  const noteLabel = planNote.title === "" ? UNTITLED_NOTE_LABEL : planNote.title
  const titleClassName = isSelected ? "font-semibold text-primary" : "font-medium text-on-surface"
  return (
    <div className="flex items-start justify-between gap-1">
      <Button
        type="button"
        aria-current={isSelected}
        className="min-w-0 cursor-pointer rounded-shape-xs text-left"
        onClick={(clickEvent) => {
          clickEvent.stopPropagation()
          onSelect()
        }}
      >
        <TruncatedText text={noteLabel} className={`block min-w-0 text-body-md ${titleClassName}`} />
      </Button>
      <div className="flex shrink-0 items-center gap-2">
        <HoverTooltip label="Rename note">
          <Button
            type="button"
            aria-label={`Rename ${noteLabel}`}
            className={`${ROW_ACTION_BUTTON_CLASS_NAME} hover:text-on-surface`}
            onClick={(clickEvent) => {
              clickEvent.stopPropagation()
              nameEditor.startEditing(planNote.plan_note_id, planNote.title)
            }}
          >
            <MaterialIcon size="xs" name="edit" />
          </Button>
        </HoverTooltip>
        <HoverTooltip label="Delete note">
          <Button
            type="button"
            aria-label={`Delete ${noteLabel}`}
            className={`${ROW_ACTION_BUTTON_CLASS_NAME} hover:text-error`}
            onClick={(clickEvent) => {
              clickEvent.stopPropagation()
              onRequestDelete()
            }}
          >
            <MaterialIcon size="xs" name="delete" />
          </Button>
        </HoverTooltip>
      </div>
    </div>
  )
}

// One note in the rail: its name, the start of its text, and the day it last
// changed. A click anywhere on the row opens the note. For the keyboard, the name
// is the button that opens it (`PlanNoteRailItemTitle`); the row itself is not a
// button, because it holds the rename and delete buttons.
function PlanNoteRailItem({ planNote, isSelected, nameEditor, onSelect, onRequestDelete }: PlanNoteRailItemProps) {
  const isEditing = nameEditor.editingId === planNote.plan_note_id
  const itemClassName = isSelected
    ? "border-primary/40 bg-surface-container shadow-raised"
    : "border-transparent bg-surface-container-low/50 hover:border-surface-container-high hover:bg-surface-container"
  return (
    <div
      className={`group relative flex cursor-pointer flex-col gap-1 rounded-shape-sm border p-3 transition-all ${itemClassName}`}
      onClick={onSelect}
    >
      {isEditing ? (
        <PlanNoteNameField nameEditor={nameEditor} />
      ) : (
        <PlanNoteRailItemTitle
          planNote={planNote}
          isSelected={isSelected}
          nameEditor={nameEditor}
          onSelect={onSelect}
          onRequestDelete={onRequestDelete}
        />
      )}
      {planNote.preview_text === "" ? null : (
        <TruncatedText text={planNote.preview_text} maxLines={2} className="text-body-sm text-on-surface-variant" />
      )}
      <span className="text-body-sm text-outline">{updatedDayLabelOf(planNote.updated_at)}</span>
    </div>
  )
}

// The list of a plan's notes beside the open note, built like the session rail:
// a New button on top and one row per note, newest first. Hovering a row shows
// a pencil that renames the note in place, and a bin that asks to delete it.
// The list scrolls inside a fixed height, so many notes never push the editor
// off the screen: 192px while the page is narrow and the rail sits above the
// editor, and 384px once it sits beside it.
export function PlanNoteRail({
  planNotes,
  listErrorMessage,
  selectedNoteId,
  nameEditor,
  creation,
  onSelectNote,
  onCreateNote,
  onRequestDeleteNote,
}: PlanNoteRailProps) {
  return (
    <aside
      aria-label="Notes"
      className="flex flex-col overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-lowest/60"
    >
      <div className="flex flex-col gap-2 border-b border-surface-container-high/50 p-3">
        {/* `aria-disabled` and not `disabled`: a button that becomes disabled loses
            keyboard focus, which would drop to the top of the page while the note is
            created. This one keeps focus and ignores presses meanwhile. */}
        <Button
          type="button"
          aria-disabled={creation.isCreating}
          className="flex h-control-md cursor-pointer items-center justify-center gap-2 rounded-shape-sm border border-primary/30 bg-primary-container/20 px-4 text-label-lg text-primary transition-colors hover:bg-primary-container/30 aria-disabled:cursor-wait aria-disabled:opacity-50"
          onClick={creation.isCreating ? undefined : onCreateNote}
        >
          <MaterialIcon size="md" name="add" />
          {creation.isCreating ? "Adding…" : "New note"}
        </Button>
        {creation.errorMessage === null ? null : <ErrorMessage message={creation.errorMessage} />}
      </div>
      <ScrollArea className="flex max-h-48 flex-col gap-2 p-2 page-medium:max-h-96">
        {planNotes === null && listErrorMessage === null ? (
          <p className="px-2 py-3 text-body-md text-outline">Loading the notes…</p>
        ) : null}
        {listErrorMessage === null ? null : <ErrorMessage message={listErrorMessage} />}
        {(planNotes ?? []).map((planNote) => (
          <PlanNoteRailItem
            key={planNote.plan_note_id}
            planNote={planNote}
            isSelected={planNote.plan_note_id === selectedNoteId}
            nameEditor={nameEditor}
            onSelect={() => onSelectNote(planNote.plan_note_id)}
            onRequestDelete={() => onRequestDeleteNote(planNote)}
          />
        ))}
        {planNotes !== null && planNotes.length === 0 ? (
          <p className="px-2 py-3 text-body-md text-outline">No notes yet.</p>
        ) : null}
      </ScrollArea>
    </aside>
  )
}
