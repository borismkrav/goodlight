import { motion, useIsPresent } from "motion/react"
import { useRef, useState, type MouseEvent, type PointerEvent } from "react"
import type { PinterestPin } from "../../api/pinterestTypes.ts"
import { useCloseOnEscape } from "../../hooks/useCloseOnEscape.ts"
import { useDurationSecondsUnlessReducedMotion } from "../../hooks/useDurationSecondsUnlessReducedMotion.ts"
import { useFocusScope } from "../../hooks/useFocusScope.ts"
import { useDialogPanelMotionProps } from "../../hooks/useOverlayMotion.ts"
import { buildSimilarSearchQuery } from "../../moodboard/pinterestSimilarStack.ts"
import { MOTION_DURATION_MEDIUM_SECONDS, MOTION_EASE_STANDARD } from "../../motionTokens.ts"
import { Button } from "../Button.tsx"
import { MaterialIcon } from "../MaterialIcon.tsx"
import { TruncatedText } from "../TruncatedText.tsx"
import { contextMenuPositionAtPointer, type ContextMenuPosition } from "../contextMenuPosition.ts"

type PinterestPinPreviewProps = {
  pin: PinterestPin
  // Why "Find similar" cannot be used right now, such as "10 panels open", or null
  // when it can. The button is disabled and shows the reason.
  findSimilarUnavailableReason: string | null
  onFindSimilar: () => void
  // Opens the pin's right-click menu (`PinterestPinMenu`) at the pointer, from a right-click
  // on the picture. The caller draws the menu, because the menu needs the plan.
  onOpenMenu: (position: ContextMenuPosition) => void
  // True while that menu is open. Escape then closes only the menu, and the preview stays.
  isMenuOpen: boolean
  onClose: () => void
}

// A large, plain preview of one Pinterest picture, opened by clicking its tile in the
// grid. It covers only the Pinterest panel (or the similar-pictures panel) it was opened
// in, not the whole window: it is positioned against the nearest `relative` or `absolute`
// ancestor, which is `PinterestPanel`'s root or a `SimilarPinsPanel`.
//
// Under the picture it shows Pinterest's description of the pin, and next to it a
// "Find similar" button. A pin that has no description shows neither, because "Find
// similar" searches for the words of that description (`buildSimilarSearchQuery`) and
// would have nothing to search for. Choosing "Find similar" closes the preview and opens
// the similar-pictures panel. Right-clicking the picture opens the same menu as
// right-clicking its tile in the grid, replacing the browser's own menu. Escape or a press
// on the dark area around the picture closes the preview, unless the menu is open: then
// Escape closes only the menu.
//
// The preview loads the full-size picture, and falls back to the small grid copy if
// Pinterest has no full-size one, so the preview is never empty. It fades in and out, so
// it must be rendered inside an `AnimatePresence`. Keyboard focus moves into it, stays
// inside it while it is open, and returns to the tile when it closes (`useFocusScope`).
export function PinterestPinPreview({
  pin,
  findSimilarUnavailableReason,
  onFindSimilar,
  onOpenMenu,
  isMenuOpen,
  onClose,
}: PinterestPinPreviewProps) {
  const [isFullSizeImageMissing, setIsFullSizeImageMissing] = useState(false)
  const backdropRef = useRef<HTMLDivElement>(null)
  const isPresent = useIsPresent()
  const panelMotionProps = useDialogPanelMotionProps()
  const fadeSeconds = useDurationSecondsUnlessReducedMotion(MOTION_DURATION_MEDIUM_SECONDS)
  useFocusScope({ containerRef: backdropRef, isActive: isPresent, shouldTrapTab: true })
  useCloseOnEscape({ isActive: !isMenuOpen, onClose })

  const shownImageUrl = isFullSizeImageMissing ? pin.thumbnail_url : pin.image_url
  const description = pin.alt_text.trim()
  const hasDescription = buildSimilarSearchQuery(pin) !== ""

  function closeWhenPressStartedOnBackdrop(pointerEvent: PointerEvent<HTMLDivElement>) {
    if (pointerEvent.target === pointerEvent.currentTarget) {
      onClose()
    }
  }

  function openMenuAtPointer(contextMenuEvent: MouseEvent<HTMLImageElement>) {
    onOpenMenu(contextMenuPositionAtPointer(contextMenuEvent))
  }

  return (
    <motion.div
      ref={backdropRef}
      className="absolute inset-0 layer-raised flex items-center justify-center bg-scrim/45 p-4 backdrop-blur-sm"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: fadeSeconds, ease: MOTION_EASE_STANDARD }}
      style={{ pointerEvents: isPresent ? undefined : "none" }}
      onPointerDown={closeWhenPressStartedOnBackdrop}
    >
      <motion.div
        {...panelMotionProps}
        role="dialog"
        aria-modal="true"
        aria-label={hasDescription ? description : "Pinterest picture"}
        className="flex max-h-full w-full max-w-2xl flex-col overflow-hidden rounded-shape-lg bg-surface-container shadow-overlay"
      >
        <img
          src={shownImageUrl}
          alt={description}
          referrerPolicy="no-referrer"
          className="min-h-0 w-full flex-1 bg-surface-container-lowest object-contain"
          // design-scale-ignore: the picture's own aspect ratio, from its size in pixels
          style={{ aspectRatio: `${pin.width_px} / ${pin.height_px}` }}
          onError={() => setIsFullSizeImageMissing(true)}
          onContextMenu={openMenuAtPointer}
        />
        {hasDescription ? (
          <div className="flex shrink-0 items-center gap-4 p-4">
            <TruncatedText text={description} maxLines={3} className="min-w-0 flex-1 text-body-md text-on-surface-variant" />
            <Button
              type="button"
              data-autofocus
              disabled={findSimilarUnavailableReason !== null}
              className="flex h-control-md shrink-0 cursor-pointer items-center gap-2 rounded-shape-sm bg-primary-container px-4 text-label-lg text-on-primary-container transition-colors hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
              onClick={onFindSimilar}
            >
              <MaterialIcon size="md" name="image_search" />
              <span>{findSimilarUnavailableReason ?? "Find similar"}</span>
            </Button>
          </div>
        ) : null}
      </motion.div>
    </motion.div>
  )
}
