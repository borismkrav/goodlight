import { useEffect, useRef, useState, type FormEvent } from "react"
import { writeAgentArchetypePreviewReply } from "../../api/agentArchetypeClient.ts"
import { errorText, isRequestCancelled } from "../../api/apiClient.ts"
import type { AgentArchetype } from "../../api/types.ts"
import { Button } from "../../components/Button.tsx"
import { ErrorMessage } from "../../components/ErrorMessage.tsx"
import { MarkdownText } from "../../components/MarkdownText.tsx"
import { MaterialIcon } from "../../components/MaterialIcon.tsx"

// The message in the box when the page opens, so the person can press Run
// Preview once and hear a voice without thinking of a question first.
const EXAMPLE_PREVIEW_MESSAGE = "Should we shift the rooftop swimwear look to sunset?"

// A reply is kept with the personality and agent name it was written for.
// When the person picks another card or renames the agent, the old reply is
// no longer shown, because it would be labeled with the new name but written
// in the old voice or under the old name.
type PreviewReply = {
  agentArchetypeId: string
  agentName: string
  replyText: string
}

type AgentArchetypePreviewProps = {
  selectedAgentArchetype: AgentArchetype
  // The agent name in the page's draft, saved or not.
  agentName: string
}

// The preview box under the cards. The person types any message and Run
// Preview sends it with
// `POST /api/agent-archetypes/{agent_archetype_id}/preview-reply`, which asks
// Claude to answer in the voice of the card selected on screen, under the
// agent name on screen, so the person can try both before saving. Nothing is
// stored and no session is created. Until a reply arrives, the bubble shows the
// personality's sample line from the API.
export function AgentArchetypePreview({ selectedAgentArchetype, agentName }: AgentArchetypePreviewProps) {
  const [previewMessage, setPreviewMessage] = useState(EXAMPLE_PREVIEW_MESSAGE)
  const [previewReply, setPreviewReply] = useState<PreviewReply | null>(null)
  const [isRunning, setIsRunning] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const runningRequestRef = useRef<AbortController | null>(null)

  // Leaving the page cancels a preview that is still running, so its reply
  // does not try to update a page that is gone.
  useEffect(() => {
    return () => {
      runningRequestRef.current?.abort()
    }
  }, [])

  const isMessageBlank = previewMessage.trim() === ""
  const hasReplyForSelectedArchetype =
    previewReply !== null &&
    previewReply.agentArchetypeId === selectedAgentArchetype.agent_archetype_id &&
    previewReply.agentName === agentName

  async function runPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isMessageBlank || isRunning) {
      return
    }
    const agentArchetypeId = selectedAgentArchetype.agent_archetype_id
    const abortController = new AbortController()
    runningRequestRef.current = abortController
    setIsRunning(true)
    setErrorMessage(null)
    try {
      const replyText = await writeAgentArchetypePreviewReply(
        agentArchetypeId,
        agentName,
        previewMessage.trim(),
        abortController.signal,
      )
      setPreviewReply({ agentArchetypeId, agentName, replyText })
    } catch (error: unknown) {
      if (!isRequestCancelled(error)) {
        setErrorMessage(errorText(error, "The preview could not be written."))
      }
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <section className="flex flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-lowest p-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <MaterialIcon size="md" name="terminal" className="text-primary" />
          <h3 className="text-label-lg font-medium text-on-surface">Try This Voice</h3>
        </div>
      </div>
      <form onSubmit={(event) => void runPreview(event)} className="flex flex-col gap-3 page-medium:flex-row">
        <input
          type="text"
          aria-label="Message for the preview"
          placeholder="Ask your assistant something"
          value={previewMessage}
          maxLength={1000}
          onChange={(event) => setPreviewMessage(event.target.value)}
          className="w-full flex-1 rounded-shape-sm border border-surface-container-high bg-surface-container px-4 py-2 text-body-md text-on-surface placeholder:text-outline focus:ring-1 focus:ring-primary focus:outline-none"
        />
        <Button
          type="submit"
          disabled={isMessageBlank || isRunning}
          className="flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-shape-sm bg-primary-container px-4 h-control-md text-label-lg font-semibold text-on-primary-container transition-all enabled:hover:bg-surface-tint enabled:active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isRunning ? (
            <MaterialIcon size="sm" name="progress_activity" className="animate-spin" />
          ) : (
            <MaterialIcon size="sm" name="send" />
          )}
          <span>{isRunning ? "Running…" : "Preview"}</span>
        </Button>
      </form>
      <div
        aria-live="polite"
        className={`flex items-start gap-3 rounded-shape-sm bg-surface-container p-4 transition-all duration-long ${
          isRunning ? "scale-[0.99] opacity-40" : ""
        }`}
      >
        <span className="mt-1 h-8 w-8 shrink-0 overflow-hidden rounded-full bg-surface-container-high ring-1 ring-primary/40">
          <img src={selectedAgentArchetype.avatar_path} alt="" className="h-full w-full object-cover" />
        </span>
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <span className="text-label-md font-semibold text-primary">{agentName}</span>
            <span className="text-label-md text-outline">{hasReplyForSelectedArchetype ? "Just now" : "Sample line"}</span>
          </div>
          {hasReplyForSelectedArchetype ? (
            <MarkdownText text={previewReply.replyText} textClassName="text-body-md text-on-surface" />
          ) : (
            <p className="text-body-md leading-relaxed whitespace-pre-line text-on-surface">
              {`“${selectedAgentArchetype.sample_quote}”`}
            </p>
          )}
        </div>
      </div>
      {errorMessage === null ? null : <ErrorMessage message={errorMessage} />}
    </section>
  )
}
