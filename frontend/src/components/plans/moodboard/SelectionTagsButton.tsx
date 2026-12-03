import { useRef, useState } from "react"
import { useCloseOnOutsidePointerDown } from "../../../hooks/useCloseOnOutsidePointerDown.ts"
import { useFocusScope } from "../../../hooks/useFocusScope.ts"
import { SECONDARY_BUTTON_CLASS_NAME } from "../../../pages/settings/settingsButtonClassNames.ts"
import { Button } from "../../Button.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { ReferenceTagEditor } from "./ReferenceTagEditor.tsx"

type SelectionTagsButtonProps = {
  // The tags every selected picture has, shown as the chips of the editor.
  commonTags: string[]
  // Every tag used on the board, offered while typing.
  suggestedTags: string[]
  // Saves the edited tags on every selected picture and resolves to the error
  // sentence to show, or null when it worked.
  onChangeTags: (tags: string[]) => Promise<string | null>
  // True while no picture is selected, so there is nothing to tag.
  isDisabled: boolean
}

// The "Tags" button of the header while select mode is on. It opens a small
// panel under the button with the same tag editor as the picture details
// dialog: the chips are the tags all selected pictures share, an x removes a
// tag from all of them, and "Add tag" gives a new tag to all of them. The panel
// is positioned against the wrapper around the button and the panel, with its
// right edge on the button's right edge: the button sits on the right of the
// header, so a panel that grew to the right would leave the page. A press
// outside the wrapper, or Escape, closes it, and a press on the button itself
// opens or closes it without the outside-press rule closing it first.
export function SelectionTagsButton({ commonTags, suggestedTags, onChangeTags, isDisabled }: SelectionTagsButtonProps) {
  const [isOpen, setIsOpen] = useState(false)
  const wrapperRef = useRef<HTMLDivElement>(null)
  const popupRef = useRef<HTMLDivElement>(null)

  useCloseOnOutsidePointerDown({
    isActive: isOpen,
    containerRefs: [wrapperRef],
    onPointerDownOutside: () => setIsOpen(false),
  })
  // The popup is a dialog (its button says so): focus moves into it when it
  // opens and goes back to the Tags button when it closes.
  useFocusScope({ containerRef: popupRef, isActive: isOpen })

  return (
    <div
      ref={wrapperRef}
      className="relative"
      onKeyDown={(keyEvent) => {
        if (keyEvent.key === "Escape") {
          // Without this, the same press would also turn select mode off.
          keyEvent.stopPropagation()
          setIsOpen(false)
        }
      }}
    >
      <Button
        type="button"
        aria-haspopup="dialog"
        aria-expanded={isOpen}
        disabled={isDisabled}
        className={SECONDARY_BUTTON_CLASS_NAME}
        onClick={() => setIsOpen(!isOpen)}
      >
        <MaterialIcon size="md" name="sell" />
        Tags
      </Button>
      {isOpen ? (
        <div
          ref={popupRef}
          role="dialog"
          aria-label="Tags of the selected pictures"
          className="absolute top-full right-0 layer-menu mt-2 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-3 rounded-shape-md border border-surface-container-high/60 bg-surface-container-high p-4 shadow-floating backdrop-blur-xl"
        >
          <p className="text-body-md text-on-surface-variant">
            Tags added here go on every selected picture. The tags shown are the ones they all share.
          </p>
          <ReferenceTagEditor tags={commonTags} suggestedTags={suggestedTags} onChangeTags={onChangeTags} />
        </div>
      ) : null}
    </div>
  )
}
