import { autoLinkUrlMatcher } from "@lexical/link"
import {
  BOLD_ITALIC_STAR,
  BOLD_ITALIC_UNDERSCORE,
  BOLD_STAR,
  BOLD_UNDERSCORE,
  CHECK_LIST,
  HEADING,
  ITALIC_STAR,
  ITALIC_UNDERSCORE,
  LINK,
  ORDERED_LIST,
  UNORDERED_LIST,
  type ElementTransformer,
  type Transformer,
} from "@lexical/markdown"
import { AutoLinkPlugin } from "@lexical/react/LexicalAutoLinkPlugin"
import { CheckListPlugin } from "@lexical/react/LexicalCheckListPlugin"
import { ClickableLinkPlugin } from "@lexical/react/LexicalClickableLinkPlugin"
import { LexicalComposer, type InitialConfigType } from "@lexical/react/LexicalComposer"
import { useLexicalComposerContext } from "@lexical/react/LexicalComposerContext"
import { ContentEditable } from "@lexical/react/LexicalContentEditable"
import { LexicalErrorBoundary } from "@lexical/react/LexicalErrorBoundary"
import { HistoryPlugin } from "@lexical/react/LexicalHistoryPlugin"
import { LinkPlugin } from "@lexical/react/LexicalLinkPlugin"
import { ListPlugin } from "@lexical/react/LexicalListPlugin"
import { MarkdownShortcutPlugin } from "@lexical/react/LexicalMarkdownShortcutPlugin"
import { OnChangePlugin } from "@lexical/react/LexicalOnChangePlugin"
import { RichTextPlugin } from "@lexical/react/LexicalRichTextPlugin"
import { $getRoot, type EditorState } from "lexical"
import { useEffect, useState, type ReactNode } from "react"
import type { NoteEditorState } from "../../../api/planNoteTypes.ts"
import { EditorCharacterCounter } from "./EditorCharacterCounter.tsx"
import { PlanNoteToolbar } from "./PlanNoteToolbar.tsx"
import { isNoteLinkAddress } from "./planNoteLinkRules.ts"
import { planNoteEditorNodes } from "./planNoteEditorNodes.ts"
import { planNoteEditorTheme } from "./planNoteEditorTheme.ts"

// The Markdown shortcuts the editor understands: `#`, `##` and `###` for
// headings, `-` and `1.` for lists, `[]` for a checklist, `**bold**`, `*italic*`,
// and `[text](address)` for a link. The list is written out, and is not the
// plugin's default list, because the default one also builds quotes and code
// blocks, which the editor has no node for. `HEADING` is copied with a pattern
// that stops at three `#`, so the editor never makes a heading the toolbar
// cannot show.
const HEADING_ONE_TO_THREE: ElementTransformer = { ...HEADING, regExp: /^(#{1,3})\s/ }

const RICH_TEXT_MARKDOWN_TRANSFORMERS: Transformer[] = [
  HEADING_ONE_TO_THREE,
  UNORDERED_LIST,
  ORDERED_LIST,
  CHECK_LIST,
  BOLD_ITALIC_STAR,
  BOLD_ITALIC_UNDERSCORE,
  BOLD_STAR,
  BOLD_UNDERSCORE,
  ITALIC_STAR,
  ITALIC_UNDERSCORE,
  LINK,
]

type PlanRichTextEditorProps = {
  // Lexical's name for this editor. Two editors on one page need different names.
  namespace: string
  // The saved editor state to start from, or null for one empty paragraph.
  initialEditorState: NoteEditorState | null
  ariaLabel: string
  // The words shown while the editor is empty.
  placeholder: string
  // A `min-h-*` class that sets how tall the empty writing area is.
  minHeightClassName: string
  // The most plain-text characters the server accepts for this editor, shown as
  // the counter at the bottom left of the editor's box.
  maxCharacters: number
  // Extra classes for the editor's box, such as `shadow-raised`.
  cardClassName?: string
  // Content the caller puts at the bottom right of the box, beside the counter,
  // such as the save status or the Save button. The editor draws the row, its
  // top border and its padding, so this is only the content. It is null for an
  // editor with nothing there.
  footer?: ReactNode
  // Called after every change with the whole editor state and its plain text.
  onContentChange: (contentJson: NoteEditorState, contentText: string) => void
  // True to put the keyboard focus in the writing area when the editor opens,
  // as after New note, so what the person types next goes into the note.
  isFocusedOnOpen?: boolean
}

// Puts the keyboard focus in the writing area once, when the editor opens.
function FocusOnOpenPlugin() {
  const [editor] = useLexicalComposerContext()
  useEffect(() => {
    editor.focus()
  }, [editor])
  return null
}

// The rich-text editor a plan's notes, its description and a contact's notes
// share: a bordered box holding the formatting toolbar, the writing area and the
// bottom row (a counter of the characters used out of the server's limit on the
// left, the caller's `footer` on the right), and the plugins for headings,
// lists, checklists, links and Markdown shortcuts. It reports every change and stores nothing, so
// each caller decides when to save (a note saves as the person types, the
// description saves when Save is pressed). Lexical reads the saved state only
// once, when the editor is created, so a caller that wants to start over from
// another state gives this component a new `key`. `editorState` is left out
// when `initialEditorState` is null, so Lexical starts with one empty paragraph.
export function PlanRichTextEditor({
  namespace,
  initialEditorState,
  ariaLabel,
  placeholder,
  minHeightClassName,
  maxCharacters,
  cardClassName = "",
  footer = null,
  onContentChange,
  isFocusedOnOpen = false,
}: PlanRichTextEditorProps) {
  const [initialConfig] = useState<InitialConfigType>(() => ({
    namespace,
    nodes: planNoteEditorNodes,
    theme: planNoteEditorTheme,
    editorState: initialEditorState === null ? undefined : JSON.stringify(initialEditorState),
    onError: (error: Error) => {
      console.error("The rich-text editor failed.", error)
    },
  }))

  function sendContentToCaller(editorState: EditorState) {
    const contentText = editorState.read(() => $getRoot().getTextContent())
    onContentChange({ ...editorState.toJSON() }, contentText)
  }

  return (
    <LexicalComposer initialConfig={initialConfig}>
      <div
        className={`flex flex-col overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-low ${cardClassName}`}
      >
        <PlanNoteToolbar />
        <div className="relative">
          <RichTextPlugin
            contentEditable={
              <ContentEditable
                aria-label={ariaLabel}
                className={`${minHeightClassName} px-5 py-4 text-body-lg text-on-surface outline-none`}
              />
            }
            placeholder={<p className="pointer-events-none absolute top-4 left-5 text-body-lg text-outline">{placeholder}</p>}
            ErrorBoundary={LexicalErrorBoundary}
          />
        </div>
        <div className="flex items-center justify-between gap-3 border-t border-surface-container-high/60 px-4 py-2">
          <EditorCharacterCounter maxCharacters={maxCharacters} />
          {footer}
        </div>
      </div>
      <HistoryPlugin />
      <ListPlugin />
      <CheckListPlugin />
      <LinkPlugin validateUrl={isNoteLinkAddress} />
      <AutoLinkPlugin matchers={[autoLinkUrlMatcher]} />
      <ClickableLinkPlugin newTab />
      <MarkdownShortcutPlugin transformers={RICH_TEXT_MARKDOWN_TRANSFORMERS} />
      <OnChangePlugin ignoreSelectionChange onChange={sendContentToCaller} />
      {isFocusedOnOpen ? <FocusOnOpenPlugin /> : null}
    </LexicalComposer>
  )
}
