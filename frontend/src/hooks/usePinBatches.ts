import { useEffect, useRef, useState } from "react"
import { errorText, isRequestCancelled } from "../api/apiClient.ts"
import {
  PINTEREST_FIRST_BATCH_PIN_COUNT,
  PINTEREST_NEXT_BATCH_PIN_COUNT,
  type PinterestPin,
  type PinterestPinPage,
} from "../api/pinterestTypes.ts"

// Reads one batch of a list of pins: `offset` is how many pins the list already has.
export type FetchPinBatch = (offset: number, pinCount: number, signal: AbortSignal) => Promise<PinterestPinPage>

export type PinBatches = ReturnType<typeof usePinBatches>

// A list of Pinterest pins that is read in batches: a large first batch, and the next
// batch each time `loadMorePins` is called (the grid calls it when the person scrolls
// to the bottom, like Pinterest's own site). The Pinterest search and every
// similar-pictures panel use it, and each one passes its own `FetchPinBatch`.
//
// A request that is still running when the next one starts is cancelled, so a slow
// answer can never replace a newer one, and it is cancelled when the component using
// the hook goes away. Loading more is told apart from the first batch: a failure
// while loading more keeps the pictures already shown and offers a retry.
export function usePinBatches() {
  const [pins, setPins] = useState<PinterestPin[]>([])
  const [hasMorePins, setHasMorePins] = useState(false)
  const [isLoadingFirstBatch, setIsLoadingFirstBatch] = useState(false)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const [firstBatchErrorMessage, setFirstBatchErrorMessage] = useState<string | null>(null)
  const [loadMoreErrorMessage, setLoadMoreErrorMessage] = useState<string | null>(null)
  const runningRequestRef = useRef<AbortController | null>(null)
  // The reader of the list being shown, kept so `loadMorePins` asks the same list.
  const fetchBatchRef = useRef<FetchPinBatch | null>(null)

  useEffect(() => () => runningRequestRef.current?.abort(), [])

  // Cancels whatever request is running and returns the signal for the next one.
  function startRequest(): AbortController {
    runningRequestRef.current?.abort()
    const thisRequest = new AbortController()
    runningRequestRef.current = thisRequest
    return thisRequest
  }

  // Replaces the list with its first batch. `failureMessage` is what the person sees
  // when the server gives no reason of its own.
  async function loadFirstBatch(fetchBatch: FetchPinBatch, failureMessage: string): Promise<void> {
    const thisLoad = startRequest()
    fetchBatchRef.current = fetchBatch
    setIsLoadingFirstBatch(true)
    setIsLoadingMore(false)
    setFirstBatchErrorMessage(null)
    setLoadMoreErrorMessage(null)
    try {
      const firstPage = await fetchBatch(0, PINTEREST_FIRST_BATCH_PIN_COUNT, thisLoad.signal)
      setPins(firstPage.pins)
      setHasMorePins(firstPage.has_more)
    } catch (error: unknown) {
      if (isRequestCancelled(error)) {
        return
      }
      setPins([])
      setHasMorePins(false)
      setFirstBatchErrorMessage(errorText(error, failureMessage))
    } finally {
      if (runningRequestRef.current === thisLoad) {
        setIsLoadingFirstBatch(false)
      }
    }
  }

  // Adds the pins after the ones shown. A pin Pinterest repeats is left out, so a
  // picture never shows twice. Nothing happens while another request is running or
  // when Pinterest has no more, so the grid can call this whenever the bottom is in view.
  async function loadMorePins(): Promise<void> {
    const fetchBatch = fetchBatchRef.current
    if (fetchBatch === null || !hasMorePins || isLoadingFirstBatch || isLoadingMore) {
      return
    }
    const thisLoad = startRequest()
    setIsLoadingMore(true)
    setLoadMoreErrorMessage(null)
    try {
      const nextPage = await fetchBatch(pins.length, PINTEREST_NEXT_BATCH_PIN_COUNT, thisLoad.signal)
      const shownPinIds = new Set(pins.map((pin) => pin.pin_id))
      const newPins = nextPage.pins.filter((pin) => !shownPinIds.has(pin.pin_id))
      setPins([...pins, ...newPins])
      // A batch with nothing new ends the scroll, even if Pinterest says there is more.
      setHasMorePins(nextPage.has_more && newPins.length > 0)
    } catch (error: unknown) {
      if (isRequestCancelled(error)) {
        return
      }
      setLoadMoreErrorMessage(errorText(error, "More pictures could not be loaded."))
    } finally {
      if (runningRequestRef.current === thisLoad) {
        setIsLoadingMore(false)
      }
    }
  }

  return {
    pins,
    hasMorePins,
    isLoadingFirstBatch,
    isLoadingMore,
    firstBatchErrorMessage,
    loadMoreErrorMessage,
    loadFirstBatch,
    loadMorePins,
  }
}
