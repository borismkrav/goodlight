import type { DraggableAttributes, DraggableSyntheticListeners } from "@dnd-kit/core"
import { Button } from "./Button.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"

type DragHandleProps = {
  // What a screen reader says, such as "Move Rooftop Establishing" or "Move
  // folder Poses". It names the item, because a list of cards would otherwise
  // read the same label many times.
  ariaLabel: string
  // The pieces `useSortable` or `useDraggable` hands out. The handle is the only
  // place that starts a drag, so pressing a button, a menu, or a picture on the
  // card never does.
  setActivatorNodeRef: (element: HTMLElement | null) => void
  attributes: DraggableAttributes
  listeners: DraggableSyntheticListeners
}

// The grip a card or a heading is picked up by, such as a shot card, a setup
// heading, a mood board picture, or a mood board folder. A pointer drags it
// after a short move (so a plain click is not a drag), and the keyboard picks it
// up with Space or Enter, moves it with the arrow keys, and drops it with Space
// or Enter again. `touch-none` keeps a finger on the grip from scrolling the page.
// The dots use the stronger `on-surface-variant` text color and not `outline`, which
// read as faint on the dark theme, so a person can see where a card is picked up.
export function DragHandle({ ariaLabel, setActivatorNodeRef, attributes, listeners }: DragHandleProps) {
  return (
    <HoverTooltip label="Drag to move">
      <Button
        ref={setActivatorNodeRef}
        type="button"
        {...attributes}
        {...listeners}
        aria-label={ariaLabel}
        className="inline-flex shrink-0 cursor-grab touch-none items-center rounded-shape-sm p-2 text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-primary active:cursor-grabbing"
      >
        <MaterialIcon size="md" name="drag_indicator" />
      </Button>
    </HoverTooltip>
  )
}
