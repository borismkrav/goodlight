import type { ComponentPropsWithRef } from "react"

type ScrollAreaProps = ComponentPropsWithRef<"div"> & {
  // Which way the content scrolls. The charts scroll sideways on a narrow
  // screen; every list and panel scrolls up and down.
  scrollDirection?: "vertical" | "horizontal"
}

const overflowClassNames = {
  vertical: "overflow-y-auto",
  horizontal: "overflow-x-auto",
}

// A `div` that scrolls and draws the app's thin dark golden scrollbar. Each
// browser draws its own grey scrollbar unless the element has the
// `.scroll-area` rule from `index.css`, so every scrolling box in the app is a
// `ScrollArea`. That way a new panel gets the same scrollbar without copying
// the rule.
//
// Layout classes, a `ref`, and handlers such as `onScroll` pass straight
// through to the `div`: `<ScrollArea className="flex-1 p-4">...</ScrollArea>`.
export function ScrollArea({ scrollDirection = "vertical", className = "", ...divProps }: ScrollAreaProps) {
  const overflowClassName = overflowClassNames[scrollDirection]
  return <div {...divProps} className={`scroll-area ${overflowClassName} ${className}`} />
}
