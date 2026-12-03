import type { NoteEditorState } from "../../../api/planNoteTypes.ts"
import { Button } from "../../Button.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { ReadOnlyRichText } from "../notes/ReadOnlyRichText.tsx"

type PlanDescriptionViewProps = {
  // The saved description, or null while the plan has none.
  descriptionJson: NoteEditorState | null
  onStartEditing: () => void
}

// The description in view mode: its text with a pencil that opens edit mode, or
// an "Add a description" button when the plan has none.
export function PlanDescriptionView({ descriptionJson, onStartEditing }: PlanDescriptionViewProps) {
  if (descriptionJson === null) {
    return (
      <Button
        type="button"
        className="flex h-control-md w-full cursor-pointer items-center justify-center gap-2 rounded-shape-md border border-dashed border-outline-variant px-4 text-label-lg text-on-surface-variant transition-colors hover:border-primary/50 hover:bg-primary-container/10 hover:text-primary"
        onClick={onStartEditing}
      >
        <MaterialIcon size="md" name="edit_note" />
        Add a description
      </Button>
    )
  }

  return (
    <div className="flex items-start gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-low px-5 py-4">
      <div className="min-w-0 flex-1">
        <ReadOnlyRichText editorState={descriptionJson} ariaLabel="Plan description" />
      </div>
      <HoverTooltip label="Edit the description">
        <Button
          type="button"
          aria-label="Edit the description"
          className="shrink-0 cursor-pointer rounded-shape-xs p-1 text-outline transition-colors hover:text-on-surface"
          onClick={onStartEditing}
        >
          <MaterialIcon size="sm" name="edit" />
        </Button>
      </HoverTooltip>
    </div>
  )
}
