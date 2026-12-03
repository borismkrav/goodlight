import { useEffect, useState } from "react"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

const COPIED_LABEL_MILLISECONDS = 1500

type CopyMessageButtonProps = {
  text: string
}

// A small button that copies a session bubble's text. It stays invisible until
// the parent element that has the `group` class is hovered or the button has
// keyboard focus, and it shows a check mark for a moment after copying.
export function CopyMessageButton({ text }: CopyMessageButtonProps) {
  const [justCopied, setJustCopied] = useState(false)

  useEffect(() => {
    if (!justCopied) {
      return
    }
    const resetTimerId = window.setTimeout(() => setJustCopied(false), COPIED_LABEL_MILLISECONDS)
    return () => window.clearTimeout(resetTimerId)
  }, [justCopied])

  async function copyText() {
    try {
      await navigator.clipboard.writeText(text)
      setJustCopied(true)
    } catch {
      // The browser refused clipboard access; leave the button unchanged.
    }
  }

  const label = justCopied ? "Copied" : "Copy message"
  return (
    <HoverTooltip label={label}>
      <Button
        type="button"
        aria-label={label}
        onClick={copyText}
        className="flex size-control-sm items-center justify-center rounded-shape-sm text-outline opacity-0 transition-opacity hover:bg-surface-container-high hover:text-on-surface focus-visible:opacity-100 group-hover:opacity-100"
      >
        <MaterialIcon size="sm" name={justCopied ? "check" : "content_copy"} />
      </Button>
    </HoverTooltip>
  )
}
