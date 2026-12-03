import { useRef, useState, type ChangeEvent, type RefObject } from "react"
import { createPortal } from "react-dom"
import { ACCEPTED_IMAGE_TYPES } from "../../../api/imageUploadLimits.ts"
import type { PinterestPin } from "../../../api/pinterestTypes.ts"
import type { Shot } from "../../../api/shotTypes.ts"
import { useAnchoredPopoverStyle } from "../../../hooks/useAnchoredPopoverStyle.ts"
import { useCloseOnOutsidePointerDown } from "../../../hooks/useCloseOnOutsidePointerDown.ts"
import { useFileDropTarget } from "../../../hooks/useFileDropTarget.ts"
import { useFocusScope } from "../../../hooks/useFocusScope.ts"
import { Button } from "../../Button.tsx"
import { HoverTooltip } from "../../HoverTooltip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { PhotoPlaceholder } from "../../PhotoPlaceholder.tsx"
import { ShotMoodboardPicker } from "./ShotMoodboardPicker.tsx"
import { useCloseOnEscape } from "../../../hooks/useCloseOnEscape.ts"

// What is open under the picture: nothing, the two-choice menu, or the mood
// board picker the menu's first choice opens.
type OpenPanel = "menu" | "moodboard" | null

const SOURCE_MENU_WIDTH_PX = 192
const SOURCE_MENU_HEIGHT_PX = 104

type SourceMenuProps = {
  anchorRef: RefObject<HTMLElement | null>
  menuRef: RefObject<HTMLDivElement | null>
  onChooseMoodboard: () => void
  onChooseUpload: () => void
}

// The two-choice menu next to a shot's picture: under it, or above it when the
// window has no room below. It is drawn in `document.body` so
// `useAnchoredPopoverStyle` can keep it inside the window.
function SourceMenu({ anchorRef, menuRef, onChooseMoodboard, onChooseUpload }: SourceMenuProps) {
  const placementStyle = useAnchoredPopoverStyle({
    anchorRef,
    widthPx: SOURCE_MENU_WIDTH_PX,
    preferredHeightPx: SOURCE_MENU_HEIGHT_PX,
  })
  // Focus moves to the first choice when the menu opens and goes back to the
  // button when it closes; the arrow keys move between the two choices.
  useFocusScope({ containerRef: menuRef, isActive: true, shouldUseMenuKeys: true })
  const menuItemClassName =
    "flex w-full cursor-pointer items-center gap-3 px-4 py-2 text-left text-body-md text-on-surface transition-colors hover:bg-surface-container"
  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      aria-label="Reference picture source"
      style={placementStyle}
      className="fixed layer-menu flex w-48 flex-col rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"
    >
      <Button type="button" role="menuitem" className={menuItemClassName} onClick={onChooseMoodboard}>
        <MaterialIcon size="md" name="photo_library" className="text-outline" />
        From moodboard
      </Button>
      <Button type="button" role="menuitem" className={menuItemClassName} onClick={onChooseUpload}>
        <MaterialIcon size="md" name="upload" className="text-outline" />
        Upload image
      </Button>
    </div>,
    document.body,
  )
}

type ShotImageBoxProps = {
  shot: Shot
  // False for a suggestion: the person accepts the shot before adding a picture.
  canEditImage: boolean
  // Resolves to true when the upload worked. The box shows that it is busy
  // until it resolves, and the tab shows a failure's sentence.
  onUploadImage: (imageFile: File) => Promise<boolean>
  // Resolves to true when the pin's picture was set on the shot. The server
  // downloads it, so the box shows that it is busy until this resolves.
  onSetImageFromPin: (pin: PinterestPin) => Promise<boolean>
}

