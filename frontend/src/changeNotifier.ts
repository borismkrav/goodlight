// Some data is loaded by more than one screen at once: the plan list by the
// plans page and the sidebar, the person's gear by the Gear page and the left
// nav. When one screen changes that data, the others must hear about it. A
// change notifier holds the screens to tell: each screen subscribes while it
// is mounted, and the screen that made the change calls `notify`.

type ChangeListener<Change> = (change: Change) => void

export function createChangeNotifier<Change = void>() {
  const changeListeners = new Set<ChangeListener<Change>>()

  function subscribe(listener: ChangeListener<Change>): () => void {
    changeListeners.add(listener)
    return () => {
      changeListeners.delete(listener)
    }
  }

  function notify(change: Change): void {
    for (const listener of changeListeners) {
      listener(change)
    }
  }

  return { subscribe, notify }
}
