import { TOGGLE_LINK_COMMAND, $isLinkNode } from "@lexical/link"
import {
  INSERT_CHECK_LIST_COMMAND,
  INSERT_ORDERED_LIST_COMMAND,
  INSERT_UNORDERED_LIST_COMMAND,
  $isListNode,
  ListNode,
  REMOVE_LIST_COMMAND,
} from "@lexical/list"
import { useLexicalComposerContext } from "@lexical/react/LexicalComposerContext"
import { $createHeadingNode, $isHeadingNode } from "@lexical/rich-text"
import { $setBlocksType } from "@lexical/selection"
import { $getNearestNodeOfType, mergeRegister } from "@lexical/utils"
import {
  $createParagraphNode,
  $getSelection,
  $isRangeSelection,
  $setSelection,
  COMMAND_PRIORITY_LOW,
  FORMAT_TEXT_COMMAND,
  SELECTION_CHANGE_COMMAND,
  type BaseSelection,
  type TextFormatType,
} from "lexical"
import { useEffect, useRef, useState, type FormEvent } from "react"
import { TEXT_INPUT_CLASS_NAME, textInputBoxClassName } from "../../../pages/settings/settingsTextInputClassNames.ts"
import { Button } from "../../Button.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { isNoteLinkAddress, normalizeNoteLinkAddress } from "./planNoteLinkRules.ts"

type BlockType = "paragraph" | "h1" | "h2" | "h3" | "bullet" | "number" | "check"

// What the toolbar shows about the place the caret or the selection is in,
// read from the editor on every change so each button knows if it is pressed.
type ToolbarState = {
  blockType: BlockType
  isBold: boolean
  isItalic: boolean
  isUnderline: boolean
  isLink: boolean
  // A link needs text to wrap, so the Link button works on a selection, or on
  // the caret inside an existing link, which it removes.
  canLink: boolean
}

const INITIAL_TOOLBAR_STATE: ToolbarState = {
  blockType: "paragraph",
  isBold: false,
  isItalic: false,
  isUnderline: false,
  isLink: false,
  canLink: false,
}

// Must run inside `editorState.read`. Returns null when nothing is selected.
function readToolbarStateFromSelection(): ToolbarState | null {
  const selection = $getSelection()
  if (!$isRangeSelection(selection)) {
    return null
  }
  const anchorNode = selection.anchor.getNode()
  const topLevelElement = anchorNode.getKey() === "root" ? anchorNode : anchorNode.getTopLevelElementOrThrow()

  let blockType: BlockType = "paragraph"
  if ($isListNode(topLevelElement)) {
    const nearestList = $getNearestNodeOfType(anchorNode, ListNode) ?? topLevelElement
    blockType = nearestList.getListType()
  } else if ($isHeadingNode(topLevelElement)) {
    const headingTag = topLevelElement.getTag()
    if (headingTag === "h1" || headingTag === "h2" || headingTag === "h3") {
      blockType = headingTag
    }
  }

  const isLink = $isLinkNode(anchorNode.getParent()) || $isLinkNode(anchorNode)
  return {
    blockType,
    isBold: selection.hasFormat("bold"),
    isItalic: selection.hasFormat("italic"),
    isUnderline: selection.hasFormat("underline"),
    isLink,
    canLink: isLink || !selection.isCollapsed(),
  }
}

function toolbarStatesMatch(first: ToolbarState, second: ToolbarState): boolean {
  return (
    first.blockType === second.blockType &&
    first.isBold === second.isBold &&
    first.isItalic === second.isItalic &&
    first.isUnderline === second.isUnderline &&
    first.isLink === second.isLink &&
    first.canLink === second.canLink
  )
}

type ToolbarButtonProps = {
  label: string
  iconName: string
  isActive?: boolean
  isDisabled?: boolean
  onPress: () => void
}

