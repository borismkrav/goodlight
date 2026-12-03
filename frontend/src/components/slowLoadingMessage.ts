// A loading state with no text looks like a frozen app after a few seconds.
// This long after a wait starts, the screen adds a sentence saying the wait is
// longer than usual. A shorter delay would show the sentence on ordinary page
// loads, which finish in well under a second.
export const SLOW_LOADING_AFTER_SECONDS = 4

const SLOW_LOADING_MESSAGE = "This is taking longer than usual…"
const OFFLINE_LOADING_MESSAGE = "You are offline. It will continue when the connection is back."

type SlowLoadingMessageInputs = {
  // True once the wait has lasted `SLOW_LOADING_AFTER_SECONDS`.
  hasWaitedLong: boolean
  // The browser's own report of whether it has a network connection.
  isOnline: boolean
}

// The sentence a loading screen shows under its indicator, or null while a
// normal wait needs no text. When the browser is offline the sentence appears
// at once, because the cause is known and waiting longer will not change it;
// it names the cause instead of saying only that the wait is long.
export function slowLoadingMessageFor({
  hasWaitedLong,
  isOnline,
}: SlowLoadingMessageInputs): string | null {
  if (!isOnline) {
    return OFFLINE_LOADING_MESSAGE
  }
  if (hasWaitedLong) {
    return SLOW_LOADING_MESSAGE
  }
  return null
}
