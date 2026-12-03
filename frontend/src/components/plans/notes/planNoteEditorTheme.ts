import type { EditorThemeClasses } from "lexical"

// The class each Lexical node is drawn with. Lexical writes these names onto
// the elements it creates, so the editor's text uses the same type scale,
// colors, and spacing steps as the rest of the app. Text sizes come from the
// Material Design 3 roles in `index.css`, and colors come from tokens.
//
// A checklist item has two classes, one per state, and its box is drawn by the
// `.plan-note-checklist-item` rules in `index.css`, because Lexical gives the
// box no element of its own.
export const planNoteEditorTheme: EditorThemeClasses = {
  paragraph: "mb-2 text-body-lg text-on-surface",
  heading: {
    h1: "mt-4 mb-2 text-headline-sm text-on-surface",
    h2: "mt-4 mb-2 text-title-lg text-on-surface",
    h3: "mt-3 mb-2 text-title-md text-on-surface",
  },
  text: {
    bold: "font-semibold",
    italic: "italic",
    underline: "underline",
  },
  link: "cursor-pointer text-primary underline underline-offset-2 hover:text-primary-fixed-dim",
  list: {
    ul: "mb-2 list-disc pl-6",
    ol: "mb-2 list-decimal pl-6",
    listitem: "text-body-lg text-on-surface",
    nested: {
      listitem: "list-none",
    },
    listitemChecked: "plan-note-checklist-item plan-note-checklist-item-checked",
    listitemUnchecked: "plan-note-checklist-item",
  },
}
