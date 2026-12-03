import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent, type RefObject } from "react"
import type { TimelineEntry } from "../api/timelineTypes.ts"
import {
  MINUTES_IN_SCHEDULE,
  SCHEDULE_STEP_MINUTES,
  SHORTEST_SHOT_BLOCK_MINUTES,
  remsToMinute,
  snapMinuteToStep,
  snapMinuteToWholeMinute,
  snapShotDurationMinutes,
} from "../schedule/scheduleMinutes.ts"
import { mirrorEdgeAroundCenter } from "../schedule/setupResize.ts"

// Dragging on the Shoot Day chart: moving a block, dragging one of its two edges
// to resize it, and dragging a shot or a setup from the palette onto the chart.
// While an edge is dragged, `<body data-schedule-resize="start|end">` is set so
// `index.css` keeps the bracket cursor even when the pointer leaves the edge.
//
// The chart is a stack of rows, each with a time area that starts at the same
// left edge, so one pointer position maps to one minute in every row. A drag only
// ever changes time: the pointer's height is ignored, because the row of a block
// is decided by the location of its setup on the Shots tab (`scheduleRows.ts`),
// never by where it is dropped. The hook finds the chart under the pointer by
// looking for the `data-schedule-time-area` attribute that `ShootDayGantt` puts
// on each row's time area, and turns the pointer's distance from the left edge
// into a minute, snapped to 5 minutes. It only describes where the drag would
// land (`dragPreview`); the caller decides what a drop does.
//
// A pointer press on a block is a click until the pointer has moved a few
// pixels, so a plain click still selects the block. A shot block snaps to whole
// minutes and its length steps 1 minute up to 10 minutes and 5 minutes above;
// every other block snaps to 5 minutes, except the edges of a setup block that
// holds shots, which snap to whole minutes because its shots take the change in
// equal shares (the caller stops the drag where the shots run out of room). While
// a drag is on, the page is made unselectable: without that, the browser selects
// the text under the pointer and starts its own drag of it, which ends the gesture.
//
// Holding Command while an edge is dragged links that edge: the preview carries
// `linkedEdge`. On a shot, the caller moves the matching edge of the block on the
// other side of it. On a setup block, this hook moves the opposite edge by the
// same amount the other way (`mirrorEdgeAroundCenter` in `setupResize.ts`), so
// both edges grow or shrink together. Command (the Mac key, `metaKey` in the
// browser) is read from every pointer move and from the Command key going down
// or up, so pressing or releasing it mid-drag changes the preview at once.

// The pointer must move this far before a press becomes a drag.
const DRAG_START_DISTANCE_PIXELS = 4
// While dragging near the left or right edge of the scrolling chart, it scrolls.
const AUTO_SCROLL_EDGE_PIXELS = 56
const AUTO_SCROLL_STEP_PIXELS = 18

export type DragEdge = "start" | "end"

// What a palette item stands for: a shot or a whole setup that has no block yet.
export type PaletteDragItem = {
  paletteKind: "shot" | "setup"
  shotId: string | null
  shotSetupId: string | null
  durationMinutes: number
  label: string
}

type ActiveDrag =
  | { dragKind: "move"; entry: TimelineEntry; grabOffsetMinutes: number }
  | { dragKind: "resize"; entry: TimelineEntry; edge: DragEdge; isSetupHoldingShots: boolean }
  | { dragKind: "palette"; item: PaletteDragItem }

// Where the drag would land if the pointer were released now.
export type DragPreview = {
  startMinute: number
  endMinute: number
  // The edge being dragged while Command is held. On a shot, the block touching
  // that edge follows it; on a setup block, the opposite edge moves the other way
  // by the same amount. Null for a move, a palette drag, and a resize without
  // Command.
  linkedEdge: DragEdge | null
}

// The pointer reports many moves inside one snapped minute. Keeping the
// old preview object for them stops the chart from redrawing for nothing.
function isSameDragPreview(first: DragPreview | null, second: DragPreview | null): boolean {
  if (first === null || second === null) {
    return first === second
  }
  return (
    first.startMinute === second.startMinute &&
    first.endMinute === second.endMinute &&
    first.linkedEdge === second.linkedEdge
  )
}

type ScheduleDragOptions = {
  // The minute at the left edge of the time axis, and how wide an hour is in rem.
  rangeStartMinute: number
  remsPerHour: number
  // The scrolling box around the chart, scrolled when a drag nears its edge.
  scrollContainerRef: RefObject<HTMLDivElement | null>
  // A block was moved or an edge dragged, and the pointer was released.
  onDropBlock: (entry: TimelineEntry, dragPreview: DragPreview) => void
  // A palette item was released over the chart.
  onDropPaletteItem: (item: PaletteDragItem, dragPreview: DragPreview) => void
}

