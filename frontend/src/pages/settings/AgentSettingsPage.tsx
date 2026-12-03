import { useEffect, useRef, useState } from "react"
import Skeleton from "react-loading-skeleton"
import { listAgentArchetypes } from "../../api/agentArchetypeClient.ts"
import { errorText, isRequestCancelled } from "../../api/apiClient.ts"
import { updatePersonAgent } from "../../api/personClient.ts"
import type { AgentArchetype, Person } from "../../api/types.ts"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { useReplaceSelectedPerson, useSelectedPerson } from "../../contexts/selectedPersonContext.ts"
import { useDelayedAutoSave } from "../../hooks/useDelayedAutoSave.ts"
import { AgentArchetypeCard, type AgentNameEditor } from "./AgentArchetypeCard.tsx"
import { AgentArchetypePreview } from "./AgentArchetypePreview.tsx"
import { SettingsPageFrame } from "./SettingsPageFrame.tsx"

// Grey cards shown while the list loads, so the page keeps its shape. The
// number only fills the grid; the real cards come from the API.
const LOADING_CARD_COUNT = 6

// The cards from `GET /api/agent-archetypes`, or why they could not be read.
type AgentArchetypeList =
  | { loadStatus: "loading" }
  | { loadStatus: "loaded"; agentArchetypes: AgentArchetype[] }
  | { loadStatus: "failed"; errorMessage: string }

// What the page holds while the person edits. It starts as the saved
// personality and agent name, and `useDelayedAutoSave` sends it two seconds
// after the last change.
type AgentSettingsForm = {
  agentArchetypeId: string
  agentName: string
}

function formFromPerson(person: Person): AgentSettingsForm {
  return { agentArchetypeId: person.agent_archetype_id, agentName: person.agent_name }
}

// `/settings/agent`: the person picks the personality the session assistant
// speaks in, renames the agent, and can try the voice in the preview. There
// is no Save button: `useDelayedAutoSave` sends the picked card and the name
// with `PUT /api/people/{person_id}/agent` two seconds after the last change
// and shows "Changes saved" in the snackbar, so clicking through several
// cards sends only the last one. Picking a card sets the name to that card's
// name, so a name chosen for one personality does not carry over to another.
// The saved person replaces the one in `SelectedPersonContext`, so every session
// shows the new name and avatar, and the next reply uses the new voice and
// name.
export function AgentSettingsPage() {
  const person = useSelectedPerson()
  const replaceSelectedPerson = useReplaceSelectedPerson()
  const [agentArchetypeList, setAgentArchetypeList] = useState<AgentArchetypeList>({ loadStatus: "loading" })
  const [listLoadGeneration, setListLoadGeneration] = useState(0)
  const [form, setForm] = useState<AgentSettingsForm>(() => formFromPerson(person))
  const [isEditingName, setIsEditingName] = useState(false)
  const [draftAgentName, setDraftAgentName] = useState("")
  // Escape closes the name field, and the field then loses focus, which
  // would keep the typed name. This skips that one keep.
  const skipNextNameCommitRef = useRef(false)
  // The name when the field opened. Escape puts it back, because typing has
  // already moved each keystroke into the form.
  const agentNameBeforeEditingRef = useRef("")

  useDelayedAutoSave<AgentSettingsForm>({
    draft: form,
    savedDraft: formFromPerson(person),
    isDraftValid: true,
    saveDraft: async (agentSettingsForm) => {
      const updatedPerson = await updatePersonAgent(person.person_id, {
        agent_archetype_id: agentSettingsForm.agentArchetypeId,
        agent_name: agentSettingsForm.agentName,
      })
      replaceSelectedPerson(updatedPerson)
    },
    failureMessage: "Your agent settings could not be saved.",
  })

  useEffect(() => {
    const abortController = new AbortController()
    listAgentArchetypes(abortController.signal)
      .then((agentArchetypes) => {
        setAgentArchetypeList({ loadStatus: "loaded", agentArchetypes })
      })
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setAgentArchetypeList({
            loadStatus: "failed",
            errorMessage: errorText(error, "The agent personalities could not be loaded."),
          })
        }
      })
    return () => {
      abortController.abort()
    }
  }, [listLoadGeneration])

  function reloadAgentArchetypes() {
    setAgentArchetypeList({ loadStatus: "loading" })
    setListLoadGeneration((generation) => generation + 1)
  }

  // Clicking the card that is already picked changes nothing, so a renamed
  // agent keeps its name.
  function pickAgentArchetype(agentArchetype: AgentArchetype) {
    const isAlreadyPicked = agentArchetype.agent_archetype_id === form.agentArchetypeId
    if (isAlreadyPicked) {
      return
    }
    setIsEditingName(false)
    setForm({ agentArchetypeId: agentArchetype.agent_archetype_id, agentName: agentArchetype.agent_archetype_name })
  }

  function startEditingAgentName() {
    skipNextNameCommitRef.current = false
    agentNameBeforeEditingRef.current = form.agentName
    setDraftAgentName(form.agentName)
    setIsEditingName(true)
  }

  // Every keystroke in the name field goes into the form, so the same 2-second
  // auto-save that covers the personality cards also saves the name while the
  // person types. Before, the name reached the form only when the field lost
  // focus, so a person who typed and waited saw no "Changes saved", and a
  // reload lost the name. A blank name is not put in the form, because the session
  // header needs a name to show.
  function changeDraftAgentName(changedAgentName: string) {
    setDraftAgentName(changedAgentName)
    const trimmedAgentName = changedAgentName.trim()
    if (trimmedAgentName !== "") {
      setForm({ ...form, agentName: trimmedAgentName })
    }
  }

  // Closes the name field. A blank name is not kept: the field closes and the
  // last name that had text stays.
  function commitAgentName() {
    if (skipNextNameCommitRef.current) {
      skipNextNameCommitRef.current = false
      return
    }
    setIsEditingName(false)
    const trimmedAgentName = draftAgentName.trim()
    if (trimmedAgentName === "") {
      return
    }
    setForm({ ...form, agentName: trimmedAgentName })
  }

  function cancelEditingAgentName() {
    skipNextNameCommitRef.current = true
    setIsEditingName(false)
    setForm({ ...form, agentName: agentNameBeforeEditingRef.current })
  }

  const agentNameEditor: AgentNameEditor = {
    agentName: form.agentName,
    isEditing: isEditingName,
    draftName: draftAgentName,
    onStartEditing: startEditingAgentName,
    onDraftNameChange: changeDraftAgentName,
    onCommit: commitAgentName,
    onCancel: cancelEditingAgentName,
  }

  return (
    <SettingsPageFrame
      title="Agent Settings"
      description="Choose the personality and the name of your planning assistant across every session."
    >
      <section className="flex flex-col gap-3">
        <div className="flex items-baseline justify-between gap-2">
          <div>
            <h2 className="text-title-lg text-on-surface">Personality</h2>
            <p className="text-body-lg text-on-surface-variant">
              Choose your assistant's personality. What your assistant checks and suggests stays the same.
            </p>
          </div>
        </div>
        <AgentArchetypeGrid
          agentArchetypeList={agentArchetypeList}
          selectedAgentArchetypeId={form.agentArchetypeId}
          agentNameEditor={agentNameEditor}
          onSelect={pickAgentArchetype}
          onRetryLoad={reloadAgentArchetypes}
        />
      </section>

      {agentArchetypeList.loadStatus === "loaded" ? (
        <SelectedAgentArchetypePreview
          agentArchetypes={agentArchetypeList.agentArchetypes}
          selectedAgentArchetypeId={form.agentArchetypeId}
          agentName={form.agentName}
        />
      ) : null}
    </SettingsPageFrame>
  )
}

