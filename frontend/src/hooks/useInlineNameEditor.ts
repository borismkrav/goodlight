import { useRef, useState } from "react"
import { errorText } from "../api/apiClient.ts"

type InlineNameEditorOptions<SavedItem> = {
  // The name stored for an item right now, or null when the item is unknown.
  nameForId: (itemId: string) => string | null
  // Sends the new name to the server and returns the stored item.
  saveName: (itemId: string, name: string) => Promise<SavedItem>
  // Called with the stored item after a successful save.
  onSaved: (savedItem: SavedItem) => void
  saveFailureMessage: string
}

// The edit-in-place behavior shared by plan titles and session names: one item is
// edited at a time, Enter or leaving the field saves, Escape cancels, a blank
// or unchanged name closes the editor without a request, and a failed save
// keeps the editor open with an error. Plans and sessions each wrap this hook, so
// the behavior is written once.
export function useInlineNameEditor<SavedItem>({
  nameForId,
  saveName,
  onSaved,
  saveFailureMessage,
}: InlineNameEditorOptions<SavedItem>) {
  const [editingId, setEditingId] = useState<string | null>(null)
  const [draftName, setDraftName] = useState("")
  const [nameSaveError, setNameSaveError] = useState<string | null>(null)
  const skipNextBlur = useRef(false)
  const saveInFlight = useRef(false)

  function startEditing(itemId: string, currentName: string) {
    skipNextBlur.current = false
    setEditingId(itemId)
    setDraftName(currentName)
    setNameSaveError(null)
  }

  function cancel() {
    skipNextBlur.current = true
    setEditingId(null)
    setNameSaveError(null)
  }

  async function save() {
    if (skipNextBlur.current) {
      skipNextBlur.current = false
      return
    }
    if (saveInFlight.current || editingId === null) {
      return
    }
    const currentName = nameForId(editingId)
    if (currentName === null) {
      return
    }
    const trimmedName = draftName.trim()
    const nameIsUnchanged = trimmedName === currentName
    if (trimmedName.length === 0 || nameIsUnchanged) {
      cancel()
      return
    }
    saveInFlight.current = true
    skipNextBlur.current = true
    try {
      const savedItem = await saveName(editingId, trimmedName)
      onSaved(savedItem)
      setEditingId(null)
      setNameSaveError(null)
    } catch (error: unknown) {
      skipNextBlur.current = false
      setNameSaveError(errorText(error, saveFailureMessage))
    } finally {
      saveInFlight.current = false
    }
  }

  return { editingId, draftName, nameSaveError, setDraftName, startEditing, save, cancel }
}