// The small picture of a shot card: the shot's reference image, or the app's
// camera placeholder when it has none. It is 56px on a narrow page and 64px from
// the medium page width, which is half the size it had when it carried two
// buttons. The picture is drawn with `object-contain` inside a fixed box, so a
// tall photo is shrunk and a small one is enlarged until it fits, always at its
// own shape and never cropped. At this size a corner button would cover most of
// the picture, so the whole picture is the button: pressing it opens a menu of
// two choices, "From moodboard" (a popover of the plan's mood board pictures,
// `ShotMoodboardPicker`, that opens on whichever side of the picture has room) and "Upload image" (the file picker). Either one adds a
// picture or replaces the one there. Removing the picture is an item in the
// card's menu. A picture that fails to load falls back to the
// placeholder.
//
// A picture can also be dropped on the box: a pin dragged from the Pinterest panel
// (`onSetImageFromPin`) or an image file from the computer (`onUploadImage`).
// Either replaces the shot's picture, and the box draws an outline while one is
// held over it. A suggestion takes no drops, like it takes no button press.
export function ShotImageBox({ shot, canEditImage, onUploadImage, onSetImageFromPin }: ShotImageBoxProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)
  // The address that failed to load. A new picture has a new address and gets a fresh try.
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null)
  const [isChangingImage, setIsChangingImage] = useState(false)
  const [openPanel, setOpenPanel] = useState<OpenPanel>(null)
  const wrapperRef = useRef<HTMLSpanElement>(null)
  const pictureButtonRef = useRef<HTMLButtonElement>(null)
  // The open menu or mood board popover. Both are drawn in `document.body`, so a
  // press inside one must be told apart from a press outside the box.
  const floatingPanelRef = useRef<HTMLDivElement>(null)

  useCloseOnEscape({ isActive: openPanel !== null, onClose: () => setOpenPanel(null) })
  useCloseOnOutsidePointerDown({
    isActive: openPanel !== null,
    containerRefs: [wrapperRef, floatingPanelRef],
    onPointerDownOutside: () => setOpenPanel(null),
  })

  const imageUrl = shot.reference_image_url
  const imageIsShown = imageUrl !== null && imageUrl !== failedImageUrl

  // Resolves to whether the upload worked, so the mood board picker knows
  // whether to close.
  async function uploadFile(imageFile: File): Promise<boolean> {
    setIsChangingImage(true)
    const wasUploaded = await onUploadImage(imageFile)
    setIsChangingImage(false)
    return wasUploaded
  }

  async function setImageFromPin(droppedPin: PinterestPin) {
    setIsChangingImage(true)
    await onSetImageFromPin(droppedPin)
    setIsChangingImage(false)
  }

  // Only the first file is used, because a shot has one picture.
  function uploadFirstDroppedFile(droppedFiles: File[]) {
    const [firstFile] = droppedFiles
    if (firstFile !== undefined) {
      void uploadFile(firstFile)
    }
  }

  const { isDraggingPictures, dropTargetProps } = useFileDropTarget(uploadFirstDroppedFile, (droppedPin) =>
    void setImageFromPin(droppedPin),
  )

  async function uploadPickedFile(changeEvent: ChangeEvent<HTMLInputElement>) {
    const pickedFile = changeEvent.target.files?.[0]
    // Clearing the input lets the person pick the same file again after a failure.
    changeEvent.target.value = ""
    if (pickedFile === undefined) {
      return
    }
    await uploadFile(pickedFile)
  }

  const pictureClassName = "relative size-14 shrink-0 overflow-hidden rounded-shape-sm bg-surface-container-lowest page-medium:size-16"
  const picture = imageIsShown ? (
    <img
      alt={`Reference picture for ${shot.title}`}
      src={imageUrl}
      className={`h-full w-full object-contain transition-opacity duration-short ease-standard ${isChangingImage ? "opacity-50" : ""}`}
      onError={() => setFailedImageUrl(imageUrl)}
    />
  ) : (
    <PhotoPlaceholder iconSize="md" />
  )

  if (!canEditImage) {
    return <div className={pictureClassName}>{picture}</div>
  }
  return (
    <span
      ref={wrapperRef}
      className={`relative shrink-0 rounded-shape-sm ${
        isDraggingPictures ? "outline-2 outline-offset-2 outline-dashed outline-primary-container" : ""
      }`}
      {...dropTargetProps}
    >
      <input
        ref={fileInputRef}
        type="file"
        accept={ACCEPTED_IMAGE_TYPES}
        className="hidden"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(changeEvent) => void uploadPickedFile(changeEvent)}
      />
      <HoverTooltip label={imageIsShown ? "Replace the reference picture" : "Add a reference picture"}>
        <Button
          ref={pictureButtonRef}
          type="button"
          aria-label={`${imageIsShown ? "Replace" : "Add"} the reference picture for ${shot.title}`}
          aria-haspopup="menu"
          aria-expanded={openPanel !== null}
          disabled={isChangingImage}
          className={`${pictureClassName} cursor-pointer disabled:cursor-wait`}
          onClick={() => setOpenPanel(openPanel === null ? "menu" : null)}
        >
          {picture}
        </Button>
      </HoverTooltip>
      {openPanel === "menu" ? (
        <SourceMenu
          anchorRef={pictureButtonRef}
          menuRef={floatingPanelRef}
          onChooseMoodboard={() => setOpenPanel("moodboard")}
          onChooseUpload={() => {
            setOpenPanel(null)
            fileInputRef.current?.click()
          }}
        />
      ) : null}
      {openPanel === "moodboard" ? (
        <ShotMoodboardPicker
          planId={shot.plan_id}
          anchorRef={pictureButtonRef}
          popoverRef={floatingPanelRef}
          onPickPicture={uploadFile}
          onClose={() => setOpenPanel(null)}
        />
      ) : null}
    </span>
  )
}