export type ScheduleDrag = {
  dragPreview: DragPreview | null
  // The block being moved or resized, or null. The chart draws it at the
  // preview position.
  draggedEntryId: string | null
  // The edge of `draggedEntryId` being dragged when the drag is a resize, so
  // that block keeps the edge highlighted after the pointer leaves it. Null
  // for a move and for a palette drag.
  draggedEdge: DragEdge | null
  // The palette item being dragged, or null. Its name is drawn on the drop
  // preview, and the chart shows the row it will land in.
  draggedPaletteItem: PaletteDragItem | null
  startMove: (pointerEvent: ReactPointerEvent, entry: TimelineEntry) => void
  // `isSetupHoldingShots` is true for a setup block that has shot blocks, whose
  // edges then snap to whole minutes.
  startResize: (
    pointerEvent: ReactPointerEvent,
    entry: TimelineEntry,
    edge: DragEdge,
    isSetupHoldingShots: boolean,
  ) => void
  startPaletteDrag: (pointerEvent: ReactPointerEvent, item: PaletteDragItem) => void
  // True once after a drag ends, so the click the browser sends after the
  // release does not also select the block.
  consumeClickAfterDrag: () => boolean
}

// The left edge of the time area under the pointer, or null when the pointer is
// not over the chart. Every row's time area starts at the same left edge, so
// which row it is does not matter.
function findTimeAreaLeftUnderPointer(clientX: number, clientY: number): number | null {
  for (const element of document.elementsFromPoint(clientX, clientY)) {
    const timeArea = element.closest<HTMLElement>("[data-schedule-time-area]")
    if (timeArea !== null) {
      return timeArea.getBoundingClientRect().left
    }
  }
  return null
}

function findAnyTimeAreaLeft(): number | null {
  const timeArea = document.querySelector<HTMLElement>("[data-schedule-time-area]")
  return timeArea === null ? null : timeArea.getBoundingClientRect().left
}

function readRemInPixels(): number {
  return Number.parseFloat(getComputedStyle(document.documentElement).fontSize)
}

function clamp(value: number, lowest: number, highest: number): number {
  return Math.min(Math.max(value, lowest), highest)
}

