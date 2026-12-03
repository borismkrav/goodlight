import { useEffect, useSyncExternalStore } from "react"
import type { SharedResourceSnapshot, SharedResourceStore } from "../sharedResourceStore.ts"

// The shared copy of a resource, for a screen that shows it. The screen
// redraws whenever the store's copy changes, and asks the store to load the
// resource when the screen mounts. The store makes that a no-op when the data
// is already there or on its way.
export function useSharedResource<Data>(store: SharedResourceStore<Data>): SharedResourceSnapshot<Data> {
  const snapshot = useSyncExternalStore(store.subscribe, store.getSnapshot)
  useEffect(() => {
    store.ensureLoaded()
  }, [store])
  return snapshot
}
