// Some data is shown by more than one screen at once: the plan list by the
// plans page and the left nav, the person's gear by the Gear page and the left
// nav's count. Each screen used to download it on its own, so one page change
// could download the same list twice or more. A shared resource store holds one
// copy of the data in this module and one request for it. Every screen reads
// the copy through `useSharedResource` and none of them downloads it itself.
//
// The store starts loading when the first screen asks (`ensureLoaded`), and it
// loads again only when someone calls `reload` or `invalidate`, which happens
// when the data was changed. It belongs to one person: when the selected person
// is a different one than the person who loaded the copy, the copy is thrown
// away, so a person never sees the previous person's plans or gear.

// What a screen sees. `data` is null until the first load succeeds and after a
// load fails. `loadError` is whatever the failed request threw, or null when
// there was no failure. `isLoading` is true while a request runs, and the old
// `data` stays in place during it, so a reload does not blank the screen.
export type SharedResourceSnapshot<Data> = {
  data: Data | null
  loadError: unknown
  isLoading: boolean
}

export type SharedResourceStore<Data> = {
  subscribe: (listener: () => void) => () => void
  getSnapshot: () => SharedResourceSnapshot<Data>
  ensureLoaded: () => void
  reload: () => void
  invalidate: () => void
  replaceData: (newData: Data) => void
  updateData: (updateCurrentData: (currentData: Data) => Data) => void
}

type SharedResourceStoreOptions<Data> = {
  // Requests the whole resource from the API.
  loadResource: () => Promise<Data>
  // The id of the person whose data the API will answer with (the one that
  // `apiClient.ts` sends in `X-Person-Id`), or null when no person is picked.
  readCurrentPersonId: () => string | null
}

// What a screen sees before anything was loaded for the current person. One
// shared object, because `useSyncExternalStore` needs the same snapshot back
// from every read until the data changes.
const EMPTY_SNAPSHOT: SharedResourceSnapshot<never> = { data: null, loadError: null, isLoading: false }

export function createSharedResourceStore<Data>({
  loadResource,
  readCurrentPersonId,
}: SharedResourceStoreOptions<Data>): SharedResourceStore<Data> {
  const listeners = new Set<() => void>()
  // The person the stored snapshot was loaded for.
  let ownerPersonId: string | null = readCurrentPersonId()
  let snapshot: SharedResourceSnapshot<Data> = EMPTY_SNAPSHOT
  // How many loads have started, or been cancelled. Only the answer of the
  // newest load is used: a request that started before a change holds the old
  // data, and a request that started for the previous person holds their data.
  // This is how a change that arrives while a request runs is not lost: it
  // starts a newer load, and the older answer is dropped when it arrives.
  let latestLoadNumber = 0

  function emitChange() {
    for (const listener of listeners) {
      listener()
    }
  }

  function setSnapshot(newSnapshot: SharedResourceSnapshot<Data>) {
    snapshot = newSnapshot
    emitChange()
  }

  function subscribe(listener: () => void): () => void {
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }

  // The snapshot of the current person. It does not change anything, so a
  // screen can call it while rendering. After a person switch it answers with
  // the empty snapshot until `adoptCurrentPerson` runs.
  function getSnapshot(): SharedResourceSnapshot<Data> {
    return ownerPersonId === readCurrentPersonId() ? snapshot : EMPTY_SNAPSHOT
  }

  // Throws the stored copy away when another person has been picked since it
  // was loaded, and drops the answer of any request still running for them.
  function adoptCurrentPerson() {
    const currentPersonId = readCurrentPersonId()
    if (ownerPersonId === currentPersonId) {
      return
    }
    ownerPersonId = currentPersonId
    latestLoadNumber += 1
    setSnapshot(EMPTY_SNAPSHOT)
  }

  function startLoad() {
    adoptCurrentPerson()
    latestLoadNumber += 1
    const thisLoadNumber = latestLoadNumber
    setSnapshot({ data: snapshot.data, loadError: null, isLoading: true })
    loadResource()
      .then((loadedData) => {
        if (thisLoadNumber === latestLoadNumber) {
          setSnapshot({ data: loadedData, loadError: null, isLoading: false })
        }
      })
      .catch((loadError: unknown) => {
        if (thisLoadNumber === latestLoadNumber) {
          setSnapshot({ data: null, loadError, isLoading: false })
        }
      })
  }

  // Every screen calls this when it mounts. It does nothing when the data is
  // already here or on its way, so two screens that mount together share one
  // request. After a failed load it tries again, so a failure is not kept.
  function ensureLoaded() {
    adoptCurrentPerson()
    if (snapshot.isLoading || snapshot.data !== null) {
      return
    }
    startLoad()
  }

  // Loads again now, for a Retry button. A request already running is replaced.
  function reload() {
    startLoad()
  }

  // The data was changed somewhere else. When a screen is showing it, it loads
  // again now. When none is, the copy is only dropped, so nothing is downloaded
  // for a screen that is not there and the next screen to mount loads it.
  function invalidate() {
    if (listeners.size > 0) {
      startLoad()
      return
    }
    latestLoadNumber += 1
    setSnapshot(EMPTY_SNAPSHOT)
  }

  // Puts in data that a change's own reply already holds, so nothing is loaded
  // again. A request still running started before the change, so its answer is
  // dropped.
  function replaceData(newData: Data) {
    adoptCurrentPerson()
    latestLoadNumber += 1
    setSnapshot({ data: newData, loadError: null, isLoading: false })
  }

  // Changes the loaded data in place, for example one renamed plan in the list.
  // Does nothing when nothing is loaded.
  function updateData(updateCurrentData: (currentData: Data) => Data) {
    if (snapshot.data === null || ownerPersonId !== readCurrentPersonId()) {
      return
    }
    setSnapshot({ ...snapshot, data: updateCurrentData(snapshot.data) })
  }

  return { subscribe, getSnapshot, ensureLoaded, reload, invalidate, replaceData, updateData }
}