// One icon button of the toolbar. Pressing a button must not move focus out of
// the editor, or the selection the button acts on would be lost, so the
// mouse-down is cancelled. The tooltip names the button, because it has no text.
function ToolbarButton({ label, iconName, isActive = false, isDisabled = false, onPress }: ToolbarButtonProps) {
  const stateClassName = isActive
    ? "bg-primary-container/20 text-primary"
    : "text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface"
  return (
    <HoverTooltip label={label}>
      <Button
        type="button"
        aria-label={label}
        aria-pressed={isActive}
        disabled={isDisabled}
        className={`flex size-control-sm cursor-pointer items-center justify-center rounded-shape-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${stateClassName}`}
        onMouseDown={(mouseEvent) => mouseEvent.preventDefault()}
        onClick={onPress}
      >
        <MaterialIcon size="md" name={iconName} />
      </Button>
    </HoverTooltip>
  )
}

function ToolbarDivider() {
  return <span aria-hidden="true" className="mx-1 h-5 w-px bg-surface-container-high" />
}

// The formatting bar above a note: headings, bold, italic, underline, the
// three kinds of list, and a link. It reads the editor's selection after every
// update so a button shows as pressed while the caret is inside that format.
// A link needs a web address, so pressing Link opens a one-line field under the
// bar. It saves the selection first, because clicking the field moves the
// caret out of the editor, and puts it back before it makes the link.
export function PlanNoteToolbar() {
  const [editor] = useLexicalComposerContext()
  const [toolbarState, setToolbarState] = useState<ToolbarState>(INITIAL_TOOLBAR_STATE)
  const [typedLinkAddress, setTypedLinkAddress] = useState<string | null>(null)
  const [linkErrorMessage, setLinkErrorMessage] = useState<string | null>(null)
  const selectionBeforeLinkFieldRef = useRef<BaseSelection | null>(null)

  useEffect(() => {
    function showSelectionState() {
      const stateFromSelection = readToolbarStateFromSelection()
      if (stateFromSelection === null) {
        return
      }
      setToolbarState((currentState) =>
        toolbarStatesMatch(currentState, stateFromSelection) ? currentState : stateFromSelection,
      )
    }
    return mergeRegister(
      editor.registerUpdateListener(({ editorState }) => {
        editorState.read(showSelectionState)
      }),
      editor.registerCommand(
        SELECTION_CHANGE_COMMAND,
        () => {
          showSelectionState()
          return false
        },
        COMMAND_PRIORITY_LOW,
      ),
    )
  }, [editor])

  function formatText(textFormat: TextFormatType) {
    editor.dispatchCommand(FORMAT_TEXT_COMMAND, textFormat)
  }

  // Pressing the heading button that is already on turns the block back into a
  // paragraph, the way the list buttons switch their list off.
  function toggleHeading(headingTag: "h1" | "h2" | "h3") {
    editor.update(() => {
      const selection = $getSelection()
      if (!$isRangeSelection(selection)) {
        return
      }
      const isAlreadyThisHeading = toolbarState.blockType === headingTag
      $setBlocksType(selection, () => (isAlreadyThisHeading ? $createParagraphNode() : $createHeadingNode(headingTag)))
    })
  }

  function toggleList(listType: "bullet" | "number" | "check") {
    if (toolbarState.blockType === listType) {
      editor.dispatchCommand(REMOVE_LIST_COMMAND, undefined)
      return
    }
    if (listType === "bullet") {
      editor.dispatchCommand(INSERT_UNORDERED_LIST_COMMAND, undefined)
    } else if (listType === "number") {
      editor.dispatchCommand(INSERT_ORDERED_LIST_COMMAND, undefined)
    } else {
      editor.dispatchCommand(INSERT_CHECK_LIST_COMMAND, undefined)
    }
  }

  function pressLinkButton() {
    if (toolbarState.isLink) {
      editor.dispatchCommand(TOGGLE_LINK_COMMAND, null)
      return
    }
    editor.getEditorState().read(() => {
      const selection = $getSelection()
      selectionBeforeLinkFieldRef.current = $isRangeSelection(selection) ? selection.clone() : null
    })
    setLinkErrorMessage(null)
    setTypedLinkAddress("https://")
  }

  function closeLinkField() {
    setTypedLinkAddress(null)
    setLinkErrorMessage(null)
    editor.focus()
  }

  function applyLink(submitEvent: FormEvent) {
    submitEvent.preventDefault()
    if (typedLinkAddress === null) {
      return
    }
    const linkAddress = normalizeNoteLinkAddress(typedLinkAddress)
    if (!isNoteLinkAddress(linkAddress)) {
      setLinkErrorMessage("Enter a web address, such as https://example.com")
      return
    }
    const selectionBeforeLinkField = selectionBeforeLinkFieldRef.current
    editor.update(
      () => {
        if (selectionBeforeLinkField !== null) {
          $setSelection(selectionBeforeLinkField.clone())
        }
      },
      { discrete: true },
    )
    editor.dispatchCommand(TOGGLE_LINK_COMMAND, linkAddress)
    closeLinkField()
  }

  return (
    <div className="flex flex-col border-b border-surface-container-high/60">
      <div role="toolbar" aria-label="Format the note" className="flex flex-wrap items-center gap-1 px-3 py-2">
        <ToolbarButton
          label="Heading 1"
          iconName="format_h1"
          isActive={toolbarState.blockType === "h1"}
          onPress={() => toggleHeading("h1")}
        />
        <ToolbarButton
          label="Heading 2"
          iconName="format_h2"
          isActive={toolbarState.blockType === "h2"}
          onPress={() => toggleHeading("h2")}
        />
        <ToolbarButton
          label="Heading 3"
          iconName="format_h3"
          isActive={toolbarState.blockType === "h3"}
          onPress={() => toggleHeading("h3")}
        />
        <ToolbarDivider />
        <ToolbarButton label="Bold" iconName="format_bold" isActive={toolbarState.isBold} onPress={() => formatText("bold")} />
        <ToolbarButton
          label="Italic"
          iconName="format_italic"
          isActive={toolbarState.isItalic}
          onPress={() => formatText("italic")}
        />
        <ToolbarButton
          label="Underline"
          iconName="format_underlined"
          isActive={toolbarState.isUnderline}
          onPress={() => formatText("underline")}
        />
        <ToolbarDivider />
        <ToolbarButton
          label="Bulleted list"
          iconName="format_list_bulleted"
          isActive={toolbarState.blockType === "bullet"}
          onPress={() => toggleList("bullet")}
        />
        <ToolbarButton
          label="Numbered list"
          iconName="format_list_numbered"
          isActive={toolbarState.blockType === "number"}
          onPress={() => toggleList("number")}
        />
        <ToolbarButton
          label="Checklist"
          iconName="checklist"
          isActive={toolbarState.blockType === "check"}
          onPress={() => toggleList("check")}
        />
        <ToolbarDivider />
        <ToolbarButton
          label={toolbarState.isLink ? "Remove link" : "Link the selected text"}
          iconName={toolbarState.isLink ? "link_off" : "link"}
          isActive={toolbarState.isLink}
          isDisabled={!toolbarState.canLink}
          onPress={pressLinkButton}
        />
      </div>
      {typedLinkAddress === null ? null : (
        <form className="flex flex-col gap-2 px-3 pb-3" onSubmit={applyLink}>
          <div className="flex flex-wrap items-center gap-2">
            <div className={`${textInputBoxClassName({ heightClassName: "h-control-sm" })} min-w-0 flex-1`}>
              <input
                type="text"
                autoFocus
                aria-label="Link address"
                aria-invalid={linkErrorMessage !== null}
                value={typedLinkAddress}
                maxLength={2000}
                placeholder="https://…"
                className={`${TEXT_INPUT_CLASS_NAME} text-body-md`}
                onChange={(changeEvent) => setTypedLinkAddress(changeEvent.target.value)}
                onKeyDown={(keyEvent) => {
                  if (keyEvent.key === "Escape") {
                    keyEvent.preventDefault()
                    closeLinkField()
                  }
                }}
              />
            </div>
            <Button
              type="submit"
              className="flex h-control-sm cursor-pointer items-center rounded-shape-sm bg-primary-container px-4 text-label-lg text-on-primary-container transition-colors hover:bg-primary-container/90"
            >
              Add link
            </Button>
            <Button
              type="button"
              className="flex h-control-sm cursor-pointer items-center rounded-shape-sm bg-surface-container-high px-4 text-label-lg text-on-surface transition-colors hover:bg-surface-bright"
              onClick={closeLinkField}
            >
              Cancel
            </Button>
          </div>
          {linkErrorMessage === null ? null : (
            <p role="alert" className="text-label-md text-error">
              {linkErrorMessage}
            </p>
          )}
        </form>
      )}
    </div>
  )
}
