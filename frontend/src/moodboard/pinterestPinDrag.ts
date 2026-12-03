import type { PinterestPin } from "../api/pinterestTypes.ts"

// The type name a Pinterest pin is dragged under. A browser keeps whatever is
// dragged as entries named by a type, such as `text/plain`, and an element that
// accepts a drop reads the entry it understands. Naming this one after the app
// means no other drag (a file from the computer, a piece of text, a card the
// page moves with dnd-kit) is ever taken for a pin. Browsers write the type in
// lowercase, so it is lowercase here.
export const PINTEREST_PIN_DRAG_TYPE = "application/x-photoshoot-pinterest-pin"

// Puts the pin in the drag that has just started. The Moodboard tab reads it
// back when the pin is dropped on it.
export function startPinDrag(dataTransfer: DataTransfer, pin: PinterestPin): void {
  dataTransfer.setData(PINTEREST_PIN_DRAG_TYPE, JSON.stringify(pin))
  dataTransfer.effectAllowed = "copy"
}

// True while a pin is being dragged. A browser hides the data of a drag until
// it is dropped, but it shows the list of types, so this is how a drop target
// knows to accept the drag and highlight itself before the drop.
export function isPinDrag(dataTransfer: Pick<DataTransfer, "types">): boolean {
  return Array.from(dataTransfer.types).includes(PINTEREST_PIN_DRAG_TYPE)
}

function isPinterestPin(value: unknown): value is PinterestPin {
  if (typeof value !== "object" || value === null) {
    return false
  }
  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.pin_id === "string" &&
    typeof candidate.thumbnail_url === "string" &&
    typeof candidate.image_url === "string" &&
    typeof candidate.pin_url === "string" &&
    typeof candidate.alt_text === "string" &&
    typeof candidate.width_px === "number" &&
    typeof candidate.height_px === "number"
  )
}

// Reads the pin out of a drop, or returns null when the entry is missing or is
// not a pin. The server checks the addresses again before it downloads
// anything, so this only has to make sure the shape is right.
export function readDroppedPin(dataTransfer: Pick<DataTransfer, "getData">): PinterestPin | null {
  const pinText = dataTransfer.getData(PINTEREST_PIN_DRAG_TYPE)
  if (pinText === "") {
    return null
  }
  try {
    const parsedPin: unknown = JSON.parse(pinText)
    return isPinterestPin(parsedPin) ? parsedPin : null
  } catch {
    return null
  }
}
