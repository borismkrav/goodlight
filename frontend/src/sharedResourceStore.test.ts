import { describe, expect, it } from "vitest"
import { createSharedResourceStore } from "./sharedResourceStore.ts"

// A request the test answers by hand, so it can decide the order of answers.
type PendingRequest = {
  answerWith: (list: string[]) => void
  failWith: (error: Error) => void
}

// Builds a store whose requests wait for the test to answer them.
function buildStoreWithManualRequests() {
  const pendingRequests: PendingRequest[] = []
  const selectedPerson = { personId: "person-a" as string | null }
  const store = createSharedResourceStore<string[]>({
    loadResource: () =>
      new Promise<string[]>((resolve, reject) => {
        pendingRequests.push({ answerWith: resolve, failWith: reject })
      }),
    readCurrentPersonId: () => selectedPerson.personId,
  })
  return { store, pendingRequests, selectedPerson }
}

// Lets the promise callbacks of the store run.
async function settlePromises() {
  await Promise.resolve()
  await Promise.resolve()
}

describe("shared resource store", () => {
  it("sends one request when two screens ask on mount", () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    store.ensureLoaded()
    expect(pendingRequests).toHaveLength(1)
    expect(store.getSnapshot().isLoading).toBe(true)
  })

  it("serves a loaded list to a later screen without a request", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()
    store.ensureLoaded()
    expect(pendingRequests).toHaveLength(1)
    expect(store.getSnapshot().data).toEqual(["plan 1"])
  })

  it("returns the same snapshot object until something changes", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()
    expect(store.getSnapshot()).toBe(store.getSnapshot())
  })

  it("loads again on invalidate while a screen is subscribed, and keeps the old data meanwhile", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.subscribe(() => {})
    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()

    store.invalidate()
    expect(pendingRequests).toHaveLength(2)
    expect(store.getSnapshot()).toEqual({ data: ["plan 1"], loadError: null, isLoading: true })
    pendingRequests[1].answerWith(["plan 1", "plan 2"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["plan 1", "plan 2"])
  })

  it("only drops the list on invalidate when no screen is subscribed", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()

    store.invalidate()
    expect(pendingRequests).toHaveLength(1)
    expect(store.getSnapshot().data).toBeNull()
    store.ensureLoaded()
    expect(pendingRequests).toHaveLength(2)
  })

  it("does not lose a change that arrives while a request runs", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.subscribe(() => {})
    store.ensureLoaded()
    store.invalidate()
    expect(pendingRequests).toHaveLength(2)

    pendingRequests[1].answerWith(["new list"])
    await settlePromises()
    pendingRequests[0].answerWith(["old list"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["new list"])
  })

  it("keeps a reply that arrives with a change and drops the request that was running", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    store.replaceData(["from the change reply"])
    pendingRequests[0].answerWith(["older list"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["from the change reply"])
    expect(store.getSnapshot().isLoading).toBe(false)
  })

  it("never shows one person's list to another person", async () => {
    const { store, pendingRequests, selectedPerson } = buildStoreWithManualRequests()
    store.ensureLoaded()
    pendingRequests[0].answerWith(["person a plan"])
    await settlePromises()

    selectedPerson.personId = "person-b"
    expect(store.getSnapshot().data).toBeNull()
    store.ensureLoaded()
    expect(pendingRequests).toHaveLength(2)
    pendingRequests[1].answerWith(["person b plan"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["person b plan"])
  })

  it("drops the answer of a request that was running for the previous person", async () => {
    const { store, pendingRequests, selectedPerson } = buildStoreWithManualRequests()
    store.ensureLoaded()
    selectedPerson.personId = "person-b"
    store.ensureLoaded()
    pendingRequests[0].answerWith(["person a plan"])
    await settlePromises()
    expect(store.getSnapshot().data).toBeNull()
    pendingRequests[1].answerWith(["person b plan"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["person b plan"])
  })

  it("retries a failed load on the next mount and on reload", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.ensureLoaded()
    const failure = new Error("offline")
    pendingRequests[0].failWith(failure)
    await settlePromises()
    expect(store.getSnapshot()).toEqual({ data: null, loadError: failure, isLoading: false })

    store.ensureLoaded()
    expect(pendingRequests).toHaveLength(2)
    expect(store.getSnapshot().loadError).toBeNull()
    pendingRequests[1].failWith(failure)
    await settlePromises()

    store.reload()
    expect(pendingRequests).toHaveLength(3)
    pendingRequests[2].answerWith(["plan 1"])
    await settlePromises()
    expect(store.getSnapshot().data).toEqual(["plan 1"])
  })

  it("changes loaded data in place and ignores the update when nothing is loaded", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    store.updateData((currentList) => [...currentList, "ignored"])
    expect(store.getSnapshot().data).toBeNull()

    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()
    store.updateData((currentList) => currentList.map((planName) => `${planName} renamed`))
    expect(store.getSnapshot().data).toEqual(["plan 1 renamed"])
  })

  it("tells subscribers when the snapshot changes", async () => {
    const { store, pendingRequests } = buildStoreWithManualRequests()
    let changeCount = 0
    const unsubscribe = store.subscribe(() => {
      changeCount += 1
    })
    store.ensureLoaded()
    pendingRequests[0].answerWith(["plan 1"])
    await settlePromises()
    expect(changeCount).toBe(2)
    unsubscribe()
    store.reload()
    expect(changeCount).toBe(2)
  })
})