export function useScheduleDrag(options: ScheduleDragOptions): ScheduleDrag {
  const [dragPreview, setDragPreview] = useState<DragPreview | null>(null)
  const [activeDrag, setActiveDrag] = useState<ActiveDrag | null>(null)
  const optionsRef = useRef(options)
  const didDragRecentlyRef = useRef(false)

  // The listeners added at the start of a drag outlive the render that started
  // it, so they read the newest callbacks and geometry from this ref.
  useEffect(() => {
    optionsRef.current = options
  })

  function readMinuteAtPointer(clientX: number, timeAreaLeftPixels: number): number {
    const { rangeStartMinute, remsPerHour } = optionsRef.current
    const remsFromLeft = (clientX - timeAreaLeftPixels) / readRemInPixels()
    return remsToMinute(remsFromLeft, rangeStartMinute, remsPerHour)
  }

  function scrollNearEdge(clientX: number) {
    const scrollContainer = optionsRef.current.scrollContainerRef.current
    if (scrollContainer === null) {
      return
    }
    const containerBounds = scrollContainer.getBoundingClientRect()
    if (clientX > containerBounds.right - AUTO_SCROLL_EDGE_PIXELS) {
      scrollContainer.scrollLeft += AUTO_SCROLL_STEP_PIXELS
    } else if (clientX < containerBounds.left + AUTO_SCROLL_EDGE_PIXELS) {
      scrollContainer.scrollLeft -= AUTO_SCROLL_STEP_PIXELS
    }
  }

  // Works out where `drag` lands for a pointer position, or null when a palette
  // item is not over the chart and so has nowhere to land yet.
  function buildPreview(
    drag: ActiveDrag,
    clientX: number,
    clientY: number,
    isCommandHeld: boolean,
    lastPreview: DragPreview | null,
  ) {
    const timeAreaLeftUnderPointer = findTimeAreaLeftUnderPointer(clientX, clientY)
    const timeAreaLeftPixels = timeAreaLeftUnderPointer ?? findAnyTimeAreaLeft()
    if (timeAreaLeftPixels === null) {
      return lastPreview
    }
    const minuteAtPointer = readMinuteAtPointer(clientX, timeAreaLeftPixels)

    if (drag.dragKind === "palette") {
      if (timeAreaLeftUnderPointer === null) {
        return null
      }
      const startMinute = clamp(
        snapMinuteToStep(minuteAtPointer),
        0,
        MINUTES_IN_SCHEDULE - drag.item.durationMinutes,
      )
      return {
        startMinute,
        endMinute: startMinute + drag.item.durationMinutes,
        linkedEdge: null,
      }
    }

    const isShotBlock = drag.entry.entry_kind === "shot"
    const isSetupHoldingShots = drag.dragKind === "resize" && drag.isSetupHoldingShots
    // The shortest a block can be dragged to: one minute for a shot (and for a
    // setup with shots, which the caller then stops at its shots' limit), one
    // 5-minute step for anything else.
    const shortestDurationMinutes =
      isShotBlock || isSetupHoldingShots ? SHORTEST_SHOT_BLOCK_MINUTES : SCHEDULE_STEP_MINUTES
    // The minute an edge of a block that is not a shot lands on.
    const snapNonShotEdgeMinute = (minute: number) =>
      isSetupHoldingShots ? snapMinuteToWholeMinute(minute) : snapMinuteToStep(minute)
    if (drag.dragKind === "move") {
      const durationMinutes = drag.entry.end_minute_of_shoot_day - drag.entry.start_minute_of_shoot_day
      const unsnappedStartMinute = minuteAtPointer - drag.grabOffsetMinutes
      const snappedStartMinute = isShotBlock
        ? snapMinuteToWholeMinute(unsnappedStartMinute)
        : snapMinuteToStep(unsnappedStartMinute)
      const startMinute = clamp(snappedStartMinute, 0, MINUTES_IN_SCHEDULE - durationMinutes)
      return {
        startMinute,
        endMinute: startMinute + durationMinutes,
        linkedEdge: null,
      }
    }
    const linkedEdge = isCommandHeld ? drag.edge : null
    if (linkedEdge !== null && drag.entry.entry_kind === "shot_setup") {
      const draggedMinute = snapNonShotEdgeMinute(minuteAtPointer)
      return {
        ...mirrorEdgeAroundCenter({
          storedStartMinute: drag.entry.start_minute_of_shoot_day,
          storedEndMinute: drag.entry.end_minute_of_shoot_day,
          edge: drag.edge,
          draggedMinute,
          shortestDurationMinutes,
        }),
        linkedEdge,
      }
    }

    if (drag.edge === "end") {
      const startMinute = drag.entry.start_minute_of_shoot_day
      const endMinute = isShotBlock
        ? startMinute + snapShotDurationMinutes(minuteAtPointer - startMinute)
        : snapNonShotEdgeMinute(minuteAtPointer)
      return {
        startMinute,
        endMinute: clamp(endMinute, startMinute + shortestDurationMinutes, MINUTES_IN_SCHEDULE),
        linkedEdge,
      }
    }
    const endMinute = drag.entry.end_minute_of_shoot_day
    const startMinute = isShotBlock
      ? endMinute - snapShotDurationMinutes(endMinute - minuteAtPointer)
      : snapNonShotEdgeMinute(minuteAtPointer)
    return {
      startMinute: clamp(startMinute, 0, endMinute - shortestDurationMinutes),
      endMinute,
      linkedEdge,
    }
  }

  // Follows the pointer from the press to the release. A press that never moves
  // past the threshold is a click and changes nothing. Escape cancels a drag.
  // The preview is rebuilt from the last pointer position and the current state
  // of Command whenever either one changes.
  function beginDrag(pressEvent: ReactPointerEvent, drag: ActiveDrag) {
    if (pressEvent.button !== 0) {
      return
    }
    const pressX = pressEvent.clientX
    const pressY = pressEvent.clientY
    let hasStartedDragging = false
    let isCommandHeld = pressEvent.metaKey
    let latestPointerX = pressX
    let latestPointerY = pressY
    let latestPreview: DragPreview | null = null

    const previousUserSelect = document.body.style.userSelect

    function updatePreview() {
      latestPreview = buildPreview(drag, latestPointerX, latestPointerY, isCommandHeld, latestPreview)
      const newPreview = latestPreview
      setDragPreview((previousPreview) => (isSameDragPreview(previousPreview, newPreview) ? previousPreview : newPreview))
    }

    function handlePointerMove(moveEvent: PointerEvent) {
      isCommandHeld = moveEvent.metaKey
      latestPointerX = moveEvent.clientX
      latestPointerY = moveEvent.clientY
      const movedDistance = Math.hypot(moveEvent.clientX - pressX, moveEvent.clientY - pressY)
      if (!hasStartedDragging && movedDistance < DRAG_START_DISTANCE_PIXELS) {
        return
      }
      if (!hasStartedDragging) {
        hasStartedDragging = true
        document.body.style.userSelect = "none"
        if (drag.dragKind === "resize") {
          document.body.dataset.scheduleResize = drag.edge
        }
        window.getSelection()?.removeAllRanges()
        setActiveDrag(drag)
      }
      scrollNearEdge(moveEvent.clientX)
      updatePreview()
    }

    function finishDrag(shouldDrop: boolean) {
      window.removeEventListener("pointermove", handlePointerMove)
      window.removeEventListener("pointerup", handlePointerUp)
      window.removeEventListener("pointercancel", handlePointerCancel)
      window.removeEventListener("keydown", handleKeyDown)
      window.removeEventListener("keyup", handleKeyUp)
      document.body.style.userSelect = previousUserSelect
      delete document.body.dataset.scheduleResize
      if (hasStartedDragging) {
        didDragRecentlyRef.current = true
        window.setTimeout(() => {
          didDragRecentlyRef.current = false
        }, 0)
      }
      setActiveDrag(null)
      setDragPreview(null)
      if (!shouldDrop || !hasStartedDragging || latestPreview === null) {
        return
      }
      if (drag.dragKind === "palette") {
        optionsRef.current.onDropPaletteItem(drag.item, latestPreview)
      } else {
        optionsRef.current.onDropBlock(drag.entry, latestPreview)
      }
    }

    function handlePointerUp() {
      finishDrag(true)
    }

    // The browser took the pointer away (a system gesture, or a native drag).
    // Nothing was dropped, so nothing is saved.
    function handlePointerCancel() {
      finishDrag(false)
    }

    function handleKeyDown(keyEvent: KeyboardEvent) {
      if (keyEvent.key === "Escape") {
        finishDrag(false)
      } else if (keyEvent.key === "Meta") {
        handleCommandChange(true)
      }
    }

    function handleKeyUp(keyEvent: KeyboardEvent) {
      if (keyEvent.key === "Meta") {
        handleCommandChange(false)
      }
    }

    function handleCommandChange(isNowHeld: boolean) {
      isCommandHeld = isNowHeld
      if (hasStartedDragging) {
        updatePreview()
      }
    }

    window.addEventListener("pointermove", handlePointerMove)
    window.addEventListener("pointerup", handlePointerUp)
    window.addEventListener("pointercancel", handlePointerCancel)
    window.addEventListener("keydown", handleKeyDown)
    window.addEventListener("keyup", handleKeyUp)
  }

  function startMove(pointerEvent: ReactPointerEvent, entry: TimelineEntry) {
    const timeAreaLeftPixels = findAnyTimeAreaLeft()
    const minuteAtPress =
      timeAreaLeftPixels === null
        ? entry.start_minute_of_shoot_day
        : readMinuteAtPointer(pointerEvent.clientX, timeAreaLeftPixels)
    beginDrag(pointerEvent, {
      dragKind: "move",
      entry,
      grabOffsetMinutes: minuteAtPress - entry.start_minute_of_shoot_day,
    })
  }

  function startResize(
    pointerEvent: ReactPointerEvent,
    entry: TimelineEntry,
    edge: DragEdge,
    isSetupHoldingShots: boolean,
  ) {
    beginDrag(pointerEvent, { dragKind: "resize", entry, edge, isSetupHoldingShots })
  }

  function startPaletteDrag(pointerEvent: ReactPointerEvent, item: PaletteDragItem) {
    beginDrag(pointerEvent, { dragKind: "palette", item })
  }

  function consumeClickAfterDrag(): boolean {
    const wasJustDragged = didDragRecentlyRef.current
    didDragRecentlyRef.current = false
    return wasJustDragged
  }

  const draggedEntryId =
    activeDrag !== null && activeDrag.dragKind !== "palette" ? activeDrag.entry.timeline_entry_id : null
  return {
    dragPreview,
    draggedEntryId,
    draggedEdge: activeDrag !== null && activeDrag.dragKind === "resize" ? activeDrag.edge : null,
    draggedPaletteItem: activeDrag !== null && activeDrag.dragKind === "palette" ? activeDrag.item : null,
    startMove,
    startResize,
    startPaletteDrag,
    consumeClickAfterDrag,
  }
}
