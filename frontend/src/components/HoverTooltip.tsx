import { cloneElement, isValidElement, type ReactElement, type ReactNode } from "react"
import { useHoverTooltip, type TooltipPlacement } from "../hooks/useHoverTooltip.tsx"

type HoverTooltipProps = {
  label: string
  children: ReactNode
  className?: string
  placement?: TooltipPlacement
  /** When true, the tooltip never opens, for a wrapper whose label only applies sometimes. */
  isDisabled?: boolean
}

function buttonWithTooltip(children: ReactNode, tooltipId: string | undefined): ReactNode {
  if (!isValidElement<{ "aria-describedby"?: string }>(children)) {
    return children
  }
  return cloneElement(children as ReactElement<{ "aria-describedby"?: string }>, {
    "aria-describedby": tooltipId,
  })
}

// A label that appears while the pointer is over, or the keyboard focus is on,
// the wrapped element, such as "Rename this plan" on a pencil button. The
// wrapped button is described by the label for screen readers while it shows.
// Cut-off text uses `TruncatedText`, which shows its own full text instead.
export function HoverTooltip({
  label,
  children,
  className = "inline-flex",
  placement = "auto",
  isDisabled = false,
}: HoverTooltipProps) {
  const { tooltipId, isTooltipVisible, showTooltipFor, hideTooltip, tooltipBubble } = useHoverTooltip({
    label,
    placement,
  })

  function showTooltip(host: HTMLElement) {
    if (isDisabled) {
      return
    }
    showTooltipFor(host)
  }

  const describedChild = buttonWithTooltip(children, isTooltipVisible ? tooltipId : undefined)

  return (
    <span
      className={`${className} [&_button:disabled]:pointer-events-none`}
      onMouseEnter={(mouseEvent) => showTooltip(mouseEvent.currentTarget)}
      onMouseLeave={hideTooltip}
      onFocus={(focusEvent) => showTooltip(focusEvent.currentTarget)}
      onBlur={hideTooltip}
    >
      {describedChild}
      {tooltipBubble}
    </span>
  )
}
