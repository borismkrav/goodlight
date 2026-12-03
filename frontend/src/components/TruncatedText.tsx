import { useHoverTooltip, type TooltipPlacement } from "../hooks/useHoverTooltip.tsx"

type TruncatedTextTag = "span" | "div" | "h1"

type TruncatedTextProps = {
  text: string
  // How many lines show before the text is cut off with "…".
  maxLines?: 1 | 2 | 3
  // How many lines show instead while the page is narrower than 600px (a
  // phone, or a window whose sidebar and session drawer leave little room). It lets
  // a title wrap to two lines on a phone and stay on one line on a wide page.
  // It reads the page width from the nearest `@container/page`, so use it for
  // text inside a page. `all` never cuts the text on a narrow page, for a page's
  // own heading: a keyboard user cannot hover to read the rest, and a window
  // zoomed to 400% is a narrow page.
  maxLinesOnNarrowPage?: 2 | 3 | "all"
  // Size, color, spacing, and layout classes. The cut-off class comes from `maxLines`.
  className?: string
  as?: TruncatedTextTag
  id?: string
  // Where the full-text tooltip opens. Text stacked under other text, such as the
  // two lines of the profile block, uses `right`, so the tooltip does not cover
  // the line above it.
  tooltipPlacement?: TooltipPlacement
  // True when an element around the text already shows the full text on hover,
  // such as the card of a shot block on the Shoot Day chart. Without it, the
  // text's own tooltip would replace that card while the pointer is over the text.
  isTooltipDisabled?: boolean
}

// Written out in full so Tailwind finds each class name in the source.
const cutOffClassByMaxLines = {
  1: "truncate",
  2: "line-clamp-2",
  3: "line-clamp-3",
} as const

// The narrow page's line count, and the line count from 600px of page width
// on, each written out in full so Tailwind finds the class names. A one line
// cut-off from 600px on is `line-clamp-1`, which ends the line with "…" as
// `truncate` does.
const narrowPageCutOffClassByMaxLines = {
  2: "line-clamp-2",
  3: "line-clamp-3",
  all: "",
} as const
const widePageCutOffClassByMaxLines = {
  1: "page-medium:line-clamp-1",
  2: "page-medium:line-clamp-2",
  3: "page-medium:line-clamp-3",
} as const

// One line cuts off at the right edge, so the hidden part is wider than the
// box. Several lines cut off at the bottom, so the hidden part is taller.
function isTextCutOff(textElement: HTMLElement): boolean {
  const isCutOffAtRightEdge = textElement.scrollWidth > textElement.clientWidth
  const isCutOffAtBottom = textElement.scrollHeight > textElement.clientHeight
  return isCutOffAtRightEdge || isCutOffAtBottom
}

// Text that is cut off with "…" when it does not fit, and shows all of itself
// in a tooltip while the pointer is over it. Every cut-off text in the app goes
// through this component, so no text is ever hidden with no way to read it,
// such as a long agent personality description on the Agent settings page. The
// tooltip opens only when the text is actually cut off, so a short name that
// fits does not repeat itself on hover.
export function TruncatedText({
  text,
  maxLines = 1,
  maxLinesOnNarrowPage,
  className = "",
  as: TextTag = "span",
  id,
  tooltipPlacement = "auto",
  isTooltipDisabled = false,
}: TruncatedTextProps) {
  const { showTooltipFor, hideTooltip, tooltipBubble } = useHoverTooltip({ label: text, placement: tooltipPlacement })

  function showTooltipWhenCutOff(textElement: HTMLElement) {
    if (isTooltipDisabled || !isTextCutOff(textElement)) {
      return
    }
    showTooltipFor(textElement)
  }

  const cutOffClassName =
    maxLinesOnNarrowPage === undefined
      ? cutOffClassByMaxLines[maxLines]
      : `${narrowPageCutOffClassByMaxLines[maxLinesOnNarrowPage]} ${widePageCutOffClassByMaxLines[maxLines]}`

  return (
    <TextTag
      id={id}
      className={`${cutOffClassName} ${className}`}
      onMouseEnter={(mouseEvent) => showTooltipWhenCutOff(mouseEvent.currentTarget)}
      onMouseLeave={hideTooltip}
    >
      {text}
      {tooltipBubble}
    </TextTag>
  )
}
