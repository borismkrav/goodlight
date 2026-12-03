import { useEffect, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import { listParticipants } from "../api/participantClient.ts"
import type { Participant } from "../api/participantTypes.ts"
import { subscribeToParticipantChanges } from "../participantChanges.ts"

const LOAD_FAILURE_MESSAGE = "The contacts could not be loaded."

// The person's contacts, archived ones included, and the sentence to show when
// loading failed. It loads when the screen mounts, and again whenever another
// screen creates, edits, archives, or deletes a contact (see
// `participantChanges.ts`). `participants` is null until the first load ends, so
// a screen can draw a loading state instead of an empty list. Each screen
// filters the list itself: the Contacts page hides archived contacts behind a
// switch, and the People tab's picker leaves them out.
export function useParticipants() {
  const [participants, setParticipants] = useState<Participant[] | null>(null)
  const [loadErrorMessage, setLoadErrorMessage] = useState<string | null>(null)
  const [loadGeneration, setLoadGeneration] = useState(0)

  useEffect(() => {
    return subscribeToParticipantChanges(() => {
      setLoadGeneration((generation) => generation + 1)
    })
  }, [])

  useEffect(() => {
    const abortController = new AbortController()
    listParticipants(abortController.signal)
      .then((loadedParticipants) => {
        setParticipants(loadedParticipants)
        setLoadErrorMessage(null)
      })
      .catch((error: unknown) => {
        if (!isRequestCancelled(error)) {
          setLoadErrorMessage(errorText(error, LOAD_FAILURE_MESSAGE))
        }
      })
    return () => {
      abortController.abort()
    }
  }, [loadGeneration])

  return { participants, loadErrorMessage }
}

// The number the left nav shows next to Contacts: the contacts that are not
// archived. Null while it loads or when loading failed, so the nav shows no
// number instead of a wrong one.
export function useActiveParticipantCount(): number | null {
  const { participants } = useParticipants()
  if (participants === null) {
    return null
  }
  return participants.filter((participant) => !participant.is_archived).length
}
