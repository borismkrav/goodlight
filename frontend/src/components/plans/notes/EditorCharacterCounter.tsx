import { useLexicalComposerContext } from "@lexical/react/LexicalComposerContext"
import { $getRoot } from "lexical"
import { useEffect, useState } from "react"

// The share of the limit after which the counter changes color to warn that the
// limit is close.
const NEAR_LIMIT_SHARE = 0.9

// Counts characters the way the server does. Python's `len` counts code points,
// so an emoji is one character there. JavaScript's `string.length` counts UTF-16
// units, which would count the same emoji as two and show a number that is
// larger than the one the server checks.
function countCharactersLikeServer(text: string): number {
  return Array.from(text).length
}

function counterColorClassNameOf(characterCount: number, maxCharacters: number): string {
  if (characterCount > maxCharacters) {
    return "text-error"
  }
  if (characterCount >= maxCharacters * NEAR_LIMIT_SHARE) {
    return "text-primary"
  }
  return "text-outline"
}

type EditorCharacterCounterProps = {
  // The most characters the server accepts for this editor's text.
  maxCharacters: number
}

// Shows "used / maximum" in the bottom row of the editor's box, so a person knows how much
// room is left before the server would refuse the text. It counts the same
// string `PlanRichTextEditor` sends to the server as the plain text, including
// the line breaks between paragraphs. It must be rendered inside the
// `LexicalComposer` it counts. The text content listener runs only when the
// text changes, so the first count is read when the counter mounts. The count
// turns amber near the limit and red above it. Typing past the limit is not
// blocked, because a person pasting a long text should see the number and trim
// it, not have the paste cut off silently.
export function EditorCharacterCounter({ maxCharacters }: EditorCharacterCounterProps) {
  const [editor] = useLexicalComposerContext()
  const [characterCount, setCharacterCount] = useState(() =>
    countCharactersLikeServer(editor.getEditorState().read(() => $getRoot().getTextContent())),
  )

  useEffect(() => {
    return editor.registerTextContentListener((text) => setCharacterCount(countCharactersLikeServer(text)))
  }, [editor])

  return (
    <span className={`text-body-sm tabular-nums ${counterColorClassNameOf(characterCount, maxCharacters)}`}>
      {characterCount.toLocaleString()} / {maxCharacters.toLocaleString()} characters
    </span>
  )
}
