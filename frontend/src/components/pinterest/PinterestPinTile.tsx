import { useState, type DragEvent, type MouseEvent } from "react"
import type { PinterestPin } from "../../api/pinterestTypes.ts"
import { startPinDrag } from "../../moodboard/pinterestPinDrag.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { contextMenuPositionAtPointer, type ContextMenuPosition } from "../contextMenuPosition.ts"

type PinterestPinTileProps = {
  pin: PinterestPin
  // True while the server is saving this pin to the plan's mood board.
  isSaving: boolean
  onOpenMenu: (pin: PinterestPin, position: ContextMenuPosition) => void
  // Opens the large preview of this pin, from a click on the picture.
  onOpenPreview: (pin: PinterestPin) => void
}

// One picture of the Pinterest panel's grid. It can be used in four ways:
//
// - Click it to open a large preview of it (`PinterestPinPreview`). A drag does not
//   count as a click, so dragging a picture never opens the preview.
// - Drag it onto the Moodboard tab. The pin travels in the drag under the app's
//   own type (`startPinDrag`), so the tab can tell it from a file.
// - Right-click it for the menu that saves it into a folder or on the computer
//   ("Save image"). The browser's own menu is replaced, because the browser's
//   "Save image as…" would put the small grid copy on the computer, and would not
//   offer the mood board.
// - Press the save button that shows on hover or keyboard focus, which opens the
//   same menu under the button, for a person with no right mouse button.
//
// The grid loads the small copy of the picture. If Pinterest has no copy at that
// size the tile falls back to the full-size one, once, so a missing thumbnail
// never leaves a hole in the grid. The tile reserves the picture's shape from
// its size, so the grid does not jump while pictures arrive.
export function PinterestPinTile({ pin, isSaving, onOpenMenu, onOpenPreview }: PinterestPinTileProps) {
  const [isThumbnailMissing, setIsThumbnailMissing] = useState(false)
  const shownImageUrl = isThumbnailMissing ? pin.image_url : pin.thumbnail_url
  const pinDescription = pin.alt_text === "" ? "Pinterest picture" : pin.alt_text

  function openMenuAtPointer(contextMenuEvent: MouseEvent<HTMLElement>) {
    onOpenMenu(pin, contextMenuPositionAtPointer(contextMenuEvent))
  }

  function openMenuUnderButton(clickEvent: MouseEvent<HTMLButtonElement>) {
    const buttonBox = clickEvent.currentTarget.getBoundingClientRect()
    onOpenMenu(pin, { leftPx: buttonBox.left, topPx: buttonBox.bottom })
  }

  function startDraggingPin(dragEvent: DragEvent<HTMLElement>) {
    startPinDrag(dragEvent.dataTransfer, pin)
  }

  return (
    <figure
      className="group relative cursor-grab overflow-hidden rounded-shape-md border border-surface-container-high/60 bg-surface-container-lowest shadow-raised active:cursor-grabbing"
      onContextMenu={openMenuAtPointer}
      onDragStart={startDraggingPin}
    >
      <Button
        type="button"
        aria-label={`Preview: ${pinDescription}`}
        aria-haspopup="dialog"
        className="block w-full cursor-pointer"
        onClick={() => onOpenPreview(pin)}
      >
        <img
          src={shownImageUrl}
          alt={pinDescription}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          className="block w-full object-cover"
          // design-scale-ignore: the picture's own aspect ratio, from its size in pixels
          style={{ aspectRatio: `${pin.width_px} / ${pin.height_px}` }}
          onError={() => setIsThumbnailMissing(true)}
        />
      </Button>
      {isSaving ? (
        <div role="status" className="absolute inset-0 flex items-center justify-center bg-surface/70">
          <MaterialIcon size="lg" name="progress_activity" className="animate-spin text-primary" />
          <span className="sr-only">Saving to the mood board</span>
        </div>
      ) : (
        <Button
          type="button"
          aria-label="Save to Moodboard"
          aria-haspopup="menu"
          className="absolute top-2 right-2 flex size-control-sm cursor-pointer items-center justify-center rounded-full bg-surface/80 text-on-surface opacity-0 transition-opacity duration-short ease-standard group-hover:opacity-100 focus-visible:opacity-100 hover:bg-surface"
          onClick={openMenuUnderButton}
        >
          <MaterialIcon size="md" name="bookmark_add" />
        </Button>
      )}
    </figure>
  )
}
