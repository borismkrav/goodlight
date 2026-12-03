import { type ReactNode, useLayoutEffect, useRef } from "react"
import { ScrollArea } from "./ScrollArea.tsx"

const nearBottomThresholdPx = 48

type SessionScrollerProps = {
  scrollKey: string
  stickToBottom: boolean
  children: ReactNode
}

export function SessionScroller({ scrollKey, stickToBottom, children }: SessionScrollerProps) {
  const messageListRef = useRef<HTMLDivElement>(null)
  const wasNearBottomRef = useRef(true)

  useLayoutEffect(() => {
    const messageList = messageListRef.current
    if (!messageList) {
      return
    }
    const pinToBottom = () => {
      const userIsFollowing = stickToBottom || wasNearBottomRef.current
      if (!userIsFollowing) {
        return
      }
      messageList.scrollTop = messageList.scrollHeight
      wasNearBottomRef.current = true
    }
    pinToBottom()
    const observer = new ResizeObserver(pinToBottom)
    observer.observe(messageList)
    const messageColumn = messageList.firstElementChild
    if (messageColumn instanceof HTMLElement) {
      observer.observe(messageColumn)
    }
    return () => {
      observer.disconnect()
    }
  }, [scrollKey, stickToBottom])

  function rememberIfNearBottom() {
    const messageList = messageListRef.current
    if (!messageList) {
      return
    }
    const distanceFromBottomPx = messageList.scrollHeight - messageList.scrollTop - messageList.clientHeight
    wasNearBottomRef.current = distanceFromBottomPx <= nearBottomThresholdPx
  }

  return (
    <ScrollArea ref={messageListRef} className="min-h-0 flex-1" onScroll={rememberIfNearBottom}>
      {children}
    </ScrollArea>
  )
}
