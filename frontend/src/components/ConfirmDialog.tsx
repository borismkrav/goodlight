import { motion } from "motion/react"
import { useEffect, useId, type ReactNode } from "react"
import { useBodyScrollLock } from "../hooks/useBodyScrollLock.ts"
import { useCloseOnEscape } from "../hooks/useCloseOnEscape.ts"
import { isSubmitShortcut } from "../hooks/useSubmitFormOnCommandEnter.ts"
import { useDialogPanelMotionProps } from "../hooks/useOverlayMotion.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"
import { Collapsible } from "./Collapsible.tsx"
import { DialogBackdrop } from "./DialogBackdrop.tsx"

type ConfirmDialogProps = {
  iconName: string
  iconWellClassName: string
  heading: string
  body: ReactNode
  confirmLabel: string
  confirmClassName: string
  confirmIconName?: string
  // An optional third choice between Cancel and the confirm button, such as
  // "Shift later shots" next to "Keep their times". It closes nothing itself:
  // the caller's handler decides.
  secondaryLabel?: string
  secondaryClassName?: string
  onSecondary?: () => void
  isConfirmPending?: boolean
  // True while the confirm button must wait, such as a form with nothing picked
  // yet. The cancel button and Escape still work.
  isConfirmDisabled?: boolean
  // True when Command+Enter (Ctrl+Enter on Windows and Linux) presses the
  // confirm button, the way it presses Save in a form. It stays false for a
  // dialog whose confirm button deletes or removes something, so a stray
  // shortcut can never destroy data; the person has to click that button.
  shouldConfirmOnCommandEnter?: boolean
  errorMessage?: string | null
  onCancel: () => void
  onConfirm: () => void
}

const cancelButtonClassName =
  "cursor-pointer rounded-shape-sm bg-surface-container-high px-4 h-control-md text-body-md font-medium text-on-surface transition-colors hover:bg-surface-bright disabled:cursor-not-allowed disabled:opacity-60"

export function ConfirmDialog({
  iconName,
  iconWellClassName,
  heading,
  body,
  confirmLabel,
  confirmClassName,
  confirmIconName,
  secondaryLabel,
  secondaryClassName,
  onSecondary,
  isConfirmPending = false,
  isConfirmDisabled = false,
  shouldConfirmOnCommandEnter = false,
  errorMessage = null,
  onCancel,
  onConfirm,
}: ConfirmDialogProps) {
  const headingId = useId()
  const panelMotionProps = useDialogPanelMotionProps()
  useBodyScrollLock()

  useCloseOnEscape({ isActive: !isConfirmPending, onClose: onCancel })

  useEffect(() => {
    function confirmOnShortcut(keyEvent: KeyboardEvent) {
      const canConfirm = shouldConfirmOnCommandEnter && !isConfirmPending && !isConfirmDisabled
      if (canConfirm && isSubmitShortcut(keyEvent)) {
        keyEvent.preventDefault()
        onConfirm()
      }
    }
    document.addEventListener("keydown", confirmOnShortcut)
    return () => {
      document.removeEventListener("keydown", confirmOnShortcut)
    }
  }, [isConfirmPending, isConfirmDisabled, shouldConfirmOnCommandEnter, onConfirm])

  return (
    <DialogBackdrop>
      <motion.div
        {...panelMotionProps}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        className="relative flex w-full max-w-md flex-col rounded-shape-lg border border-surface-container-high bg-surface-container p-6 shadow-overlay"
      >
        <div className="flex items-start gap-4">
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-shape-md ${iconWellClassName}`}
          >
            <MaterialIcon size="lg" name={iconName} />
          </div>
          <div className="flex min-w-0 flex-1 flex-col pt-1">
            <div className="flex items-center justify-between">
              <h2
                id={headingId}
                className="text-headline-sm font-semibold tracking-tight text-on-surface"
              >
                {heading}
              </h2>
              <Button
                type="button"
                aria-label="Close"
                disabled={isConfirmPending}
                className="cursor-pointer rounded-shape-sm p-1 text-outline transition-colors hover:bg-surface-container-high hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-60"
                onClick={onCancel}
              >
                <MaterialIcon size="md" name="close" />
              </Button>
            </div>
            <div className="mt-2 text-body-md leading-relaxed text-on-surface-variant">
              {body}
            </div>
          </div>
        </div>
        <Collapsible isOpen={errorMessage !== null && errorMessage !== ""}>
          <p role="alert" className="pt-5 text-body-md text-error">
            {errorMessage}
          </p>
        </Collapsible>
        <div className="flex items-center justify-end gap-3 pt-7">
          <Button
            type="button"
            className={cancelButtonClassName}
            disabled={isConfirmPending}
            onClick={onCancel}
          >
            Cancel
          </Button>
          {secondaryLabel !== undefined && onSecondary !== undefined ? (
            <Button
              type="button"
              className={`${secondaryClassName ?? cancelButtonClassName} disabled:cursor-not-allowed disabled:opacity-60`}
              disabled={isConfirmPending}
              onClick={onSecondary}
            >
              {secondaryLabel}
            </Button>
          ) : null}
          <Button
            type="button"
            className={`${confirmClassName} disabled:cursor-not-allowed disabled:opacity-60`}
            disabled={isConfirmPending || isConfirmDisabled}
            onClick={onConfirm}
          >
            {confirmIconName ? <MaterialIcon size="md" name={confirmIconName} /> : null}
            <span>{confirmLabel}</span>
          </Button>
        </div>
      </motion.div>
    </DialogBackdrop>
  )
}
