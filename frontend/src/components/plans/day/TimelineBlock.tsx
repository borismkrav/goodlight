import type { KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent } from "react"
import type { TimelineEntry } from "../../../api/timelineTypes.ts"
import { useHoverTooltip } from "../../../hooks/useHoverTooltip.tsx"
import type { DragEdge } from "../../../hooks/useScheduleDrag.ts"
import { formatDurationMinutes, formatMinuteRange } from "../../../schedule/scheduleMinutes.ts"
import { Button } from "../../Button.tsx"
import { CountChip } from "../../CountChip.tsx"
import { MaterialIcon } from "../../MaterialIcon.tsx"
import { TruncatedText } from "../../TruncatedText.tsx"
import { entryKindBlockClassNames, entryKindIconNames, entryKindLabels } from "./dayLabels.ts"
import { ShotHoverCard } from "./ShotHoverCard.tsx"

// A block narrower than this (in rem) shows only its icon, so a short block is
// never a smear of cut-off letters. Its name is still in the tooltip and in the
// label a screen reader reads.
const ICON_ONLY_WIDTH_REMS = 4
// A block at least this wide has room for a second line with its times.
const TWO_LINE_WIDTH_REMS = 8

export type TimelineBlockProps = {
  entry: TimelineEntry
  // The shot's title, the setup's name, or the activity's title.
  displayName: string
  leftRems: number
  widthRems: number
  topRems: number
  heightRems: number
  isSelected: boolean
  // True when the block is named by a conflict (overlap, outside the window, or
  // outside its setup). The conflict list under the chart says which.
  isConflicted: boolean
  // The block is drawn at its dragged position.
  isBeingDragged: boolean
  // The edge being dragged when this block is being resized, otherwise null.
  // That edge stays highlighted after the pointer leaves it.
  activeResizeEdge: DragEdge | null
  // A tooltip beside this block's left or right border while a shot or a setup
  // is being resized: on the shot, its length; on the shot's setup, the setup's
  // total; on a resized setup, its own total. Otherwise null.
  resizeTooltip: ResizeTooltip | null
  // A shot's picture, drawn at the start of the block, `thumbnailRems` wide and high.
  thumbnailUrl: string | null
  thumbnailRems: number
  // For a setup block: how many of its shots are nested in it, and whether those
  // are shown under it. Dragging an edge of a setup with shots changes the lengths
  // of its shots in equal shares, because its length is the length of its shots.
  nestedShotCount: number | null
  isExpanded: boolean
  onToggleExpanded: () => void
  onSelect: () => void
  onStartMove: (pointerEvent: ReactPointerEvent) => void
  onStartResize: (pointerEvent: ReactPointerEvent, edge: DragEdge) => void
  onKeyDown: (keyEvent: ReactKeyboardEvent) => void
  // True once after a drag ends, so the click the browser sends after the
  // release does not also select the block.
  consumeClickAfterDrag: () => boolean
}

type BlockEdgeHandleProps = {
  edge: DragEdge
  isActive: boolean
  onStartResize: (pointerEvent: ReactPointerEvent, edge: DragEdge) => void
}

// The strip along one end of a block that resizes it, drawn like the trim
// handles of a video editor. Over the strip the cursor becomes a square bracket
// (`[` at the start, `]` at the end) and only that edge of the block turns into
// a thick, bright bar. When two blocks touch, the bracket and the bar show which
// block's edge a press will drag, because each strip lies inside its own block.
// The strip is at most a quarter of the block's width, so a short block keeps
// room in the middle to be moved.
function BlockEdgeHandle({ edge, isActive, onStartResize }: BlockEdgeHandleProps) {
  const isStartEdge = edge === "start"
  const positionClassName = isStartEdge ? "left-0 cursor-trim-start" : "right-0 cursor-trim-end"
  const barClassName = isStartEdge ? "left-0 rounded-l-shape-sm" : "right-0 rounded-r-shape-sm"
  const barVisibilityClassName = isActive ? "opacity-100" : "opacity-0 group-hover:opacity-100"
  return (
    <div
      aria-hidden="true"
      className={`group absolute inset-y-0 w-3 max-w-1/4 touch-none ${positionClassName}`}
      onPointerDown={(pointerEvent) => {
        pointerEvent.stopPropagation()
        onStartResize(pointerEvent, edge)
      }}
    >
      <span
        className={`absolute inset-y-0 w-1 bg-primary shadow-glow-sm transition-opacity duration-short ${barClassName} ${barVisibilityClassName}`}
      />
    </div>
  )
}

