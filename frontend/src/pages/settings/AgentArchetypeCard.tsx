import type { AgentArchetype } from "../../api/types.ts"
import { Button } from "../../components/Button.tsx"
import { HoverTooltip } from "../../components/HoverTooltip.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"
import { InlineNameInput } from "../../components/PlanTitle.tsx"
import { TruncatedText } from "../../components/TruncatedText.tsx"
import { stopRowKeyDown } from "../../components/stopRowClick.ts"

// The longest agent name the API accepts (`AgentName` on the server), so the
// field stops there instead of letting the save fail.
const MAX_AGENT_NAME_LENGTH = 40

// What the selected card needs to show and rename the agent. Only the
// selected card gets one, so only that card shows the pencil.
export type AgentNameEditor = {
  // The agent name in the page's unsaved draft.
  agentName: string
  isEditing: boolean
  // The text in the field while it is open.
  draftName: string
  onStartEditing: () => void
  onDraftNameChange: (draftName: string) => void
  // Enter or leaving the field: keep the typed name in the draft.
  onCommit: () => void
  // Escape: close the field and keep the name it had.
  onCancel: () => void
}

type AgentArchetypeCardProps = {
  agentArchetype: AgentArchetype
  isSelected: boolean
  // Present on the selected card only.
  agentNameEditor?: AgentNameEditor
  onSelect: (agentArchetype: AgentArchetype) => void
}

// One personality on the Agent settings page: the avatar, name, tagline,
// trait chips, and the sample line, all from `GET /api/agent-archetypes`.
// The long description is left off so the cards stay short and the whole
// grid fits on screen; the tagline and traits say enough to choose. The whole
// card is one radio button, so a click anywhere picks it and a keyboard user
// can tab to it and press Enter or Space. The selected card gets the amber ring
// and shows the agent name from the draft, with a pencil on hover to rename it.
// The ring is the only visible selection cue; the card's `aria-checked` still
// tells screen readers which card is picked. The card is a `div` with
// `role="radio"`, not a `<button>`, because the pencil button and the name
// field sit inside it, and HTML does not allow a button or an input inside a
// button.
export function AgentArchetypeCard({
  agentArchetype,
  isSelected,
  agentNameEditor,
  onSelect,
}: AgentArchetypeCardProps) {
  const isEditingName = agentNameEditor?.isEditing ?? false

  return (
    <div
      role="radio"
      aria-checked={isSelected}
      tabIndex={isEditingName ? -1 : 0}
      onClick={() => onSelect(agentArchetype)}
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Enter" || keyEvent.key === " ") {
          keyEvent.preventDefault()
          onSelect(agentArchetype)
        }
      }}
      className={`group flex min-h-42 cursor-pointer flex-col justify-between rounded-shape-md p-4 text-left transition-all duration-medium ${
        isSelected
          ? "border border-transparent bg-surface-container shadow-raised ring-2 ring-primary/80"
          : "border border-surface-container-high bg-surface-container-low hover:border-outline-variant/60 hover:bg-surface-container"
      }`}
    >
      <span className="flex items-start gap-4">
        <span
          className={`h-16 w-16 shrink-0 overflow-hidden rounded-full bg-surface-container-high shadow-raised ${
            isSelected ? "ring-2 ring-primary" : "ring-1 ring-surface-container-highest"
          }`}
        >
          <img
            src={agentArchetype.avatar_path}
            alt=""
            className="h-full w-full object-cover transition-transform duration-medium group-hover:scale-105"
          />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="flex items-center justify-between gap-1">
            {agentNameEditor === undefined ? (
              <TruncatedText
                text={agentArchetype.agent_archetype_name}
                className="text-title-md font-semibold text-on-surface"
              />
            ) : (
              <AgentNameField agentNameEditor={agentNameEditor} />
            )}
          </span>
          <TruncatedText text={agentArchetype.tagline} className="text-body-md font-medium text-primary" />
          <span className="mt-3 flex flex-wrap gap-2">
            {agentArchetype.traits.map((trait) => (
              <span
                key={trait}
                className="rounded-shape-xs bg-surface-container-highest/60 px-2 py-1 text-label-md text-on-surface-variant"
              >
                {trait}
              </span>
            ))}
          </span>
        </span>
      </span>
      <span className="mt-3 flex items-end justify-between gap-3 border-t border-surface-container-highest/60 pt-3">
        <TruncatedText
          text={`“${agentArchetype.sample_quote}”`}
          maxLines={2}
          className="text-body-md text-outline italic"
        />
      </span>
    </div>
  )
}

// The agent name on the selected card. It shows the draft name with a
// pencil that appears while the pointer is over the name, the same way plan
// titles and session names are renamed. The pencil opens `InlineNameInput`,
// which keeps its clicks and key presses to itself, so typing a space does
// not pick the card.
function AgentNameField({ agentNameEditor }: { agentNameEditor: AgentNameEditor }) {
  if (agentNameEditor.isEditing) {
    return (
      <span className="block min-w-0 flex-1">
        <InlineNameInput
          ariaLabel="Agent name"
          className="text-title-md font-semibold"
          maxLength={MAX_AGENT_NAME_LENGTH}
          draftName={agentNameEditor.draftName}
          onDraftNameChange={agentNameEditor.onDraftNameChange}
          onSave={agentNameEditor.onCommit}
          onCancel={agentNameEditor.onCancel}
        />
      </span>
    )
  }
  return (
    <span className="group/name flex min-w-0 items-center gap-1">
      <TruncatedText text={agentNameEditor.agentName} className="text-title-md font-semibold text-on-surface" />
      <HoverTooltip label="Rename your agent">
        <Button
          type="button"
          aria-label={`Rename ${agentNameEditor.agentName}`}
          className="shrink-0 rounded-shape-xs p-1 text-outline opacity-0 transition-opacity group-hover/name:opacity-100 focus-visible:opacity-100 hover:text-on-surface"
          onClick={(clickEvent) => {
            clickEvent.stopPropagation()
            agentNameEditor.onStartEditing()
          }}
          onKeyDown={stopRowKeyDown}
        >
          <MaterialIcon size="sm" name="edit" />
        </Button>
      </HoverTooltip>
    </span>
  )
}
