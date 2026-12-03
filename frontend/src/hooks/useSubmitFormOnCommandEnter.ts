import { useEffect } from "react"

type KeyPress = Pick<KeyboardEvent, "key" | "metaKey" | "ctrlKey" | "shiftKey" | "altKey" | "repeat" | "isComposing">

// True for Command+Enter on a Mac and Ctrl+Enter on Windows and Linux, and
// false for any other key press. Shift and Alt must be up so Command+Shift+Enter
// stays free for other uses. A held-down key (`repeat`) and an Enter that
// confirms an input method's composition (`isComposing`, such as picking a
// Japanese word) are ignored, so neither sends a form twice or by accident.
export function isSubmitShortcut(keyPress: KeyPress): boolean {
  const hasCommandOrControl = keyPress.metaKey || keyPress.ctrlKey
  const hasOtherModifier = keyPress.shiftKey || keyPress.altKey
  return keyPress.key === "Enter" && hasCommandOrControl && !hasOtherModifier && !keyPress.repeat && !keyPress.isComposing
}

// The elements the shortcut searches for its button, nearest one first: a
// `<form>`, or any element marked `data-submit-scope`. The mark is for an area
// that cannot be a `<form>`, such as the plan description editor, whose link
// field is already a form of its own (a form inside a form is invalid HTML, and
// submitting the inner one would also submit the outer one).
const SUBMIT_SCOPE_SELECTOR = "form, [data-submit-scope]"

// The buttons the shortcut presses: a button written with `type="submit"`, or
// one marked `data-submit-button` when it sits in a `data-submit-scope` area
// and so cannot be a submit button. A Cancel button or a dropdown's trigger
// button, which are `type="button"` with no mark, is never picked.
const SUBMIT_BUTTON_SELECTOR = 'button[type="submit"], button[data-submit-button]'

// Finds the Save, OK or Add button of the form (or marked area) the focus is in.
function findSubmitButtonAround(focusedElement: EventTarget | null): HTMLButtonElement | null {
  if (!(focusedElement instanceof Element)) {
    return null
  }
  const submitScope = focusedElement.closest(SUBMIT_SCOPE_SELECTOR)
  return submitScope?.querySelector<HTMLButtonElement>(SUBMIT_BUTTON_SELECTOR) ?? null
}

// Makes Command+Enter (Ctrl+Enter on Windows and Linux) press the Save button
// of the form the person is typing in, from any field or control inside it, so
// they can finish a note without reaching for the mouse. In a text area a plain
// Enter must keep adding a new line, so a shortcut is the only keyboard way to
// send it.
//
// It listens once on the whole document, so every form and dialog in the app,
// including ones added later, gets the shortcut without any code of its own.
// An area that cannot be a form opts in with `data-submit-scope` on the area
// and `data-submit-button` on its Save button.
//
// It clicks the Save button and does not call `form.requestSubmit()`, so a
// disabled Save button (a required field is empty, or a save is still
// running) ignores the shortcut exactly as it ignores a mouse click, and the
// form's own `onSubmit` rules stay the only place that decides whether to save.
//
// The listener runs in the capture phase (before the focused element sees the
// key) and stops the event. Without that, the rich text editor, which adds a
// paragraph on every Enter, would insert one more line just before the form
// sends.
export function useSubmitFormOnCommandEnter() {
  useEffect(() => {
    function clickSubmitButtonOnShortcut(keyEvent: KeyboardEvent) {
      if (!isSubmitShortcut(keyEvent)) {
        return
      }
      const submitButton = findSubmitButtonAround(keyEvent.target)
      if (submitButton === null) {
        return
      }
      keyEvent.preventDefault()
      keyEvent.stopPropagation()
      submitButton.click()
    }
    document.addEventListener("keydown", clickSubmitButtonOnShortcut, { capture: true })
    return () => document.removeEventListener("keydown", clickSubmitButtonOnShortcut, { capture: true })
  }, [])
}