export type ResizeTooltip = {
  edge: DragEdge
  text: string
}

// A small tooltip beside one border of a block: to the left of the start border
// or to the right of the end border. It sits outside the block, so the pointer
// and the border stay uncovered. It is one line high so it fits inside a row
// even at the smallest block size.
function ResizeTooltipLabel({ edge, text }: ResizeTooltip) {
  const sideClassName = edge === "start" ? "right-full mr-2" : "left-full ml-2"
  return (
    <div
      role="status"
      className={`pointer-events-none absolute top-1/2 -translate-y-1/2 whitespace-nowrap rounded-shape-sm bg-surface-container-highest px-2 py-1 text-label-md font-semibold text-on-surface shadow-floating layer-tooltip ${sideClassName}`}
    >
      {text}
    </div>
  )
}

// One block of the Shoot Day schedule on the chart: a shot, a whole setup, or a
// production activity. The three look different. A shot is a filled amber block
// with its picture, a setup is a quieter amber bar that holds its shots and
// shows how many it has in a chip beside its name, and an activity is grey, blue, or green
// with its icon. A suggestion from Claude has a dashed border, and a locked
// block shows a lock. The whole block is a button, so it can be focused and
// selected with the keyboard; dragging its body moves it and dragging either end
// (`BlockEdgeHandle`) resizes it. The container is positioned by the chart, and the button inside
// fills it, because every button in the app is `Button`. While the pointer is
// over a shot block, a `ShotHoverCard` shows the shot's picture, name and times.
// It stays closed while the block is being dragged or resized, because the
// resize tooltip and the moving block already show the times then.
export function TimelineBlock({
  entry,
  displayName,
  leftRems,
  widthRems,
  topRems,
  heightRems,
  isSelected,
  isConflicted,
  isBeingDragged,
  activeResizeEdge,
  resizeTooltip,
  thumbnailUrl,
  thumbnailRems,
  nestedShotCount,
  isExpanded,
  onToggleExpanded,
  onSelect,
  onStartMove,
  onStartResize,
  onKeyDown,
  consumeClickAfterDrag,
}: TimelineBlockProps) {
  const timeRangeText = formatMinuteRange(entry.start_minute_of_shoot_day, entry.end_minute_of_shoot_day)
  const kindLabel = entryKindLabels[entry.entry_kind]
  const isSuggestion = entry.timeline_status === "suggested"
  const isSetup = entry.entry_kind === "shot_setup"
  const showsIconOnly = widthRems < ICON_ONLY_WIDTH_REMS
  const showsTwoLines = widthRems >= TWO_LINE_WIDTH_REMS
  const borderStyleClassName = isSuggestion ? "border-dashed" : ""
  const ringClassName = isConflicted
    ? "ring-2 ring-error"
    : isSelected
      ? "ring-2 ring-primary"
      : ""
  const dragClassName = isBeingDragged ? "cursor-grabbing opacity-80 shadow-floating" : "cursor-grab"
  const durationText = formatDurationMinutes(entry.end_minute_of_shoot_day - entry.start_minute_of_shoot_day)
  const hasNestedShots = isSetup && nestedShotCount !== null && nestedShotCount > 0
  const hasHoverCard = entry.entry_kind === "shot"
  const { showTooltipFor, hideTooltip, tooltipBubble } = useHoverTooltip({
    label: `${displayName}, ${timeRangeText}, ${durationText}`,
    content: (
      <ShotHoverCard
        shotName={displayName}
        thumbnailUrl={thumbnailUrl}
        startMinuteOfShootDay={entry.start_minute_of_shoot_day}
        endMinuteOfShootDay={entry.end_minute_of_shoot_day}
      />
    ),
  })
  const isBeingEdited = isBeingDragged || resizeTooltip !== null
  const nestedShotCountText = nestedShotCount === 1 ? "1 shot" : `${nestedShotCount} shots`
  const accessibleLabel = [
    displayName,
    kindLabel,
    timeRangeText,
    durationText,
    hasNestedShots ? nestedShotCountText : null,
    entry.is_locked ? "locked" : null,
    isSuggestion ? "suggested by Claude" : null,
    isConflicted ? "has a conflict" : null,
  ]
    .filter((labelPart) => labelPart !== null)
    .join(", ")

  return (
    <div
      data-entry-id={entry.timeline_entry_id}
      className={`absolute ${isBeingDragged ? "layer-raised" : ""}`}
      onMouseEnter={(mouseEvent) => {
        if (hasHoverCard && !isBeingEdited) {
          showTooltipFor(mouseEvent.currentTarget)
        }
      }}
      onMouseLeave={hideTooltip}
      onPointerDownCapture={hideTooltip}
      style={{
        left: `${leftRems}rem`,
        width: `${widthRems}rem`,
        top: `${topRems}rem`,
        height: `${heightRems}rem`,
      }}
    >
      <Button
        type="button"
        aria-label={accessibleLabel}
        aria-pressed={isSelected}
        title={hasHoverCard ? undefined : `${displayName}, ${timeRangeText}`}
        className={`flex size-full touch-none select-none items-center gap-2 overflow-hidden rounded-shape-sm border px-2 text-left ${entryKindBlockClassNames[entry.entry_kind]} ${borderStyleClassName} ${ringClassName} ${dragClassName} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary`}
        onPointerDown={onStartMove}
        onClick={() => {
          if (!consumeClickAfterDrag()) {
            onSelect()
          }
        }}
        onKeyDown={onKeyDown}
      >
        {thumbnailUrl === null ? (
          <MaterialIcon size="sm" name={entryKindIconNames[entry.entry_kind]} className="shrink-0" />
        ) : (
          <img
            src={thumbnailUrl}
            alt=""
            className="shrink-0 rounded-shape-xs object-cover"
            style={{ width: `${thumbnailRems}rem`, height: `${thumbnailRems}rem` }}
          />
        )}
        {showsIconOnly ? null : (
          <>
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="flex min-w-0 items-center gap-2">
                <TruncatedText
                  text={displayName}
                  isTooltipDisabled={hasHoverCard}
                  className="min-w-0 text-label-md font-semibold"
                />
                {hasNestedShots ? (
                  <span className="shrink-0" title={nestedShotCountText}>
                    <CountChip label={nestedShotCount} isCompact />
                  </span>
                ) : null}
              </span>
              {showsTwoLines ? (
                <TruncatedText
                  text={`${timeRangeText} · ${durationText}`}
                  isTooltipDisabled={hasHoverCard}
                  className="min-w-0 text-label-md font-medium"
                />
              ) : null}
            </span>
          </>
        )}
        {entry.is_locked ? <MaterialIcon size="xs" name="lock" className="shrink-0" /> : null}
        {isConflicted ? <MaterialIcon size="xs" name="warning" className="shrink-0 text-error" /> : null}
      </Button>
      <BlockEdgeHandle edge="start" isActive={activeResizeEdge === "start"} onStartResize={onStartResize} />
      <BlockEdgeHandle edge="end" isActive={activeResizeEdge === "end"} onStartResize={onStartResize} />
      {resizeTooltip === null ? null : <ResizeTooltipLabel edge={resizeTooltip.edge} text={resizeTooltip.text} />}
      {tooltipBubble}
      {hasNestedShots ? (
        <Button
          type="button"
          aria-label={isExpanded ? `Hide the shots of ${displayName}` : `Show the shots of ${displayName}`}
          aria-expanded={isExpanded}
          className="absolute right-3 top-1/2 flex size-6 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full bg-surface-container-lowest/70 text-on-surface transition-colors hover:bg-surface-container-lowest"
          onClick={onToggleExpanded}
        >
          <MaterialIcon size="sm" name={isExpanded ? "expand_less" : "expand_more"} />
        </Button>
      ) : null}
    </div>
  )
}