type AgentArchetypeGridProps = {
  agentArchetypeList: AgentArchetypeList
  selectedAgentArchetypeId: string
  // Handed to the selected card only.
  agentNameEditor: AgentNameEditor
  onSelect: (agentArchetype: AgentArchetype) => void
  onRetryLoad: () => void
}

// The three-column grid of cards, or grey placeholders while the list loads,
// or the load error with a Retry button.
function AgentArchetypeGrid({
  agentArchetypeList,
  selectedAgentArchetypeId,
  agentNameEditor,
  onSelect,
  onRetryLoad,
}: AgentArchetypeGridProps) {
  if (agentArchetypeList.loadStatus === "failed") {
    return <ErrorMessage message={agentArchetypeList.errorMessage} onRetry={onRetryLoad} />
  }
  const gridClassName = "layout-grid *:col-span-4"
  if (agentArchetypeList.loadStatus === "loading") {
    const loadingCardNumbers = Array.from({ length: LOADING_CARD_COUNT }, (_, index) => index + 1)
    return (
      <div className={gridClassName} aria-busy="true">
        {loadingCardNumbers.map((loadingCardNumber) => (
          <Skeleton key={loadingCardNumber} height={168} borderRadius={12} />
        ))}
      </div>
    )
  }
  return (
    <div role="radiogroup" aria-label="Agent archetype" className={gridClassName}>
      {agentArchetypeList.agentArchetypes.map((agentArchetype) => {
        const isSelected = agentArchetype.agent_archetype_id === selectedAgentArchetypeId
        return (
          <AgentArchetypeCard
            key={agentArchetype.agent_archetype_id}
            agentArchetype={agentArchetype}
            isSelected={isSelected}
            agentNameEditor={isSelected ? agentNameEditor : undefined}
            onSelect={onSelect}
          />
        )
      })}
    </div>
  )
}

type SelectedAgentArchetypePreviewProps = {
  agentArchetypes: AgentArchetype[]
  selectedAgentArchetypeId: string
  agentName: string
}

// The preview box for the card picked in the draft, under the draft agent
// name. Nothing is shown when the picked id is not in the list, which can
// only happen if a personality was removed from the database while the page
// was open.
function SelectedAgentArchetypePreview({
  agentArchetypes,
  selectedAgentArchetypeId,
  agentName,
}: SelectedAgentArchetypePreviewProps) {
  const selectedAgentArchetype = agentArchetypes.find(
    (agentArchetype) => agentArchetype.agent_archetype_id === selectedAgentArchetypeId,
  )
  if (selectedAgentArchetype === undefined) {
    return null
  }
  return <AgentArchetypePreview selectedAgentArchetype={selectedAgentArchetype} agentName={agentName} />
}
