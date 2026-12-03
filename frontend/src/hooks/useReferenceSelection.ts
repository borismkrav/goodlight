import { useState } from "react"
import { useCloseOnEscape } from "./useCloseOnEscape.ts"

// What the tiles of the Moodboard tab need to know about select mode: whether it
// is on, which pictures are selected, and how to select or deselect one. The
// tab passes this one object down to the tiles, so they do not each take three props.
export type ReferenceSelection = {
  isSelecting: boolean
  selectedReferenceIds: string[]
  toggleReference: (planReferenceId: string) => void
}

// Select mode of the Moodboard tab: while it is on, pressing a picture selects
// or deselects it, and the selected pictures can be dragged into a folder
// together or deleted together.
//
// `existingReferenceIds` is every picture on the board. A selected picture that
// is no longer on the board (it was just deleted) is dropped from the selection
// when it is read, so the count shown to the person never includes a picture
// that is gone. Turning select mode off forgets the selection, so the next time
// it is turned on nothing is selected, and Escape turns it off.
// `replaceSelectedReferences` sets the whole selection at once, which is how
// "Select all" and "Deselect all" work.
export function useReferenceSelection(existingReferenceIds: string[]) {
  const [isSelecting, setIsSelecting] = useState(false)
  const [chosenReferenceIds, setChosenReferenceIds] = useState<string[]>([])

  // An Escape that already closed a dropdown or a panel is not a request to
  // leave select mode, which `useCloseOnEscape` already skips.
  useCloseOnEscape({
    isActive: isSelecting,
    onClose: () => {
      setIsSelecting(false)
      setChosenReferenceIds([])
    },
  })

  // Select mode ends by itself when the last picture is gone, so it is not
  // still on when the next picture is uploaded.
  const isSelectModeOn = isSelecting && existingReferenceIds.length > 0
  const selectedReferenceIds = isSelectModeOn
    ? chosenReferenceIds.filter((chosenReferenceId) => existingReferenceIds.includes(chosenReferenceId))
    : []

  function startSelecting() {
    setIsSelecting(true)
  }

  function stopSelecting() {
    setIsSelecting(false)
    setChosenReferenceIds([])
  }

  function toggleReference(planReferenceId: string) {
    setChosenReferenceIds((currentIds) =>
      currentIds.includes(planReferenceId)
        ? currentIds.filter((currentId) => currentId !== planReferenceId)
        : [...currentIds, planReferenceId],
    )
  }

  const selection: ReferenceSelection = { isSelecting: isSelectModeOn, selectedReferenceIds, toggleReference }
  return { selection, startSelecting, stopSelecting, replaceSelectedReferences: setChosenReferenceIds }
}
