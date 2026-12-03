import { LexicalComposer, type InitialConfigType } from "@lexical/react/LexicalComposer"
import { ContentEditable } from "@lexical/react/LexicalContentEditable"
import { LexicalErrorBoundary } from "@lexical/react/LexicalErrorBoundary"
import { ListPlugin } from "@lexical/react/LexicalListPlugin"
import { RichTextPlugin } from "@lexical/react/LexicalRichTextPlugin"
import type { NoteEditorState } from "../../../api/planNoteTypes.ts"
import { planNoteEditorNodes } from "./planNoteEditorNodes.ts"
import { planNoteEditorTheme } from "./planNoteEditorTheme.ts"

type ReadOnlyRichTextProps = {
  // The saved editor state to draw, as `PlanRichTextEditor` reported it.
  editorState: NoteEditorState
  ariaLabel: string
}

// A saved editor state drawn by Lexical with editing turned off. Lexical reads
// the state and writes the same headings, lists, checklists and links the
// person sees in the editor, with the same `planNoteEditorTheme` classes, so a
// text looks the same on the screen and in the PDF.
export function ReadOnlyRichText({ editorState, ariaLabel }: ReadOnlyRichTextProps) {
  const initialConfig: InitialConfigType = {
    namespace: "ReadOnlyRichText",
    nodes: planNoteEditorNodes,
    theme: planNoteEditorTheme,
    editable: false,
    editorState: JSON.stringify(editorState),
    onError: (error: Error) => {
      console.error("A saved text could not be drawn.", error)
    },
  }
  return (
    <LexicalComposer initialConfig={initialConfig}>
      <RichTextPlugin
        contentEditable={<ContentEditable aria-label={ariaLabel} className="text-body-lg text-on-surface outline-none" />}
        ErrorBoundary={LexicalErrorBoundary}
      />
      <ListPlugin />
    </LexicalComposer>
  )
}
