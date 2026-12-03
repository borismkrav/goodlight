// Stops a click or key press inside a row, card, or menu from also acting on
// the plan or gear card that surrounds it.
export function stopRowClick(event: { preventDefault: () => void; stopPropagation: () => void }) {
  event.preventDefault()
  event.stopPropagation()
}

// Stops a key press on a control inside a row, card, or menu from also acting
// on the row around it, where Enter or Space would open the plan or the note.
// Escape is let through. Menus and dialogs close on Escape through listeners on
// the document (`useCloseOnEscape`), and a stopped Escape never reaches them: a
// keyboard user with focus on one of these controls could not close the menu or
// the dialog it sits in.
export function stopRowKeyDown(keyEvent: { key: string; stopPropagation: () => void }) {
  if (keyEvent.key === "Escape") {
    return
  }
  keyEvent.stopPropagation()
}
