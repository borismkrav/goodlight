import { useState, type DragEvent } from "react"
import type { PinterestPin } from "../api/pinterestTypes.ts"
import { isPinDrag, readDroppedPin } from "../moodboard/pinterestPinDrag.ts"

const DROP_ZONE_ATTRIBUTE = "data-file-drop-zone"

// True when the thing being dragged is a picture the target accepts: a Pinterest
// pin dragged from the Pinterest panel, or files from the person's computer.
// Dragging a piece of selected text, or a card the page moves itself, is neither,
// and such a drag must not light up a drop target or be swallowed by it.
//
// The pin is checked first. A browser may add a "Files" entry to the drag of a
// picture on the page, so a pin would otherwise be read as a file with no file in it.
function isDraggingAcceptedPicture(dragEvent: DragEvent<HTMLElement>): boolean {
  return isPinDrag(dragEvent.dataTransfer) || dragEvent.dataTransfer.types.includes("Files")
}

// The id of the drop zone the pointer is over, or null when it is over the
// target's own area outside every zone. The nearest marked ancestor of the
// element under the pointer is the zone.
function findDropZoneUnderPointer(dragEvent: DragEvent<HTMLElement>): string | null {
  const elementUnderPointer = dragEvent.target
  if (!(elementUnderPointer instanceof Element)) {
    return null
  }
  const dropZoneElement = elementUnderPointer.closest<HTMLElement>(`[${DROP_ZONE_ATTRIBUTE}]`)
  return dropZoneElement?.getAttribute(DROP_ZONE_ATTRIBUTE) ?? null
}

// Marks an element inside a file drop target as one drop zone with its own id.
// Spread the result on the element. A null id marks nothing, so the element
// belongs to the target's own area.
export function dropZoneProps(dropZoneId: string | null): Record<string, string> {
  return dropZoneId === null ? {} : { [DROP_ZONE_ATTRIBUTE]: dropZoneId }
}

// Makes one element accept pictures dropped on it. Spread `dropTargetProps` on
// the element. `onFilesDropped` receives every dropped file and the id of the
// drop zone they landed in (see `dropZoneProps`), or null when they landed
// outside every zone. `onPinDropped` receives a Pinterest pin dragged in from the
// Pinterest panel, with the zone id in the same way. `isDraggingPictures` is true
// while files or a pin are held over the element, so it can draw its highlight,
// and `dropZoneIdUnderPointer` is the zone they are held over, so that zone can
// draw its own.
//
// Two rules keep it from getting in the way. A drag that carries neither files
// nor a pin is ignored, so other drag and drop on the page keeps working. And a
// drop on the element is always handled here with `preventDefault`, because
// otherwise the browser would leave the page to open the dropped picture. A drop
// anywhere else on the page is not touched.
export function useFileDropTarget(
  onFilesDropped: (droppedFiles: File[], dropZoneId: string | null) => void,
  onPinDropped: (droppedPin: PinterestPin, dropZoneId: string | null) => void,
) {
  const [isDraggingPictures, setIsDraggingPictures] = useState(false)
  const [dropZoneIdUnderPointer, setDropZoneIdUnderPointer] = useState<string | null>(null)

  function allowDropOfPictures(dragEvent: DragEvent<HTMLElement>) {
    if (!isDraggingAcceptedPicture(dragEvent)) {
      return
    }
    dragEvent.preventDefault()
    dragEvent.dataTransfer.dropEffect = "copy"
    setIsDraggingPictures(true)
    setDropZoneIdUnderPointer(findDropZoneUnderPointer(dragEvent))
  }

  // `dragleave` also fires when the pointer moves from the element onto one of
  // its children, so the highlight only ends when the pointer goes somewhere
  // outside the element.
  function stopHighlightWhenLeavingElement(dragEvent: DragEvent<HTMLElement>) {
    const elementNowUnderPointer = dragEvent.relatedTarget
    const isStillInsideElement =
      elementNowUnderPointer instanceof Node && dragEvent.currentTarget.contains(elementNowUnderPointer)
    if (!isStillInsideElement) {
      setIsDraggingPictures(false)
      setDropZoneIdUnderPointer(null)
    }
  }

  function receiveDroppedPictures(dragEvent: DragEvent<HTMLElement>) {
    if (!isDraggingAcceptedPicture(dragEvent)) {
      return
    }
    dragEvent.preventDefault()
    setIsDraggingPictures(false)
    setDropZoneIdUnderPointer(null)
    const dropZoneId = findDropZoneUnderPointer(dragEvent)
    if (isPinDrag(dragEvent.dataTransfer)) {
      const droppedPin = readDroppedPin(dragEvent.dataTransfer)
      if (droppedPin !== null) {
        onPinDropped(droppedPin, dropZoneId)
      }
      return
    }
    onFilesDropped(Array.from(dragEvent.dataTransfer.files), dropZoneId)
  }

  const dropTargetProps = {
    onDragEnter: allowDropOfPictures,
    onDragOver: allowDropOfPictures,
    onDragLeave: stopHighlightWhenLeavingElement,
    onDrop: receiveDroppedPictures,
  }

  return { isDraggingPictures, dropZoneIdUnderPointer, dropTargetProps }
}
