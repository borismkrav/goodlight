import { useEffect, useState, useSyncExternalStore } from "react"
import { SLOW_LOADING_AFTER_SECONDS, slowLoadingMessageFor } from "../components/slowLoadingMessage.ts"

function subscribeToConnectionChanges(onChange: () => void): () => void {
  window.addEventListener("online", onChange)
  window.addEventListener("offline", onChange)
  return () => {
    window.removeEventListener("online", onChange)
    window.removeEventListener("offline", onChange)
  }
}

function readIsOnline(): boolean {
  return window.navigator.onLine
}

// The sentence to show while a loading screen is on screen, or null. The wait
// starts when the component that calls this hook mounts and ends when it
// unmounts, which is when the loading screen is replaced by the real one. The
// browser's `online` and `offline` events update the sentence, so it changes
// when the connection returns (`slowLoadingMessageFor` holds the rule).
export function useSlowLoadingMessage(): string | null {
  const [hasWaitedLong, setHasWaitedLong] = useState(false)
  const isOnline = useSyncExternalStore(subscribeToConnectionChanges, readIsOnline)

  useEffect(() => {
    const timerId = window.setTimeout(() => setHasWaitedLong(true), SLOW_LOADING_AFTER_SECONDS * 1000)
    return () => window.clearTimeout(timerId)
  }, [])

  return slowLoadingMessageFor({ hasWaitedLong, isOnline })
}
