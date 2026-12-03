import { apiClient } from "./apiClient.ts"
import type { AgentArchetype, AgentArchetypePreviewReply } from "./types.ts"

// The personality routes the Agent settings page calls: the list of cards,
// and the preview that asks Claude to answer one typed message in a chosen
// voice. Saving the person's pick and agent name is `updatePersonAgent` in
// `personClient.ts`, because it changes the person.

export async function listAgentArchetypes(signal?: AbortSignal): Promise<AgentArchetype[]> {
  const response = await apiClient.get<AgentArchetype[]>("/agent-archetypes", { signal })
  return response.data
}

// The preview is a real Claude call, so it can take a few seconds. Nothing is
// stored and the reply belongs to no session. `agentName` is the name on screen,
// saved or not, so Claude answers under the name the person is trying out.
export async function writeAgentArchetypePreviewReply(
  agentArchetypeId: string,
  agentName: string,
  message: string,
  signal?: AbortSignal,
): Promise<string> {
  const response = await apiClient.post<AgentArchetypePreviewReply>(
    `/agent-archetypes/${agentArchetypeId}/preview-reply`,
    { agent_name: agentName, message },
    { signal },
  )
  return response.data.reply_text
}
